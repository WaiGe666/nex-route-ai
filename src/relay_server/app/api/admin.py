import asyncio
import hashlib
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from relay_server.config.loader import (
    DEFAULT_ADMIN_SHA256,
    LOG_DIR,
    backup_now,
    clear_backups,
    list_backups,
    restore_backup,
    save_clients,
    save_servers,
    update_relay,
)
from shared.protocol.config_models import ClientEntry, ServerEntry
from shared.protocol.tools import TOOLS

router = APIRouter()


def _ctx(request: Request):
    return request.app.state.ctx


def _auth(request: Request) -> None:
    token = request.headers.get("x-admin-token", "")
    if not _ctx(request).admin_auth.verify(token):
        raise HTTPException(status_code=401, detail="unauthorized")


@router.post("/api/login")
async def login(request: Request) -> dict:
    body = await request.json()
    ip = request.client.host if request.client else "unknown"
    try:
        token = _ctx(request).admin_auth.login(ip, body.get("username", ""), body.get("password", ""))
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return {"token": token, "username": body.get("username", "")}


@router.post("/api/logout")
async def logout(request: Request) -> dict:
    _auth(request)
    _ctx(request).admin_auth.logout(request.headers.get("x-admin-token", ""))
    return {"ok": True}


@router.get("/api/me")
async def me(request: Request) -> dict:
    _auth(request)
    return {"username": _ctx(request).settings.config.adminUser}


@router.get("/api/tools")
async def tools(request: Request) -> dict:
    _auth(request)
    return {"items": [{"name": t["name"], "description": t["description"]} for t in TOOLS]}


@router.get("/api/settings")
async def get_settings(request: Request) -> dict:
    _auth(request)
    cfg = _ctx(request).settings.config
    return {
        "enrollEnabled": cfg.enrollEnabled,
        "enrollSecret": cfg.enrollSecret,
        "syncWaitSeconds": cfg.syncWaitSeconds,
        "ipAllow": cfg.ipAllow,
        "publicUrl": cfg.publicUrl,
    }


@router.put("/api/settings")
async def put_settings(request: Request) -> dict:
    _auth(request)
    body = await request.json()
    fields = {}
    for key in ("enrollEnabled", "enrollSecret", "syncWaitSeconds", "ipAllow", "publicUrl"):
        if key in body:
            fields[key] = body[key]
    update_relay(fields)
    _ctx(request).settings.reload()
    return {"ok": True}


@router.get("/api/overview")
async def overview(request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    items = ctx.tasks.list()
    today_start = time.mktime(time.strptime(time.strftime("%Y-%m-%d"), "%Y-%m-%d"))
    # 分片上传每片一条记录，统计时不重复计数
    counted = [i for i in items if i["action"] != "file_upload_chunk"]
    return {
        "agentsOnline": sum(1 for sid in ctx.hub.conns if ctx.hub.online(sid)),
        "agentsTotal": len(ctx.settings.servers),
        "tasksTotal": len(counted),
        "tasksFailed": len([i for i in counted if i["status"] == "failed"]),
        "tasksToday": len([i for i in counted if i.get("createdAt", 0) >= today_start]),
        "tasksRunning": len([i for i in counted if i["status"] in ("running", "pending")]),
        "version": "1.1.0",
        "uptimeSeconds": int(time.time() - ctx.started_at),
        "port": ctx.settings.config.port,
        "publicUrl": ctx.settings.config.publicUrl,
    }


@router.get("/api/servers")
async def servers(request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    return {
        "items": [
            {**srv.model_dump(), "serverId": sid, "online": ctx.hub.online(sid)}
            for sid, srv in ctx.settings.servers.items()
        ]
    }


@router.post("/api/servers")
async def create_server(request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    body = await request.json()
    sid = body.get("serverId") or f"srv-{uuid.uuid4().hex[:8]}"
    entry = ServerEntry(
        name=body.get("name", ""),
        agentSecret=body.get("agentSecret") or uuid.uuid4().hex,
        projectTag=body.get("projectTag", ""),
        enable=bool(body.get("enable", True)),
    )
    data = {k: v.model_dump() for k, v in ctx.settings.servers.items()}
    data[sid] = entry.model_dump()
    save_servers(data)
    ctx.settings.reload()
    return {"serverId": sid, "agentSecret": entry.agentSecret}


@router.put("/api/servers/{server_id}")
async def update_server(server_id: str, request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    body = await request.json()
    data = {k: v.model_dump() for k, v in ctx.settings.servers.items()}
    if server_id not in data:
        raise HTTPException(status_code=404, detail="server not found")
    cur = data[server_id]
    cur.update(
        {
            "name": body.get("name", cur.get("name", "")),
            "projectTag": body.get("projectTag", cur.get("projectTag", "")),
            "enable": bool(body.get("enable", cur.get("enable", True))),
            "note": body.get("note", cur.get("note", "")),
        }
    )
    if body.get("agentSecret"):
        cur["agentSecret"] = body["agentSecret"]
    data[server_id] = cur
    save_servers(data)
    ctx.settings.reload()
    return {"ok": True}


@router.delete("/api/servers/{server_id}")
async def delete_server(server_id: str, request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    data = {k: v.model_dump() for k, v in ctx.settings.servers.items()}
    if server_id not in data:
        raise HTTPException(status_code=404, detail="server not found")
    data.pop(server_id)
    save_servers(data)
    ctx.settings.reload()
    return {"ok": True}


@router.get("/api/clients")
async def clients(request: Request) -> dict:
    _auth(request)
    return {
        "items": [
            {"clientId": cid, **c.model_dump()} for cid, c in _ctx(request).settings.clients.items()
        ]
    }


@router.post("/api/clients")
async def create_client(request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    body = await request.json()
    cid = body.get("clientId") or f"cli-{uuid.uuid4().hex[:8]}"
    entry = ClientEntry(
        name=body.get("name", ""),
        enable=bool(body.get("enable", True)),
        allowServerIds=body.get("allowServerIds") or [],
        allowTools=body.get("allowTools") or [],
    )
    data = {k: v.model_dump() for k, v in ctx.settings.clients.items()}
    data[cid] = entry.model_dump()
    save_clients(data)
    ctx.settings.reload()
    return {"clientId": cid}


@router.put("/api/clients/{client_id}")
async def update_client(client_id: str, request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    body = await request.json()
    data = {k: v.model_dump() for k, v in ctx.settings.clients.items()}
    if client_id not in data:
        raise HTTPException(status_code=404, detail="client not found")
    cur = data[client_id]
    cur.update(
        {
            "name": body.get("name", cur.get("name", "")),
            "enable": bool(body.get("enable", cur.get("enable", True))),
            "allowServerIds": body.get("allowServerIds", cur.get("allowServerIds", [])),
            "allowTools": body.get("allowTools", cur.get("allowTools", [])),
        }
    )
    data[client_id] = cur
    save_clients(data)
    ctx.settings.reload()
    return {"ok": True}


@router.delete("/api/clients/{client_id}")
async def delete_client(client_id: str, request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    data = {k: v.model_dump() for k, v in ctx.settings.clients.items()}
    if client_id not in data:
        raise HTTPException(status_code=404, detail="client not found")
    data.pop(client_id)
    save_clients(data)
    ctx.settings.reload()
    return {"ok": True}


@router.get("/api/tasks")
async def tasks(request: Request, state: str | None = None) -> dict:
    _auth(request)
    return {"items": _ctx(request).tasks.list(state)}


@router.post("/api/tasks/{task_id}/kill")
async def kill_task(task_id: str, request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    rec = ctx.tasks.get(task_id)
    conn = ctx.hub.conns.get(rec.server_id)
    if conn:
        from shared.protocol.messages import AgentMessage

        await conn.send(
            AgentMessage(
                msgId=uuid.uuid4().hex,
                traceId=rec.task_id,
                type="cancel",
                payload={"taskId": rec.task_id},
            )
        )
    return ctx.tasks.kill(task_id)


@router.get("/api/logs")
async def logs(request: Request, type: str = "relay", lines: int = 200) -> dict:
    _auth(request)
    mapping = {
        "relay": LOG_DIR / "relay" / "relay.log",
        "audit": LOG_DIR / "audit" / "audit.log",
        "security": LOG_DIR / "security" / "security.log",
    }
    path = mapping.get(type)
    if not path or not path.exists():
        return {"content": ""}
    content = path.read_text(encoding="utf-8", errors="replace")
    return {"content": "\n".join(content.splitlines()[-min(max(lines, 1), 2000):])}


@router.get("/api/backups")
async def backups(request: Request) -> dict:
    _auth(request)
    return {"items": list_backups()}


@router.post("/api/backups")
async def create_backup(request: Request) -> dict:
    _auth(request)
    return {"ok": True, "items": backup_now()}


@router.delete("/api/backups")
async def purge_backups(request: Request) -> dict:
    _auth(request)
    return {"ok": True, "deleted": clear_backups()}


@router.put("/api/password")
async def change_password(request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    body = await request.json()
    current = body.get("current") or ""
    new_password = body.get("new") or ""
    if hashlib.sha256(current.encode()).hexdigest() != ctx.settings.config.adminPasswordSha256:
        raise HTTPException(status_code=400, detail="当前密码错误")
    if len(new_password) < 6:
        raise HTTPException(status_code=400, detail="新密码至少 6 位")
    update_relay({"adminPasswordSha256": hashlib.sha256(new_password.encode()).hexdigest()})
    ctx.settings.reload()
    ctx.admin_auth.reset_lock()
    return {"ok": True}


@router.post("/api/servers/{server_id}/ping")
async def ping_server(server_id: str, request: Request) -> dict:
    _auth(request)
    ctx = _ctx(request)
    if not ctx.hub.online(server_id):
        return {"online": False, "latencyMs": None}
    started = time.time()
    try:
        rec = ctx.tasks.create("admin", server_id, "agent_status", 10)
        await ctx.hub.send_task(rec, {})
        await asyncio.wait_for(asyncio.shield(rec.future), timeout=5)
        return {"online": True, "latencyMs": int((time.time() - started) * 1000)}
    except Exception:  # noqa: BLE001
        return {"online": True, "latencyMs": None}


@router.post("/api/backups/{name}/restore")
async def restore(name: str, request: Request) -> dict:
    _auth(request)
    try:
        restore_backup(name)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _ctx(request).settings.reload()
    return {"ok": True}


def _base_url(request: Request, cfg) -> tuple[str, str]:
    """返回 (http基址, ws基址)。

    优先用 relay.yaml 的 publicUrl（对外地址）；否则按访问面板的 Host 推断。
    """
    if cfg.publicUrl:
        from urllib.parse import urlparse

        parsed = urlparse(cfg.publicUrl)
        scheme = parsed.scheme or "http"
        ws = "wss" if scheme == "https" else "ws"
        return f"{scheme}://{parsed.netloc}", f"{ws}://{parsed.netloc}"
    host = (request.headers.get("host") or request.url.hostname or "127.0.0.1").split(":")[0]
    port = cfg.port
    scheme = "https" if cfg.tls.enabled else "http"
    ws = "wss" if cfg.tls.enabled else "ws"
    default_port = 443 if cfg.tls.enabled else 80
    suffix = "" if port == default_port else f":{port}"
    return f"{scheme}://{host}{suffix}", f"{ws}://{host}{suffix}"


@router.get("/api/access-package")
async def access_package(request: Request) -> dict:
    """给被控端安装用的接入包：地址 + 注册密钥，用户不用手抄 serverId/secret。"""
    _auth(request)
    cfg = _ctx(request).settings.config
    base, ws = _base_url(request, cfg)
    return {
        "version": 1,
        "type": "relay-access",
        "relayUrl": f"{ws}/ws/agent",
        "mcpUrl": f"{base}/mcp",
        "panelUrl": f"{base}/admin/",
        "enrollSecret": cfg.enrollSecret,
        "issuedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "note": "此文件含注册密钥，仅交给目标机管理员，用完即弃。",
    }


@router.get("/api/health-report")
async def health_report(request: Request) -> dict:
    """一键体检：把"哪一步没通 + 怎么修"直接告诉用户。"""
    _auth(request)
    ctx = _ctx(request)
    cfg = ctx.settings.config
    checks: list[dict] = []

    def add(cid: str, level: str, title: str, detail: str, fix: str = "") -> None:
        checks.append({"id": cid, "level": level, "title": title, "detail": detail, "fix": fix})

    add("relay", "ok", "中继服务", "面板能打开，说明服务在运行")
    add(
        "config",
        "ok" if ctx.settings.servers and ctx.settings.clients else "warn",
        "基础配置",
        f"服务器 {len(ctx.settings.servers)} 台 / 客户端 {len(ctx.settings.clients)} 个",
        "去「服务器」页新增目标机，去「ClientId」页新增客户端" if not (ctx.settings.servers and ctx.settings.clients) else "",
    )
    online = [sid for sid in ctx.settings.servers if ctx.hub.online(sid)]
    add(
        "agents",
        "ok" if online else "warn",
        "Agent 在线",
        f"在线 {len(online)} / {len(ctx.settings.servers)} 台",
        "检查目标机 TIS_RelayAgent 服务、能否出站访问本机 10100" if not online else "",
    )
    add(
        "admin-password",
        "warn" if cfg.adminPasswordSha256 == DEFAULT_ADMIN_SHA256 else "ok",
        "管理员密码",
        "仍是默认密码 relay-admin-2026" if cfg.adminPasswordSha256 == DEFAULT_ADMIN_SHA256 else "已修改",
        "运行 scripts/set_admin_password.py 修改后重启服务",
    )
    weak_enroll = cfg.enrollSecret in ("", "enroll-2026")
    add(
        "enroll-secret",
        "warn" if weak_enroll else "ok",
        "注册密钥",
        "仍为默认值，任何人拿到就能注册一台 Agent" if weak_enroll else "已自定义",
        "在「接入设置」里改成随机串",
    )
    add(
        "exposure",
        "warn" if not cfg.ipAllow else "ok",
        "访问白名单",
        "未限制来源 IP（10100 对公网开放）" if not cfg.ipAllow else f"已限制 {len(cfg.ipAllow)} 个 IP",
        "在「接入设置」填办公 IP，或收敛云安全组",
    )
    missing = [p for p in cfg.pathAllow if not Path(p).exists()]
    add(
        "paths",
        "warn" if missing else "ok",
        "路径白名单",
        f"目录 {len(cfg.pathAllow)} 个" + (f"，其中不存在：{', '.join(missing)}" if missing else ""),
        "改成目标机上真实存在的目录（注意：改完要重启中继）" if missing else "",
    )
    add(
        "tls",
        "warn" if not cfg.tls.enabled else "ok",
        "传输加密",
        "未启用 TLS" if not cfg.tls.enabled else "已启用",
        "公网长期使用建议配证书并在环境变量设置 RELAY_TLS_CERT/KEY",
    )
    ok = sum(1 for c in checks if c["level"] == "ok")
    return {"ok": ok, "total": len(checks), "checks": checks, "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S")}
