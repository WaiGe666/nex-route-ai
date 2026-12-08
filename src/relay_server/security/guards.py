import re
import time
from collections import defaultdict, deque
from pathlib import Path

from relay_server.config.loader import Settings
from shared.protocol.config_models import ClientEntry
from shared.protocol.errors import ErrorCode, RelayError


class AuthService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def client(self, client_id: str, secret: str) -> ClientEntry:
        entry = self.settings.clients.get(client_id)
        if not entry or not entry.enable:
            raise RelayError(ErrorCode.E_AUTH, "client not found or disabled")
        if not secret:
            raise RelayError(ErrorCode.E_AUTH, "missing secret")
        secrets = {
            self.settings.servers[sid].agentSecret
            for sid in entry.allowServerIds
            if sid in self.settings.servers
        }
        if secret not in secrets:
            raise RelayError(ErrorCode.E_AUTH, "bad secret")
        return entry

    def check_server(self, entry: ClientEntry, server_id: str) -> None:
        if server_id not in entry.allowServerIds:
            raise RelayError(ErrorCode.E_SERVER_DENIED, server_id)
        srv = self.settings.servers.get(server_id)
        if not srv or not srv.enable:
            raise RelayError(ErrorCode.E_SERVER_DENIED, server_id)

    def check_tool(self, entry: ClientEntry, tool: str) -> None:
        if entry.allowTools and tool not in entry.allowTools:
            raise RelayError(ErrorCode.E_TOOL_DENIED, tool)


class RateLimiter:
    def __init__(self, qps: int) -> None:
        self.qps = max(qps, 1)
        self.hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.time()
        q = self.hits[key]
        while q and now - q[0] > 1.0:
            q.popleft()
        if len(q) >= self.qps:
            raise RelayError(ErrorCode.E_RATE_LIMIT, key)
        q.append(now)


class ReplayGuard:
    def __init__(self, window: int = 300) -> None:
        self.window = window
        self.seen: dict[str, float] = {}

    def check(self, msg_id: str) -> None:
        now = time.time()
        for k in [k for k, t in self.seen.items() if now - t > self.window]:
            self.seen.pop(k, None)
        if msg_id in self.seen:
            raise RelayError(ErrorCode.E_REPLAY, msg_id)
        self.seen[msg_id] = now


class CommandBlacklist:
    def __init__(self, patterns: list[str], db_tools: list[str]) -> None:
        self.rules = [re.compile(p, re.IGNORECASE) for p in patterns]
        self.db_tools = [t.lower() for t in db_tools]

    def check(self, command: str) -> None:
        low = command.lower()
        for tool in self.db_tools:
            if re.search(rf"\b{re.escape(tool)}\b", low):
                raise RelayError(ErrorCode.E_BLACKLIST, f"db tool blocked: {tool}")
        for rule in self.rules:
            if rule.search(command):
                raise RelayError(ErrorCode.E_BLACKLIST, rule.pattern)


class PathGuard:
    """路径白名单；roots 为空表示不限制（放开所有路径）。"""

    def __init__(self, roots: list[str]) -> None:
        self.roots = [Path(r).resolve() for r in roots if r]

    def check(self, remote_path: str) -> None:
        if not self.roots:
            return
        try:
            target = Path(remote_path).resolve()
        except Exception as exc:
            raise RelayError(ErrorCode.E_PATH_DENIED, str(exc)) from exc
        if not any(str(target).lower().startswith(str(r).lower()) for r in self.roots):
            raise RelayError(ErrorCode.E_PATH_DENIED, remote_path)
