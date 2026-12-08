import asyncio
import logging
import os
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


def _start_chrome() -> None:
    try:
        ok = ensure_chrome()
        logger.info("chrome debug %s", "ready on 9222" if ok else "not available")
    except Exception:  # noqa: BLE001
        logger.exception("chrome debug start failed")


async def _run() -> None:
    rt = Runtime()
    threading.Thread(target=_start_chrome, daemon=True).start()

    # local api 和 WebSocket 客户端跑在同一个事件循环里：
    # 避免 uvicorn 在子线程 + PyInstaller 组合下静默启动失败（exe 模式曾出现 10101 不监听）
    config = uvicorn.Config(
        create_app(rt),
        host=rt.config.localApiHost,
        port=rt.config.localApiPort,
        log_level="warning",
    )
    server = uvicorn.Server(config)
    # 信号由外层 asyncio.run 处理，避免和 WebSocket 客户端抢 SIGINT
    server.install_signal_handlers = lambda: None
    server_task = asyncio.create_task(server.serve())
    server_task.add_done_callback(
        lambda t: logger.warning("local api stopped: %s", t.exception() if not t.cancelled() else "cancelled")
    )
    logger.info("local api on %s:%s", rt.config.localApiHost, rt.config.localApiPort)

    try:
        await AgentClient(rt).run_forever()
    finally:
        server.should_exit = True
        try:
            await asyncio.wait_for(server_task, timeout=5)
        except Exception:  # noqa: BLE001
            pass


def main() -> None:
    setup_logging()
    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        logger.info("agent stopped")
    finally:
        # WinSW 停止服务时会等进程退出；这里强制结束，避免留下孤儿进程占用 _internal
        logging.shutdown()
        os._exit(0)


if __name__ == "__main__":
    main()
