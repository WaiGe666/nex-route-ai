"""管理面板登录与会话。"""
import hashlib
import time
import uuid

from relay_server.config.loader import Settings


class AdminAuth:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.sessions: dict[str, float] = {}
        self.fails: dict[str, tuple[int, float]] = {}

    def login(self, ip: str, username: str, password: str) -> str:
        now = time.time()
        count, until = self.fails.get(ip, (0, 0.0))
        if count >= 5 and now < until:
            raise PermissionError("too many failures, locked for 15 minutes")
        cfg = self.settings.config
        digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
        if username != cfg.adminUser or digest != cfg.adminPasswordSha256:
            count = count + 1 if now < until or count < 5 else 1
            until = now + 900 if count >= 5 else 0.0
            self.fails[ip] = (count, until)
            raise PermissionError("bad username or password")
        self.fails.pop(ip, None)
        token = uuid.uuid4().hex
        self.sessions[token] = now + 8 * 3600
        return token

    def verify(self, token: str) -> bool:
        expiry = self.sessions.get(token)
        return bool(expiry and expiry >= time.time())

    def logout(self, token: str) -> None:
        self.sessions.pop(token, None)

    def reset_lock(self) -> None:
        """清空登录失败计数（改密码后调用）。"""
        self.fails.clear()
