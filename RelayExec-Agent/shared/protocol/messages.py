from typing import Any, Literal

from pydantic import BaseModel, Field

MessageType = Literal[
    "auth", "auth_ack", "task", "progress", "result", "cancel", "heartbeat", "heartbeat_ack"
]


class AgentMessage(BaseModel):
    """WS 通用信封。"""

    msgId: str
    traceId: str = ""
    type: MessageType
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentAuth(BaseModel):
    serverId: str = ""
    agentSecret: str
    agentVersion: str = "0.1.0"
    hostname: str = ""


class TaskSpec(BaseModel):
    taskId: str
    clientId: str
    action: str
    timeout: int = 60
    data: dict[str, Any] = Field(default_factory=dict)


class Progress(BaseModel):
    taskId: str
    percent: int = 0
    message: str = ""


class TaskResult(BaseModel):
    taskId: str
    success: bool
    exitCode: int | None = None
    stdout: str = ""
    stderr: str = ""
    durationMs: int = 0


class Heartbeat(BaseModel):
    ts: int = 0
