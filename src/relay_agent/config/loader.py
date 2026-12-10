import asyncio
import json
import sys
from pathlib import Path

from shared.paths import app_data_dir
from shared.protocol.config_models import AgentConfig
from shared.protocol.errors import ErrorCode, RelayError


def _base_dir() -> Path:
    """Agent 的运行目录：<程序根>/_app/relay_agent。"""
    return app_data_dir() / "relay_agent"


CONFIG_DIR = _base_dir() / "config"
CONFIG_PATH = CONFIG_DIR / "agent_config.json"
ROOT_DIR = _base_dir()
LOG_DIR = ROOT_DIR / "logs"
TMP_DIR = ROOT_DIR / "tmp"


def ensure_dirs() -> None:
    for p in (CONFIG_DIR, LOG_DIR, TMP_DIR, TMP_DIR / "transfers"):
        p.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(
            json.dumps(AgentConfig().model_dump(), ensure_ascii=False, indent=2), encoding="utf-8"
        )


def load_config() -> AgentConfig:
    ensure_dirs()
    return AgentConfig(**json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig")))


def save_config(cfg: AgentConfig) -> None:
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CONFIG_PATH)


_SWITCH_BY_ACTION = {
    "exec_shell": "enableShellExec",
    "exec_python": "enablePythonExec",
    "file_upload_start": "enableFileUpload",
    "file_upload_chunk": "enableFileUpload",
    "file_upload_finish": "enableFileUpload",
    "file_upload_cancel": "enableFileUpload",
    "file_download_start": "enableFileDownload",
    "file_download_chunk": "enableFileDownload",
    "file_download_cancel": "enableFileDownload",
    "file_delete": "enableFileDelete",
    "service_control": "enableSystemOp",
}

# 操作级权限：默认全开，面板可以逐项关闭
_PERM_BY_ACTION = {
    "exec_shell": ("exec", "shell"),
    "exec_python": ("exec", "python"),
    "file_list": ("files", "read"),
    "file_stat": ("files", "read"),
    "file_search": ("files", "read"),
    "log_tail": ("files", "read"),
    "file_delete": ("files", "delete"),
    "file_upload_start": ("files", "write"),
    "file_upload_chunk": ("files", "write"),
    "file_upload_finish": ("files", "write"),
    "file_upload_cancel": ("files", "write"),
    "file_download_start": ("files", "download"),
    "file_download_chunk": ("files", "download"),
    "file_download_cancel": ("files", "download"),
    "service_control": ("system", "service"),
    "browser_tabs": ("browser", "read"),
    "browser_snapshot": ("browser", "read"),
    "browser_get_text": ("browser", "read"),
    "browser_screenshot": ("browser", "read"),
    "browser_bookmarks": ("browser", "read"),
    "browser_history": ("browser", "read"),
    "browser_open": ("browser", "control"),
    "browser_navigate": ("browser", "control"),
    "browser_close": ("browser", "control"),
}


class Runtime:
    def __init__(self) -> None:
        ensure_dirs()
        self.config = load_config()
        self.mtime = CONFIG_PATH.stat().st_mtime
        self.tasks: dict[str, object] = {}
        self.connected = False
        # App 窗口关闭后暂停与中继的连接（服务进程仍在，只是断开 WebSocket）
        self.paused = False
        self.ws = None
        self._resume_event = asyncio.Event()
        self._resume_event.set()
        from relay_agent.agent_core.history import HistoryStore

        self.history = HistoryStore(self.config.historyLimit)

    def pause(self) -> None:
        self.paused = True
        self.connected = False
        self._resume_event.clear()

    def resume(self) -> None:
        self.paused = False
        self._resume_event.set()

    async def wait_resume(self) -> None:
        await self._resume_event.wait()

    async def close_ws(self) -> None:
        ws, self.ws = self.ws, None
        if ws is not None:
            try:
                await ws.close()
            except Exception:  # noqa: BLE001
                pass

    def reload_if_changed(self) -> bool:
        mtime = CONFIG_PATH.stat().st_mtime
        if mtime != self.mtime:
            self.config = load_config()
            self.mtime = mtime
            return True
        return False

    def update(self, cfg: AgentConfig) -> None:
        save_config(cfg)
        self.config = cfg
        self.mtime = CONFIG_PATH.stat().st_mtime

    def check(self, client_id: str, action: str) -> None:
        cfg = self.config
        if not cfg.switches.enableAgent:
            raise RelayError(ErrorCode.E_TOOL_DENIED, "agent disabled")
        sw = _SWITCH_BY_ACTION.get(action)
        if sw and not getattr(cfg.switches, sw):
            raise RelayError(ErrorCode.E_TOOL_DENIED, f"{sw}=false")
        perm = _PERM_BY_ACTION.get(action)
        if perm:
            group, key = perm
            if not getattr(getattr(cfg.permissions, group), key):
                raise RelayError(ErrorCode.E_TOOL_DENIED, f"permissions.{group}.{key}=false")
        if cfg.whitelistEnabled:
            hit = [w for w in cfg.whitelist if w.clientId == client_id and w.enable]
            if not hit:
                raise RelayError(ErrorCode.E_AUTH, "client not in local whitelist")

    def check_db(self, sql: str) -> str:
        """按 SQL 首关键字校验数据库权限，返回语句类型。"""
        from relay_agent.agent_core.sqlguard import classify

        kind = classify(sql)
        if self.config.database.readOnly and kind not in ("select", "comment"):
            raise RelayError(ErrorCode.E_TOOL_DENIED, "database is read-only")
        if not getattr(self.config.permissions.db, kind):
            raise RelayError(ErrorCode.E_TOOL_DENIED, f"permissions.db.{kind}=false")
        return kind
