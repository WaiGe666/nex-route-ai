import hashlib
import json
import secrets
import socket
import sys
import time
from pathlib import Path

# 源码模式：把 src 和 .deps 放进 sys.path；exe 模式由 PyInstaller 处理
if not getattr(sys, "frozen", False):
    _src = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(_src), str(_src / ".deps")]

from shared import config_dialog, service  # noqa: E402
from shared.paths import app_data_dir, app_root  # noqa: E402
from shared.protocol.config_models import AgentConfig  # noqa: E402

ROOT = app_root()
SERVICE_NAME = service.AGENT_SERVICE_NAME
EXE_NAME = "RelayAgent.exe"


def _message(title: str, text: str) -> None:
    import ctypes

    try:
        ctypes.windll.user32.MessageBoxW(0, text, title, 0x40)
    except Exception:  # noqa: BLE001
        print(f"{title}: {text}")


def _access_package() -> dict:
    for name in ("relay-access.json", "接入包.json"):
        path = ROOT / name
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8-sig"))
            except Exception:  # noqa: BLE001
                return {}
    return {}


def _config_path() -> Path:
    return app_data_dir() / "relay_agent" / "config" / "agent_config.json"


def _ensure_config() -> bool:
    pkg = _access_package()
    cfg_path = _config_path()
    cfg: AgentConfig | None = None
    if cfg_path.exists():
        try:
            cfg = AgentConfig(**json.loads(cfg_path.read_text(encoding="utf-8-sig")))
        except Exception:  # noqa: BLE001
            cfg = None

    # 有接入包就以它为准（覆盖地址/密钥，并重新注册）
    if pkg.get("relayUrl") and pkg.get("enrollSecret"):
        if cfg is None:
            cfg = AgentConfig(
                localToken=secrets.token_hex(16),
                pythonPath="",
                pathAllow=[],
            )
        cfg.relayUrl = pkg["relayUrl"]
        cfg.agentSecret = pkg["enrollSecret"]
        cfg.serverId = ""
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(
            json.dumps(cfg.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return True

    if cfg is not None:
        return True

    _message(
        "RelayExec Agent",
        "未找到接入包。\n\n"
        "请在中转机面板点「生成接入包」，把内容保存为 relay-access.json，"
        "放到本程序所在目录，然后重新双击 RelayAgent.exe。",
    )
    return False


def _run_foreground() -> None:
    from relay_agent.agent_core.main import main as agent_main

    agent_main()


def _read_cfg() -> AgentConfig:
    return AgentConfig(**json.loads(_config_path().read_text(encoding="utf-8-sig")))


def _wait_port(port: int, seconds: int = 30) -> bool:
    for _ in range(seconds):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return True
        except OSError:
            time.sleep(1)
    return False


def _do_install(values: dict, log) -> dict:
    log("[1/5] 读取接入包 / 现有配置 ...")
    if not _ensure_config():
        raise RuntimeError("没有可用的配置（缺少 relay-access.json）")
    cfg = _read_cfg()
    log(f"     relayUrl : {cfg.relayUrl}")
    log(f"     serverId : {cfg.serverId or '(自动注册)'}")

    user = values.get("user") or "admin"
    password = values.get("password") or ""
    if password:
        from relay_agent.config.loader import save_config

        cfg.adminUser = user
        cfg.adminPasswordSha256 = hashlib.sha256(password.encode()).hexdigest()
        save_config(cfg)
        log(f"     本机管理员账号：{user}（面板 127.0.0.1:10101/admin/）")

    log("[2/5] 注册 Windows 服务 RelayExecAgent ...")
    service.install_service(SERVICE_NAME, EXE_NAME)

    log("[3/5] 启动服务 ...")
    log("[4/5] 等待 Agent 本地接口 10101 就绪 ...")
    if not _wait_port(int(cfg.localApiPort), 30):
        raise RuntimeError(f"30 秒内 127.0.0.1:{cfg.localApiPort} 未监听")

    log("[5/5] Agent 已启动，正在连接中转机 ...")
    time.sleep(2)
    return {"port": int(cfg.localApiPort)}


def _open_panel(port: int) -> None:
    import webbrowser

    try:
        webbrowser.open(f"http://127.0.0.1:{port}/admin/")
    except Exception:  # noqa: BLE001
        pass


def _install() -> None:
    if not service.is_admin():
        if service.elevate(["--install"]):
            return
        _message("RelayExec Agent", "需要管理员权限才能注册服务。请右键“以管理员身份运行”。")
        return
    if not service.has_winsw():
        _message("RelayExec Agent", "缺少 WinSW.exe，无法注册为 Windows 服务。")
        return
    pkg = _access_package()
    has_cfg = _config_path().exists()
    if not pkg.get("relayUrl") and not has_cfg:
        _message(
            "RelayExec Agent",
            "未找到接入包。\n\n"
            "请在中转机面板点「生成接入包」，把内容保存为 relay-access.json，"
            "放到本程序所在目录，然后重新双击 RelayAgent.exe。",
        )
        return

    # 已安装且没有新接入包：直接启动服务 + 打开面板，不再要求填账号密码
    if has_cfg and not pkg.get("relayUrl"):
        try:
            if service.service_exists(SERVICE_NAME):
                if not service.service_running(SERVICE_NAME):
                    service.start_service(SERVICE_NAME)
            else:
                service.install_service(SERVICE_NAME, EXE_NAME)
            _open_panel(int(_read_cfg().localApiPort))
        except Exception as exc:  # noqa: BLE001
            _message("RelayExec Agent", f"启动服务失败：\n{exc}")
        return

    relay_url = pkg.get("relayUrl") or ""
    if not relay_url and has_cfg:
        try:
            relay_url = _read_cfg().relayUrl
        except Exception:  # noqa: BLE001
            relay_url = ""
    config_dialog.run_agent_install_window(_do_install, relay_url)


def main() -> None:
    args = sys.argv[1:]
    if "--service" in args or "--run" in args:
        _run_foreground()
        return
    if "--uninstall" in args:
        service.uninstall_service(SERVICE_NAME)
        print("服务已卸载")
        return
    if "--install" in args or not args:
        _install()
        return
    print("用法: RelayAgent.exe [--install|--uninstall|--run]")


def _install_excepthook() -> None:
    """未捕获异常写到 _app/logs/crash.log 并弹窗，避免双击闪退无提示。"""
    import traceback

    def hook(exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            log_dir = app_data_dir() / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            (log_dir / "crash.log").write_text(text, encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        try:
            print(text)
        except Exception:  # noqa: BLE001
            pass
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                0, text[-1500:], "RelayExec Agent 启动失败（详见 _app\\logs\\crash.log）", 0x10
            )
        except Exception:  # noqa: BLE001
            pass

    sys.excepthook = hook


if __name__ == "__main__":
    _install_excepthook()
    main()
