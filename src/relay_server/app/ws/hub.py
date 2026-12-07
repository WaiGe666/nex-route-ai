import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field

from fastapi import WebSocket

from relay_server.app.core.tasks import TaskManager, TaskRecord
from relay_server.audit.logger import AuditLogger
from shared.protocol.errors import ErrorCode, RelayError
from shared.protocol.messages import AgentMessage

logger = logging.getLogger("relay.ws")


@dataclass
class AgentConn:
    server_id: str
    websocket: WebSocket
    version: str = ""
    last_seen: float = field(default_factory=time.time)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def send(self, msg: AgentMessage) -> None:
        async with self.lock:
            await self.websocket.send_json(msg.model_dump())

    async def close(self) -> None:
        try:
            await self.websocket.close()
        except Exception as exc:  # noqa: BLE001
            logger.debug("close failed: %s", exc)


class AgentHub:
    def __init__(self, tasks: TaskManager, audit: AuditLogger) -> None:
        self.tasks = tasks
        self.audit = audit
        self.conns: dict[str, AgentConn] = {}

    def online(self, server_id: str) -> bool:
        conn = self.conns.get(server_id)
        return bool(conn and time.time() - conn.last_seen <= 30)

    def register(self, conn: AgentConn) -> None:
        old = self.conns.get(conn.server_id)
        if old and old is not conn:
            asyncio.create_task(old.close())
        self.conns[conn.server_id] = conn

    def unregister(self, server_id: str, conn: AgentConn) -> None:
        if self.conns.get(server_id) is conn:
            self.conns.pop(server_id, None)
        self.tasks.fail_server(server_id, ErrorCode.E_AGENT_OFFLINE)

    async def send_task(self, rec: TaskRecord, data: dict) -> None:
        conn = self.conns.get(rec.server_id)
        if not conn or not self.online(rec.server_id):
            raise RelayError(ErrorCode.E_AGENT_OFFLINE, rec.server_id)
        msg = AgentMessage(
            msgId=uuid.uuid4().hex,
            traceId=rec.task_id,
            type="task",
            payload={
                "taskId": rec.task_id,
                "clientId": rec.client_id,
                "action": rec.action,
                "timeout": rec.timeout,
                "data": data,
            },
        )
        await conn.send(msg)
        self.tasks.mark_running(rec.task_id)

    async def handle(self, conn: AgentConn, msg: AgentMessage) -> None:
        conn.last_seen = time.time()
        if msg.type == "heartbeat":
            await conn.send(AgentMessage(msgId=uuid.uuid4().hex, type="heartbeat_ack", payload={"ts": int(time.time())}))
        elif msg.type == "progress":
            self.audit.audit(event="progress", taskId=msg.payload.get("taskId"), percent=msg.payload.get("percent"))
        elif msg.type == "result":
            self.tasks.resolve(msg.payload.get("taskId", ""), msg.payload)
            self.audit.audit(event="task_result", taskId=msg.payload.get("taskId"), success=msg.payload.get("success"))
