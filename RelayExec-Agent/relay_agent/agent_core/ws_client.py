import asyncio
import json
import socket
import time
import uuid

import websockets

from relay_agent.agent_core.browser import BrowserSession
from relay_agent.agent_core.executor import PathGuard, dispatch
from relay_agent.agent_core.transfer import TransferManager
from relay_agent.config.loader import Runtime
from shared.protocol.errors import RelayError


class AgentClient:
    def __init__(self, runtime: Runtime) -> None:
        self.rt = runtime
        self.transfers = TransferManager()
        self.browser = BrowserSession()

    async def run_forever(self) -> None:
        backoff = 1
        while True:
            try:
                async with websockets.connect(
                    self.rt.config.relayUrl, ping_interval=None, max_size=16 * 1024 * 1024
                ) as ws:
                    await self._handshake(ws)
                    self.rt.connected = True
                    backoff = 1
                    hb = asyncio.create_task(self._heartbeat(ws))
                    try:
                        async for raw in ws:
                            await self._on_message(ws, json.loads(raw))
                    finally:
                        hb.cancel()
                        self.rt.connected = False
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                self.rt.connected = False
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)

    async def _handshake(self, ws) -> None:
        cfg = self.rt.config
        await ws.send(
            json.dumps(
                {
                    "msgId": uuid.uuid4().hex,
                    "type": "auth",
                    "payload": {
                        "serverId": cfg.serverId,
                        "agentSecret": cfg.agentSecret,
                        "agentVersion": "0.1.0",
                        "hostname": socket.gethostname(),
                    },
                }
            )
        )
        ack = json.loads(await ws.recv())
        payload = ack.get("payload", {})
        if not payload.get("ok"):
            raise RuntimeError("auth failed")
        if payload.get("serverId") and payload.get("agentSecret"):
            cfg = self.rt.config.model_copy(deep=True)
            cfg.serverId = payload["serverId"]
            cfg.agentSecret = payload["agentSecret"]
            self.rt.update(cfg)

    async def _heartbeat(self, ws) -> None:
        while True:
            await asyncio.sleep(10)
            self.rt.reload_if_changed()
            await ws.send(
                json.dumps({"msgId": uuid.uuid4().hex, "type": "heartbeat", "payload": {"ts": int(time.time())}})
            )

    async def _on_message(self, ws, msg: dict) -> None:
        kind = msg.get("type")
        payload = msg.get("payload") or {}
        if kind == "task":
            asyncio.create_task(self._run_task(ws, msg))
        elif kind == "cancel":
            task = self.rt.tasks.get(payload.get("taskId", ""))
            if task:
                task.cancel()

    async def _send(self, ws, kind: str, payload: dict, trace: str = "") -> None:
        await ws.send(
            json.dumps({"msgId": uuid.uuid4().hex, "traceId": trace, "type": kind, "payload": payload})
        )

    async def _run_task(self, ws, msg: dict) -> None:
        payload = msg.get("payload") or {}
        task_id = payload.get("taskId", "")
        trace = msg.get("traceId") or task_id
        action = payload.get("action", "")
        data = payload.get("data") or {}
        self.rt.tasks[task_id] = asyncio.current_task()
        await self._send(ws, "progress", {"taskId": task_id, "percent": 0, "message": "running"}, trace)
        guard = PathGuard(self.rt.config.pathAllow)
        try:
            self.rt.reload_if_changed()
            self.rt.check(payload.get("clientId", ""), action)
            if action.startswith("browser_"):
                result = await self.browser.handle(action, data)
            elif action == "agent_status":
                result = {
                    "connected": True,
                    "serverId": self.rt.config.serverId,
                    "switches": self.rt.config.switches.model_dump(),
                }
            elif action == "file_upload_start":
                result = self.transfers.upload_start(data)
            elif action == "file_upload_chunk":
                result = self.transfers.upload_chunk(
                    data.get("transferId", ""), int(data.get("chunkIndex") or 0), data.get("chunkData", "")
                )
            elif action == "file_upload_finish":
                result = self.transfers.upload_finish(data.get("transferId", ""), guard)
            elif action == "file_upload_cancel":
                result = self.transfers.upload_cancel(data.get("transferId", ""))
            elif action == "file_download_start":
                result = self.transfers.download_start(data, guard)
            elif action == "file_download_chunk":
                result = self.transfers.download_chunk(
                    data.get("transferId", ""), int(data.get("chunkIndex") or 0), guard
                )
            elif action == "file_download_cancel":
                result = self.transfers.download_cancel(data.get("transferId", ""))
            else:
                result = await dispatch(action, data, guard, self.rt.config.pythonPath)
            ok = bool(result.get("success", True))
            stdout = result.get("stdout")
            if stdout is None:
                stdout = json.dumps(result, ensure_ascii=False)
            await self._send(
                ws,
                "result",
                {
                    "taskId": task_id,
                    "success": ok,
                    "exitCode": result.get("exitCode", 0 if ok else 1),
                    "stdout": stdout,
                    "stderr": result.get("stderr", ""),
                    "durationMs": result.get("durationMs", 0),
                    "pythonUsed": result.get("pythonUsed", ""),
                },
                trace,
            )
        except RelayError as exc:
            await self._send(
                ws,
                "result",
                {"taskId": task_id, "success": False, "exitCode": -1, "stdout": "", "stderr": str(exc)},
                trace,
            )
        except asyncio.CancelledError:
            await self._send(
                ws,
                "result",
                {"taskId": task_id, "success": False, "exitCode": -1, "stdout": "", "stderr": "killed"},
                trace,
            )
        except Exception as exc:  # noqa: BLE001
            await self._send(
                ws,
                "result",
                {"taskId": task_id, "success": False, "exitCode": -1, "stdout": "", "stderr": str(exc)},
                trace,
            )
        finally:
            self.rt.tasks.pop(task_id, None)
