import json
import sys
from pathlib import Path

from shared.protocol.config_models import AgentConfig
from shared.protocol.errors import ErrorCode, RelayError


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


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


class Runtime:
    def __init__(self) -> None:
        ensure_dirs()
        self.config = load_config()
        self.mtime = CONFIG_PATH.stat().st_mtime
        self.tasks: dict[str, object] = {}
        self.connected = False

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
        if cfg.whitelistEnabled:
            hit = [w for w in cfg.whitelist if w.clientId == client_id and w.enable]
            if not hit:
                raise RelayError(ErrorCode.E_AUTH, "client not in local whitelist")
