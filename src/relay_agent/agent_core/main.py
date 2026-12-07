import asyncio
import logging
import threading
from logging.handlers import RotatingFileHandler

import uvicorn

from relay_agent.agent_core.browser import ensure_chrome
from relay_agent.agent_core.localapi import create_app
from relay_agent.agent_core.ws_client import AgentClient
from relay_agent.config.loader import LOG_DIR, Runtime

logger = logging.getLogger("agent")


def setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(LOG_DIR / "agent.log", maxBytes=50 * 1024 * 1024, backupCount=5, encoding="utf-8")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[handler, logging.StreamHandler()],
    )


def _serve_local(rt: Runtime) -> None:
    uvicorn.run(
        create_app(rt),
        host=rt.config.localApiHost,
        port=rt.config.localApiPort,
        log_level="warning",
    )


def _start_chrome() -> None:
    try:
        ok = ensure_chrome()
        logger.info("chrome debug %s", "ready on 9222" if ok else "not available")
    except Exception:  # noqa: BLE001
        logger.exception("chrome debug start failed")


async def _run() -> None:
    rt = Runtime()
    threading.Thread(target=_serve_local, args=(rt,), daemon=True).start()
    threading.Thread(target=_start_chrome, daemon=True).start()
    logger.info("local api on %s:%s", rt.config.localApiHost, rt.config.localApiPort)
    await AgentClient(rt).run_forever()


def main() -> None:
    setup_logging()
    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        logger.info("agent stopped")


if __name__ == "__main__":
    main()
