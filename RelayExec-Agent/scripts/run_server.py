import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / ".deps")]

import uvicorn
import yaml


def _relay_config() -> dict:
    path = ROOT / "relay_server" / "data" / "relay.yaml"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
        return data if isinstance(data, dict) else {}
    except (OSError, yaml.YAMLError):
        return {}


cfg = _relay_config()
# 优先级：环境变量 > relay.yaml > 默认值
HOST = os.environ.get("RELAY_HOST") or str(cfg.get("host") or "127.0.0.1")
PORT = int(os.environ.get("RELAY_PORT") or cfg.get("port") or 10100)
CERT = os.environ.get("RELAY_TLS_CERT", "")
KEY = os.environ.get("RELAY_TLS_KEY", "")

if __name__ == "__main__":
    uvicorn.run(
        "relay_server.app.main:app",
        host=HOST,
        port=PORT,
        log_level="info",
        ssl_certfile=CERT or None,
        ssl_keyfile=KEY or None,
    )
