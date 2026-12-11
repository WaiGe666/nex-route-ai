import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from relay_server.app.api import admin, health, mcp, transfer
from relay_server.app.context import AppContext
from relay_server.app.ws.hub import AgentConn
from relay_server.config.loader import LOG_DIR, save_servers, update_relay
from shared.paths import resource_path
from shared.protocol.messages import AgentAuth, AgentMessage

(LOG_DIR / "relay").mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    handlers=[
        RotatingFileHandler(
            LOG_DIR / "relay" / "relay.log", maxBytes=100 * 1024 * 1024, backupCount=10, encoding="utf-8"
        ),
        logging.StreamHandler(),
    ],
)


async def _monitor(app: FastAPI) -> None:
    while True:
        await asyncio.sleep(5)
        ctx: AppContext = app.state.ctx
        now = time.time()
        for sid, conn in list(ctx.hub.conns.items()):
            if now - conn.last_seen > 30:
                ctx.hub.unregister(sid, conn)
                await conn.close()
                ctx.audit.security(event="agent_offline", serverId=sid)


def _detect_public_url(ctx: AppContext) -> None:
    """首次启动自动探测公网 IP，写入 publicUrl，避免接入包写成 127.0.0.1。"""
    cfg = ctx.settings.config
    if cfg.publicUrl:
        return
    import urllib.request

    for url in ("https://api.ipify.org", "https://ifconfig.me/ip"):
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                ip = resp.read().decode("utf-8", "ignore").strip()
        except Exception:  # noqa: BLE001
            continue
        if ip and ip.count(".") == 3 and len(ip) <= 64:
            try:
                update_relay({"publicUrl": f"http://{ip}:{cfg.port}"})
                ctx.settings.reload()
            except Exception:  # noqa: BLE001
                pass
            return


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.ctx = AppContext.build()
    app.state.ctx.audit.archive()
    task = asyncio.create_task(_monitor(app))
    asyncio.create_task(asyncio.to_thread(_detect_public_url, app.state.ctx))
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(title="RelayExec", lifespan=lifespan)


@app.middleware("http")
async def ip_guard(request: Request, call_next):
    ctx: AppContext | None = getattr(request.app.state, "ctx", None)
    allow = ctx.settings.config.ipAllow if ctx else []
    if allow and request.url.path in ("/mcp", "/transfer/upload"):
        client_ip = request.client.host if request.client else ""
        if client_ip not in allow:
            ctx.audit.security(event="ip_denied", ip=client_ip, path=request.url.path)
            return JSONResponse({"error": "ip not allowed"}, status_code=403)
    return await call_next(request)


app.include_router(health.router)
app.include_router(mcp.router)
app.include_router(transfer.router)
app.include_router(admin.router, prefix="/admin")


@app.websocket("/ws/agent")
async def ws_agent(websocket: WebSocket) -> None:
    ctx: AppContext = websocket.app.state.ctx
    allow = ctx.settings.config.ipAllow
    client_ip = websocket.client.host if websocket.client else ""
    if allow and client_ip not in allow:
        await websocket.close(code=1008)
        ctx.audit.security(event="ip_denied", ip=client_ip, path="/ws/agent")
        return
    await websocket.accept()
    conn: AgentConn | None = None
    try:
        msg = AgentMessage(**await websocket.receive_json())
        if msg.type != "auth":
            await websocket.close(code=1008)
            return
        auth = AgentAuth(**msg.payload)
        srv = ctx.settings.servers.get(auth.serverId) if auth.serverId else None
        ok = bool(srv and srv.enable and srv.agentSecret == auth.agentSecret)
        extra: dict = {}
        if not ok and ctx.settings.config.enrollEnabled and auth.agentSecret == ctx.settings.config.enrollSecret:
            sid = f"srv-{uuid.uuid4().hex[:8]}"
            secret = uuid.uuid4().hex
            data = {k: v.model_dump() for k, v in ctx.settings.servers.items()}
            data[sid] = {
                "name": auth.hostname or f"自动注册-{sid}",
                "agentSecret": secret,
                "projectTag": "auto",
                "enable": True,
                "agentVersion": auth.agentVersion,
                "note": "",
                "lastIp": client_ip,
                "lastSeenAt": time.time(),
            }
            save_servers(data)
            ctx.settings.reload()
            auth = AgentAuth(
                serverId=sid,
                agentSecret=secret,
                agentVersion=auth.agentVersion,
                hostname=auth.hostname,
            )
            ok = True
            extra = {"serverId": sid, "agentSecret": secret, "projectTag": "auto", "autoRegistered": True}
            ctx.audit.audit(event="agent_enrolled", serverId=sid, hostname=auth.hostname)
        await websocket.send_json(
            AgentMessage(
                msgId=uuid.uuid4().hex,
                type="auth_ack",
                payload={"ok": ok, "reason": "" if ok else "auth failed", **extra},
            ).model_dump()
        )
        if not ok:
            await websocket.close(code=1008)
            return
        # 每次上线更新来源 IP / 最后在线 / Agent 版本（只在变化时写盘）
        srv_now = ctx.settings.servers.get(auth.serverId)
        if srv_now and (
            srv_now.lastIp != client_ip
            or not srv_now.lastSeenAt
            or srv_now.agentVersion != auth.agentVersion
        ):
            data = {k: v.model_dump() for k, v in ctx.settings.servers.items()}
            cur = data[auth.serverId]
            cur["lastIp"] = client_ip
            cur["lastSeenAt"] = time.time()
            cur["agentVersion"] = auth.agentVersion
            save_servers(data)
            ctx.settings.reload()
        conn = AgentConn(auth.serverId, websocket, auth.agentVersion)
        ctx.hub.register(conn)
        ctx.audit.audit(event="agent_online", serverId=auth.serverId, version=auth.agentVersion)
        while True:
            raw = await websocket.receive_json()
            await ctx.hub.handle(conn, AgentMessage(**raw))
            # 授权可能已被撤销（服务器被禁用 / 删除 / 换了密钥）：
            # WebSocket 只在握手时鉴权一次，这里每次收到消息（含心跳）再校验，
            # 撤销后最多一个心跳周期（10 秒）主动断开，面板随之下线。
            srv_now = ctx.settings.servers.get(conn.server_id)
            if not srv_now or not srv_now.enable or srv_now.agentSecret != auth.agentSecret:
                ctx.audit.security(event="agent_revoked", serverId=conn.server_id)
                await websocket.close(code=1008)
                break
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # noqa: BLE001
        ctx.audit.security(event="ws_error", detail=str(exc))
    finally:
        if conn:
            ctx.hub.unregister(conn.server_id, conn)
            ctx.audit.security(event="agent_disconnect", serverId=conn.server_id)


_web = resource_path("relay_server/web")
if _web.exists():
    app.mount("/admin", StaticFiles(directory=str(_web), html=True), name="admin")
