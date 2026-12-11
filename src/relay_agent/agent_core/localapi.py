import asyncio
import hashlib
import os
import re
import secrets
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse

from relay_agent.config.loader import LOG_DIR, Runtime
from shared.paths import resource_path
from shared.protocol.config_models import (
    AgentConfig,
    DatabaseConfig,
    Permissions,
    Switches,
    WhitelistEntry,
)

# 管理员网页 token（内存，8 小时；RELAY_ADMIN_TOKEN_TTL 仅用于测试）
_TOKENS: dict[str, float] = {}
_TOKEN_TTL = int(os.environ.get("RELAY_ADMIN_TOKEN_TTL", str(8 * 3600)))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _mask_conn(text: str) -> str:
    return re.sub(r"(?i)(password|pwd)\s*=\s*[^;]*", r"\1=***", text or "")


def create_app(rt: Runtime) -> FastAPI:
    app = FastAPI(title="RelayAgent Local API")

    def check(token: str) -> None:
        if token != rt.config.localToken:
            raise HTTPException(status_code=401, detail="bad local token")

    async def _pause_agent() -> None:
        """断开与中继的 WebSocket 并停止重连（本地 API 保持可用）。"""
        rt.pause()
        try:
            await asyncio.wait_for(rt.close_ws(), timeout=5)
        except Exception:  # noqa: BLE001
            pass

    def _pause_if_sessions_expired() -> None:
        """所有管理会话都过期时自动断开中继连接（随登录态下线）。

        只在“曾经发过 token、且现在全部过期”时触发，避免乱填 token 的请求误触发。
        """
        if not _TOKENS:
            return
        now = time.time()
        if any(exp >= now for exp in _TOKENS.values()):
            return
        _TOKENS.clear()
        rt.pause()
        try:
            asyncio.get_running_loop().create_task(_pause_agent())
        except RuntimeError:
            pass

    def check_admin(token: str) -> None:
        exp = _TOKENS.get(token or "")
        if not exp or exp < time.time():
            if token and token in _TOKENS:
                _pause_if_sessions_expired()
            raise HTTPException(status_code=401, detail="login required")

    def issue_token() -> str:
        token = secrets.token_hex(16)
        _TOKENS[token] = time.time() + _TOKEN_TTL
        return token

    async def _pause_agent() -> None:
        """断开与中继的 WebSocket 并停止重连（本地 API 保持可用）。"""
        rt.pause()
        try:
            await asyncio.wait_for(rt.close_ws(), timeout=5)
        except Exception:  # noqa: BLE001
            pass

    def _agent_state() -> dict:
        return {
            "paused": rt.paused,
            "connected": rt.connected,
            "serverId": rt.config.serverId,
            "relayUrl": rt.config.relayUrl,
        }

    # ---------- 已有的本地 JSON API（给 GUI / 诊断用） ----------
    @app.get("/status")
    async def status(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return {
            "connected": rt.connected,
            "serverId": rt.config.serverId,
            "relayUrl": rt.config.relayUrl,
            "switches": rt.config.switches.model_dump(),
            "permissions": rt.config.permissions.model_dump(),
            "tasks": len(rt.tasks),
        }

    @app.get("/config")
    async def get_config(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return rt.config.model_dump()

    # App 窗口宿主（RelayAgent.exe 窗口进程）用 localToken 控制连接暂停/恢复
    @app.get("/agent/state")
    async def agent_state(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return _agent_state()

    @app.post("/agent/pause")
    async def agent_pause(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        await _pause_agent()
        return {"ok": True, **_agent_state()}

    @app.post("/agent/resume")
    async def agent_resume(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        rt.resume()
        return {"ok": True, **_agent_state()}

    @app.post("/agent/shutdown")
    async def agent_shutdown(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        """断开中继并让进程退出：WinSW 随之把服务置为 stopped，释放 exe/dll。"""
        check(x_local_token)
        rt.pause()
        try:
            await asyncio.wait_for(rt.close_ws(), timeout=5)
        except Exception:  # noqa: BLE001
            pass
        # 延迟退出，先把 HTTP 响应送回去
        asyncio.get_running_loop().call_later(1.0, os._exit, 0)
        return {"ok": True, "shutdown": True}

    @app.put("/config")
    async def put_config(body: dict, x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        rt.update(AgentConfig(**body))
        return {"ok": True}

    @app.get("/whitelist")
    async def get_whitelist(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return {
            "enabled": rt.config.whitelistEnabled,
            "items": [w.model_dump() for w in rt.config.whitelist],
        }

    @app.post("/whitelist")
    async def add_whitelist(body: WhitelistEntry, x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        cfg = rt.config.model_copy(deep=True)
        cfg.whitelist = [w for w in cfg.whitelist if w.clientId != body.clientId] + [body]
        rt.update(cfg)
        return {"ok": True}

    @app.delete("/whitelist/{client_id}")
    async def del_whitelist(client_id: str, x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        cfg = rt.config.model_copy(deep=True)
        cfg.whitelist = [w for w in cfg.whitelist if w.clientId != client_id]
        rt.update(cfg)
        return {"ok": True}

    @app.get("/tasks")
    async def tasks(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return {"items": [{"taskId": k, "done": v.done()} for k, v in rt.tasks.items()]}

    @app.post("/tasks/{task_id}/kill")
    async def kill(task_id: str, x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        task = rt.tasks.get(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="task not found")
        task.cancel()
        return {"ok": True}

    @app.get("/logs")
    async def logs(
        lines: int = 100,
        x_local_token: str = Header(default="", alias="X-Local-Token"),
    ) -> dict:
        check(x_local_token)
        path = Path(LOG_DIR) / "agent.log"
        if not path.exists():
            return {"content": ""}
        content = path.read_text(encoding="utf-8", errors="replace")
        return {"content": "\n".join(content.splitlines()[-lines:])}

    @app.post("/selfcheck")
    async def selfcheck(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        py = Path(rt.config.pythonPath)
        return {
            "pythonExists": py.exists(),
            "pythonPath": str(py),
            "relayConnected": rt.connected,
            "configValid": bool(rt.config.serverId and rt.config.agentSecret),
        }

    # ---------- 管理员网页 ----------
    @app.get("/admin/", response_class=HTMLResponse)
    async def admin_page() -> HTMLResponse:
        path = resource_path("relay_agent/web/index.html")
        if not path.exists():
            return HTMLResponse("<h1>panel not built</h1>", status_code=404)
        return HTMLResponse(path.read_text(encoding="utf-8"))

    @app.post("/admin/api/login")
    async def admin_login(body: dict) -> dict:
        if not rt.config.adminPasswordSha256:
            raise HTTPException(status_code=400, detail="请先设置管理员密码")
        if body.get("username") != rt.config.adminUser or _sha256(
            body.get("password") or ""
        ) != rt.config.adminPasswordSha256:
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        rt.resume()  # 登录即恢复与中继的连接
        return {"token": issue_token(), "username": rt.config.adminUser}

    @app.post("/admin/api/bootstrap")
    async def admin_bootstrap(body: dict) -> dict:
        if rt.config.adminPasswordSha256:
            raise HTTPException(status_code=400, detail="已设置过密码，请直接登录")
        password = body.get("password") or ""
        if len(password) < 6:
            raise HTTPException(status_code=400, detail="密码至少 6 位")
        cfg = rt.config.model_copy(deep=True)
        cfg.adminUser = (body.get("username") or "admin").strip() or "admin"
        cfg.adminPasswordSha256 = _sha256(password)
        rt.update(cfg)
        rt.resume()  # 首次设置密码即恢复与中继的连接
        return {"token": issue_token(), "username": cfg.adminUser}

    @app.post("/admin/api/logout")
    async def admin_logout(x_agent_token: str = Header(default="", alias="X-Agent-Token")) -> dict:
        _TOKENS.pop(x_agent_token, None)
        # 没有其他有效会话了就断开中继（登出 = 下线）
        if not any(exp >= time.time() for exp in _TOKENS.values()):
            _TOKENS.clear()
            await _pause_agent()
        return {"ok": True}

    @app.get("/admin/api/overview")
    async def admin_overview(x_agent_token: str = Header(default="", alias="X-Agent-Token")) -> dict:
        check_admin(x_agent_token)
        return {
            "connected": rt.connected,
            "paused": rt.paused,
            "serverId": rt.config.serverId,
            "relayUrl": rt.config.relayUrl,
            "localApiPort": rt.config.localApiPort,
            "records": rt.history.count(("file_upload_chunk",)),
            "databaseConfigured": bool(rt.config.database.connectionString),
            "adminUser": rt.config.adminUser,
        }

    @app.get("/admin/api/agent/state")
    async def admin_agent_state(x_agent_token: str = Header(default="", alias="X-Agent-Token")) -> dict:
        check_admin(x_agent_token)
        return _agent_state()

    @app.post("/admin/api/agent/pause")
    async def admin_agent_pause(x_agent_token: str = Header(default="", alias="X-Agent-Token")) -> dict:
        check_admin(x_agent_token)
        await _pause_agent()
        return {"ok": True, **_agent_state()}

    @app.post("/admin/api/agent/resume")
    async def admin_agent_resume(x_agent_token: str = Header(default="", alias="X-Agent-Token")) -> dict:
        check_admin(x_agent_token)
        rt.resume()
        return {"ok": True, **_agent_state()}

    @app.get("/admin/api/records")
    async def admin_records(
        limit: int = 200,
        q: str = "",
        x_agent_token: str = Header(default="", alias="X-Agent-Token"),
    ) -> dict:
        check_admin(x_agent_token)
        return {"items": rt.history.list(limit, q)}

    @app.get("/admin/api/permissions")
    async def admin_get_permissions(
        x_agent_token: str = Header(default="", alias="X-Agent-Token"),
    ) -> dict:
        check_admin(x_agent_token)
        return {
            "switches": rt.config.switches.model_dump(),
            "permissions": rt.config.permissions.model_dump(),
        }

    @app.put("/admin/api/permissions")
    async def admin_put_permissions(
        body: dict,
        x_agent_token: str = Header(default="", alias="X-Agent-Token"),
    ) -> dict:
        check_admin(x_agent_token)
        cfg = rt.config.model_copy(deep=True)
        if isinstance(body.get("switches"), dict):
            cfg.switches = Switches(**{**cfg.switches.model_dump(), **body["switches"]})
        if isinstance(body.get("permissions"), dict):
            cfg.permissions = Permissions(**body["permissions"])
        # 两层开关必须一致：Runtime.check 先查旧 switches，再查 permissions。
        # 面板只提交 permissions，这里把 switches 同步过去，避免“面板开了还是被拒”。
        cfg.switches.enableShellExec = cfg.permissions.exec.shell
        cfg.switches.enablePythonExec = cfg.permissions.exec.python
        cfg.switches.enableFileDelete = cfg.permissions.files.delete
        cfg.switches.enableFileUpload = cfg.permissions.files.write
        cfg.switches.enableFileDownload = cfg.permissions.files.download
        cfg.switches.enableSystemOp = cfg.permissions.system.service
        rt.update(cfg)
        return {"ok": True}

    @app.post("/admin/api/permissions/controlled")
    async def admin_controlled(
        x_agent_token: str = Header(default="", alias="X-Agent-Token"),
    ) -> dict:
        """一键切受控模式：关掉所有高危项。"""
        check_admin(x_agent_token)
        cfg = rt.config.model_copy(deep=True)
        cfg.switches.enableShellExec = False
        cfg.switches.enablePythonExec = False
        cfg.switches.enableFileDelete = False
        cfg.permissions.exec.shell = False
        cfg.permissions.exec.python = False
        cfg.permissions.files.delete = False
        cfg.permissions.db.delete = False
        cfg.permissions.db.drop = False
        cfg.permissions.db.truncate = False
        rt.update(cfg)
        return {"ok": True}

    @app.get("/admin/api/database")
    async def admin_get_db(x_agent_token: str = Header(default="", alias="X-Agent-Token")) -> dict:
        check_admin(x_agent_token)
        db = rt.config.database
        return {
            "configured": bool(db.connectionString),
            "connectionString": db.connectionString,
            "preview": _mask_conn(db.connectionString),
            "commandTimeout": db.commandTimeout,
            "maxRows": db.maxRows,
            "readOnly": db.readOnly,
        }

    @app.put("/admin/api/database")
    async def admin_put_db(
        body: dict,
        x_agent_token: str = Header(default="", alias="X-Agent-Token"),
    ) -> dict:
        check_admin(x_agent_token)
        cfg = rt.config.model_copy(deep=True)
        cfg.database = DatabaseConfig(**{**cfg.database.model_dump(), **body})
        rt.update(cfg)
        return {"ok": True}

    @app.post("/admin/api/database/test")
    async def admin_test_db(x_agent_token: str = Header(default="", alias="X-Agent-Token")) -> dict:
        check_admin(x_agent_token)
        db = rt.config.database
        if not db.connectionString:
            raise HTTPException(status_code=400, detail="连接串为空")
        from relay_agent.agent_core.sqlexec import run_sql

        return await run_sql("SELECT 1 AS ok", db.connectionString, 10, 1)

    @app.get("/admin/api/logs")
    async def admin_logs(
        lines: int = 200,
        x_agent_token: str = Header(default="", alias="X-Agent-Token"),
    ) -> dict:
        check_admin(x_agent_token)
        path = Path(LOG_DIR) / "agent.log"
        if not path.exists():
            return {"content": ""}
        content = path.read_text(encoding="utf-8", errors="replace")
        return {"content": "\n".join(content.splitlines()[-max(1, min(lines, 1000)):])}

    return app
