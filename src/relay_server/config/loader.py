import os
import shutil
import time
from pathlib import Path

import yaml

from shared.paths import app_data_dir
from shared.protocol.config_models import ClientEntry, RelayConfig, ServerEntry
from shared.protocol.tools import TOOL_NAMES

# 运行时数据统一收在 _app 下，包根只留 exe 和说明
PKG_DIR = app_data_dir() / "relay_server"
DATA_DIR = PKG_DIR / "data"
BACKUP_DIR = DATA_DIR / "backup"
LOG_DIR = PKG_DIR / "logs"

DEFAULT_ADMIN_SHA256 = "cece6ab64755539292bf7999fc0f4c364da9bfd02e98e667999ba6069b3e72c4"

_DEFAULT_RELAY = {
    "host": "0.0.0.0",
    "port": 10100,
    "publicUrl": "",
    "globalEnabled": True,
    "adminUser": "admin",
    "adminPasswordSha256": DEFAULT_ADMIN_SHA256,
    "enrollEnabled": True,
    "enrollSecret": "enroll-2026",
    "ipAllow": [],
    "syncWaitSeconds": 20,
    "limits": {"perClientQps": 5, "perServerConcurrency": 2, "queueSize": 20},
    "pathAllow": [],
}
_DEFAULT_SERVERS = {"servers": {}}
_DEFAULT_CLIENTS = {"clients": {}}


_DEFAULT_BLACKLIST = {
    "patterns": [r"(?<!-)\bformat\s+[a-z]:", r"\brd\s+/s", r"\brmdir\s+/s", r"\bdel\s+/s", r"remove-item\s+-recurse", r"\bnet\s+user\s+", r"\breg\s+add\b"],
    "dbTools": ["sqlcmd", "osql", "bcp"],
}


def _write_default(path: Path, data: dict) -> None:
    if not path.exists():
        path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def ensure_dirs() -> None:
    for p in (DATA_DIR, BACKUP_DIR, LOG_DIR, LOG_DIR / "audit" / "archive", LOG_DIR / "security", LOG_DIR / "relay"):
        p.mkdir(parents=True, exist_ok=True)
    _write_default(DATA_DIR / "relay.yaml", _DEFAULT_RELAY)
    _write_default(DATA_DIR / "servers.yaml", _DEFAULT_SERVERS)
    _write_default(DATA_DIR / "clients.yaml", _DEFAULT_CLIENTS)
    _write_default(DATA_DIR / "security_blacklist.yaml", _DEFAULT_BLACKLIST)


def _read(path: Path, fallback: dict) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
        if not isinstance(data, dict):
            raise TypeError("root is not mapping")
        return data
    except (yaml.YAMLError, OSError, TypeError, ValueError):
        backups = sorted(BACKUP_DIR.glob(f"{path.stem}.*"), reverse=True)
        if backups:
            shutil.copy(backups[0], path)
            return yaml.safe_load(path.read_text(encoding="utf-8-sig")) or fallback
        path.write_text(yaml.safe_dump(fallback, allow_unicode=True), encoding="utf-8")
        return fallback


def atomic_write(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    os.replace(tmp, path)


class Settings:
    def __init__(self) -> None:
        ensure_dirs()
        self.config = RelayConfig()
        self.servers: dict[str, ServerEntry] = {}
        self.clients: dict[str, ClientEntry] = {}
        self.blacklist: dict = {}
        self.reload()

    def reload(self) -> None:
        raw = _read(DATA_DIR / "relay.yaml", _DEFAULT_RELAY)
        merged = {**_DEFAULT_RELAY, **raw}
        if not merged.get("adminPasswordSha256"):
            merged["adminPasswordSha256"] = _DEFAULT_RELAY["adminPasswordSha256"]
        self.config = RelayConfig(**merged)
        srv = _read(DATA_DIR / "servers.yaml", {"servers": {}}).get("servers") or {}
        self.servers = {k: ServerEntry(**v) for k, v in srv.items()}
        cli = _read(DATA_DIR / "clients.yaml", {"clients": {}}).get("clients") or {}
        self.clients = {k: ClientEntry(**v) for k, v in cli.items()}
        self.blacklist = _read(DATA_DIR / "security_blacklist.yaml", _DEFAULT_BLACKLIST)


def _backup(name: str) -> None:
    src = DATA_DIR / name
    if not src.exists():
        return
    dst = BACKUP_DIR / f"{src.stem}.{time.strftime('%Y%m%d%H%M%S')}{src.suffix}"
    shutil.copy2(src, dst)
    old = sorted(BACKUP_DIR.glob(f"{src.stem}.*{src.suffix}"))
    for item in old[:-20]:
        item.unlink()


def save_servers(servers: dict) -> None:
    _backup("servers.yaml")
    atomic_write(DATA_DIR / "servers.yaml", {"servers": servers})


def save_clients(clients: dict) -> None:
    _backup("clients.yaml")
    atomic_write(DATA_DIR / "clients.yaml", {"clients": clients})


def update_relay(fields: dict) -> None:
    raw = _read(DATA_DIR / "relay.yaml", _DEFAULT_RELAY)
    raw.update(fields)
    _backup("relay.yaml")
    atomic_write(DATA_DIR / "relay.yaml", raw)


def list_backups() -> list[str]:
    return sorted((p.name for p in BACKUP_DIR.glob("*.*")), reverse=True)


def backup_now() -> list[str]:
    """手动触发一次配置备份。"""
    made: list[str] = []
    for name in ("relay.yaml", "servers.yaml", "clients.yaml"):
        _backup(name)
        made.append(name)
    return made


def clear_backups() -> int:
    """清空备份目录，返回删除的文件数。"""
    count = 0
    for item in BACKUP_DIR.glob("*.*"):
        try:
            item.unlink()
            count += 1
        except OSError:
            pass
    return count


def restore_backup(name: str) -> None:
    src = BACKUP_DIR / name
    if not src.exists():
        raise FileNotFoundError(name)
    for target in ("servers.yaml", "clients.yaml", "relay.yaml"):
        if name.startswith(target.split(".")[0] + "."):
            shutil.copy2(src, DATA_DIR / target)
            return
    raise ValueError(f"unknown backup: {name}")
