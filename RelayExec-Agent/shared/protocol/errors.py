from enum import Enum


class ErrorCode(str, Enum):
    E_AUTH = "E_AUTH"
    E_SERVER_DENIED = "E_SERVER_DENIED"
    E_TOOL_DENIED = "E_TOOL_DENIED"
    E_RATE_LIMIT = "E_RATE_LIMIT"
    E_BLACKLIST = "E_BLACKLIST"
    E_PATH_DENIED = "E_PATH_DENIED"
    E_AGENT_OFFLINE = "E_AGENT_OFFLINE"
    E_TIMEOUT = "E_TIMEOUT"
    E_TASK_NOT_FOUND = "E_TASK_NOT_FOUND"
    E_REPLAY = "E_REPLAY"
    E_TRANSFER = "E_TRANSFER"
    E_BAD_REQUEST = "E_BAD_REQUEST"


class RelayError(Exception):
    """带标准错误码的业务异常。"""

    def __init__(self, code: ErrorCode, message: str = ""):
        self.code = code
        self.message = message or code.value
        super().__init__(f"{self.code.value}: {self.message}")
