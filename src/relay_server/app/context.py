import time
from dataclasses import dataclass

from relay_server.app.core.tasks import TaskManager
from relay_server.app.ws.hub import AgentHub
from relay_server.audit.logger import AuditLogger
from relay_server.config.loader import DATA_DIR, LOG_DIR, Settings
from relay_server.security.admin_auth import AdminAuth
from relay_server.security.guards import (
    AuthService,
    CommandBlacklist,
    PathGuard,
    RateLimiter,
    ReplayGuard,
)


@dataclass
class AppContext:
    settings: Settings
    audit: AuditLogger
    auth: AuthService
    limiter: RateLimiter
    replay: ReplayGuard
    blacklist: CommandBlacklist
    paths: PathGuard
    tasks: TaskManager
    hub: AgentHub
    admin_auth: AdminAuth
    transfers: dict[str, tuple[str, str]]
    started_at: float = 0.0

    @classmethod
    def build(cls) -> "AppContext":
        settings = Settings()
        audit = AuditLogger(LOG_DIR)
        auth = AuthService(settings)
        limiter = RateLimiter(settings.config.limits.perClientQps)
        replay = ReplayGuard()
        blacklist = CommandBlacklist(
            settings.blacklist.get("patterns", []), settings.blacklist.get("dbTools", [])
        )
        paths = PathGuard(settings.config.pathAllow)
        tasks = TaskManager(path=DATA_DIR / "tasks.json")
        hub = AgentHub(tasks, audit)
        return cls(
            settings, audit, auth, limiter, replay, blacklist, paths, tasks, hub, AdminAuth(settings), {}, time.time()
        )
