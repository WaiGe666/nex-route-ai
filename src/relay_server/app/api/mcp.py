import asyncio
import json
import time
import uuid

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from shared.protocol.errors import ErrorCode, RelayError
from shared.protocol.messages import AgentMessage
from shared.protocol.tools import TOOLS, tool_by_name

router = APIRouter()

PROTOCOL_VERSION = "2025-03-26"

# 这些工具的结果本身是 JSON，需要解包后直接返回，避免客户端二次解析 stdout。
_STRUCTURED_TOOLS = {
    "file_list",
    "file_stat",
    "file_search",
    "file_delete",
    "file_upload_start",
    "file_upload_chunk",
    "file_upload_finish",
    "file_upload_cancel",
    "file_download_start",
    "file_download_chunk",
    "file_download_cancel",
    "log_tail",
    "agent_status",
    "browser_tabs",
    "browser_open",
    "browser_navigate",
    "browser_snapshot",
    "browser_get_text",
    "browser_screenshot",
    "browser_close",
    "browser_bookmarks",
    "browser_history",
}


def _unwrap(name: str, snap: dict) -> dict:
    out = snap.get("stdout") or ""
    if name in _STRUCTURED_TOOLS and isinstance(out, str) and out.startswith("{"):
        try:
            data = json.loads(out)
        except json.JSONDecodeError:
            return snap
        if isinstance(data, dict):
            return {"taskId": snap.get("taskId"), "status": snap.get("status"), **data}
    return snap


def _ok(req_id, result) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _err(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _text(payload: dict, is_error: bool = False) -> dict:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "isError": is_error,
    }


def _validate(name: str, args: dict) -> None:
    tool = tool_by_name(name)
    if not tool:
        raise RelayError(ErrorCode.E_BAD_REQUEST, f"unknown tool {name}")
    missing = [k for k in tool["inputSchema"]["required"] if k not in args]
    if missing:
        raise RelayError(ErrorCode.E_BAD_REQUEST, f"missing {','.join(missing)}")


async def _call_tool(ctx, client_id: str, entry, name: str, args: dict) -> dict:
    _validate(name, args)
    if name == "list_servers":
        ctx.auth.check_tool(entry, name)
        out = []
        for sid in entry.allowServerIds:
            srv = ctx.settings.servers.get(sid)
            if srv:
                out.append(
                    {
                        "serverId": sid,
                        "name": srv.name,
                        "projectTag": srv.projectTag,
                        "enable": srv.enable,
                        "online": ctx.hub.online(sid),
                    }
                )
        return {"servers": out}

    if name in ("task_status", "task_output", "task_kill"):
        ctx.auth.check_tool(entry, name)
        rec = ctx.tasks.get(args["taskId"])
        if rec.client_id != client_id:
            raise RelayError(ErrorCode.E_TASK_NOT_FOUND, args["taskId"])

    if name == "task_status":
        return rec.snapshot()
    if name == "task_output":
        return ctx.tasks.output(args["taskId"], int(args.get("offset") or 0))
    if name == "task_kill":
        conn = ctx.hub.conns.get(rec.server_id)
        if conn:
            await conn.send(
                AgentMessage(
                    msgId=uuid.uuid4().hex,
                    traceId=rec.task_id,
                    type="cancel",
                    payload={"taskId": rec.task_id},
                )
            )
        return ctx.tasks.kill(args["taskId"])

    transfer_tools = {
        "file_upload_chunk",
        "file_upload_finish",
        "file_upload_cancel",
        "file_download_chunk",
        "file_download_cancel",
    }
    if name in transfer_tools:
        transfer_id = args.get("transferId", "")
        owner = ctx.transfers.get(transfer_id)
        if not owner or owner[1] != client_id:
            raise RelayError(ErrorCode.E_TRANSFER, "unknown transfer")
        server_id = owner[0]
        ctx.auth.check_server(entry, server_id)
        if name.endswith(("finish", "cancel")):
            ctx.transfers.pop(transfer_id, None)
    else:
        server_id = args.get("serverId") or ""
        ctx.auth.check_server(entry, server_id)
    ctx.auth.check_tool(entry, name)

    if name == "exec_shell":
        ctx.blacklist.check(args.get("command") or "")
    if args.get("cwd"):
        ctx.paths.check(args["cwd"])
    if args.get("remotePath"):
        ctx.paths.check(args["remotePath"])

    data = {k: v for k, v in args.items() if k != "serverId"}
    if name in ("file_upload_start", "file_download_start"):
        transfer_id = args.get("transferId") or uuid.uuid4().hex
        data["transferId"] = transfer_id
        ctx.transfers[transfer_id] = (server_id, client_id)
    timeout = min(int(args.get("timeout") or 60), 3600)
    rec = ctx.tasks.create(client_id, server_id, name, timeout)
    await ctx.hub.send_task(rec, data)
    if args.get("wait", True) is False:
        return {"taskId": rec.task_id, "status": "running"}
    sync_wait = min(ctx.settings.config.syncWaitSeconds, timeout)
    try:
        snap = await asyncio.wait_for(asyncio.shield(rec.future), timeout=sync_wait)
    except TimeoutError:
        return {"taskId": rec.task_id, "status": "running"}
    return _unwrap(name, snap)


@router.post("/mcp")
async def mcp(request: Request):
    ctx = request.app.state.ctx
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse(_err(None, -32700, "parse error"), status_code=400)

    req_id = body.get("id")
    method = body.get("method") or ""
    params = body.get("params") or {}
    if method.startswith("notifications/"):
        return Response(status_code=202)

    client_id = request.headers.get("x-client-id", "")
    secret = request.headers.get("x-client-secret", "")
    if not secret:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            secret = auth[7:]

    try:
        entry = ctx.auth.client(client_id, secret)
        if method == "initialize":
            return _ok(
                req_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "relay-exec", "version": "0.1.0"},
                },
            )
        if method == "ping":
            return _ok(req_id, {})
        if method == "tools/list":
            return _ok(req_id, {"tools": TOOLS})
        if method == "tools/call":
            ctx.limiter.check(client_id)
            if not ctx.settings.config.globalEnabled:
                raise RelayError(ErrorCode.E_TOOL_DENIED, "global switch disabled")
            msg_id = request.headers.get("x-msg-id", "")
            if msg_id:
                ctx.replay.check(msg_id)
            name = params.get("name") or ""
            args = params.get("arguments") or {}
            started = time.time()
            result = await _call_tool(ctx, client_id, entry, name, args)
            trace_id = request.headers.get("x-trace-id") or str(req_id)
            ctx.audit.audit(
                event="tool_call",
                traceId=trace_id,
                clientId=client_id,
                serverId=args.get("serverId", ""),
                tool=name,
                durationMs=int((time.time() - started) * 1000),
                result="success",
                args=args,
            )
            return _ok(req_id, _text(result))
        return _err(req_id, -32601, f"method not found: {method}")
    except RelayError as exc:
        ctx.audit.security(event="denied", clientId=client_id, code=exc.code.value, detail=str(exc))
        status = 401 if exc.code is ErrorCode.E_AUTH else 200
        return JSONResponse(_err(req_id, -32000, str(exc)), status_code=status)
