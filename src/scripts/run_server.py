import os
import sys
from pathlib import Path

# 源码模式：把 src 和 .deps 放进 sys.path；exe 模式由 PyInstaller 处理
if not getattr(sys, "frozen", False):
    _src = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(_src), str(_src / ".deps")]

from shared.paths import app_root  # noqa: E402

import uvicorn  # noqa: E402
import yaml  # noqa: E402

ROOT = app_root()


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


def main() -> None:
    # 直接导入 app 对象（而不是字符串），便于 PyInstaller 静态分析依赖
    from relay_server.app.main import app

    uvicorn.run(
        app,
        host=HOST,
        port=PORT,
        log_level="info",
        ssl_certfile=CERT or None,
        ssl_keyfile=KEY or None,
    )


if __name__ == "__main__":
    main()
