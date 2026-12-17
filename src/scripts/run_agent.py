import ctypes
import hashlib
import json
import os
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
DEFAULT_PORT = 10101


def _message(title: str, text: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(0, text, title, 0x40)
    except Exception:  # noqa: BLE001
        _log(f"{title}: {text}")


def _log(text: str) -> None:
    try:
        p = app_data_dir() / "logs" / "install.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except Exception:  # noqa: BLE001
        pass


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


def _read_cfg() -> AgentConfig:
    return AgentConfig(**json.loads(_config_path().read_text(encoding="utf-8-sig")))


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


def _is_agent(port: int) -> bool:
    """确认端口上跑的是本 Agent（而不是别的程序）。"""
    try:
        import urllib.request

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/admin/", timeout=1.5) as resp:
            body = resp.read(4096)
            return resp.status == 200 and b"RelayExec Agent" in body
    except Exception:  # noqa: BLE001
        return False


def _port_in_use(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def _wait_agent(port: int, seconds: int = 30) -> bool:
    """等到端口上真正是本 Agent 的本地面板为止（仅 TCP 通不算）。"""
    for _ in range(max(1, seconds)):
        if _is_agent(port):
            return True
        time.sleep(1)
    return False


def _ensure_manual_start() -> None:
    """把已存在的服务改成手动启动（开机不自启），需要管理员。"""
    if not service.is_admin():
        return
    try:
        import subprocess

        subprocess.run(
            ["sc", "config", SERVICE_NAME, "start=", "demand"],
            capture_output=True,
            timeout=10,
        )
    except Exception:  # noqa: BLE001
        pass


def _ensure_service_running() -> None:
    if service.service_exists(SERVICE_NAME):
        _ensure_manual_start()
        if not service.service_running(SERVICE_NAME):
            service.start_service(SERVICE_NAME)
    else:
        service.install_service(SERVICE_NAME, EXE_NAME, startmode="Manual")


def _do_install(values: dict, log) -> dict:
    log("[1/5] 读取接入包 / 现有配置 ...")
    if not _ensure_config():
        raise RuntimeError("没有可用的配置（缺少 relay-access.json）")
    cfg = _read_cfg()
    log(f"     relayUrl : {cfg.relayUrl}")
    log(f"     serverId : {cfg.serverId or '(自动注册)'}")

    from relay_agent.config.loader import save_config

    changed = False
    port = values.get("port")
    if port and int(port) != cfg.localApiPort:
        cfg.localApiPort = int(port)
        changed = True
    user = values.get("user") or "admin"
    password = values.get("password") or ""
    if password:
        cfg.adminUser = user
        cfg.adminPasswordSha256 = hashlib.sha256(password.encode()).hexdigest()
        changed = True
    if changed:
        save_config(cfg)
    log(f"     本机管理员账号：{cfg.adminUser}（面板 127.0.0.1:{cfg.localApiPort}/admin/）")

    log("[2/5] 注册 Windows 服务 RelayExecAgent ...")
    service.install_service(SERVICE_NAME, EXE_NAME, startmode="Manual")

    log("[3/5] 启动服务 ...")
    log("[4/5] 等待 Agent 本地接口 %s 就绪 ..." % cfg.localApiPort)
    if not _wait_agent(int(cfg.localApiPort), 30):
        raise RuntimeError(f"30 秒内 127.0.0.1:{cfg.localApiPort} 未就绪（可能端口被其他程序占用）")

    log("[5/5] Agent 已启动，正在连接中转机 ...")
    time.sleep(2)
    return {"port": int(cfg.localApiPort)}


def _install_interactive() -> None:
    """安装向导：填本机管理员账号 -> 注册并启动服务。返回时服务已就绪。"""
    if not service.is_admin():
        if service.elevate(["--install-only"]):
            return
        _message("RelayExec Agent", "需要管理员权限才能注册服务。请右键“以管理员身份运行”。")
        return
    if not service.has_winsw():
        _message("RelayExec Agent", "缺少 WinSW.exe，无法注册为 Windows 服务。")
        return

    pkg = _access_package()
    has_cfg = _config_path().exists()

    # 已安装：只确保服务在运行，不再弹窗
    if has_cfg:
        try:
            _ensure_service_running()
        except Exception as exc:  # noqa: BLE001
            _message("RelayExec Agent", f"启动服务失败：\n{exc}")
        return

    relay_url = pkg.get("relayUrl") or ""
    if not relay_url:
        _message(
            "RelayExec Agent",
            "未找到接入包。\n\n"
            "请在中转机面板点「生成接入包」，把内容保存为 relay-access.json，"
            "放到本程序所在目录，然后重新双击 RelayAgent.exe。",
        )
        return

    # 安装完成后由 _app_mode 打开 App 窗口
    config_dialog.run_agent_install_window(_do_install, relay_url, default_port=DEFAULT_PORT)


def _single_instance() -> bool:
    """命名互斥量：已有窗口进程时返回 False。"""
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, "Local\\RelayExecAgentAppWindow")
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return False
        globals()["_WINDOW_MUTEX"] = handle  # 保持句柄，进程退出时释放
        return True
    except Exception:  # noqa: BLE001
        return True


def _focus_existing_window() -> None:
    """双击已打开的实例时，把已有窗口切到前台。"""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, "RelayExec Agent")
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
    except Exception:  # noqa: BLE001
        pass


def _app_mode() -> None:
    """双击默认行为：确保服务运行 -> 打开 App 窗口 -> 关闭窗口后断开连接。"""
    if not _single_instance():
        _focus_existing_window()
        return

    if not _config_path().exists():
        # 首次安装：安装向导需要管理员权限（非管理员时弹 UAC，由提权进程完成）
        if service.is_admin():
            _install_interactive()
        else:
            if not service.elevate(["--install-only"]):
                _message("RelayExec Agent", "安装需要管理员权限，请在弹窗中允许。")
                return
        _log("首次安装流程结束，等待服务就绪")
        try:
            _port = int(_read_cfg().localApiPort)
        except Exception:  # noqa: BLE001
            _port = DEFAULT_PORT
        if not _wait_agent(_port, 300):
            extra = "（端口被其他程序占用）" if _port_in_use(_port) else ""
            _message(
                "RelayExec Agent",
                "安装未完成或服务未启动（127.0.0.1:%s 无响应）%s。\n\n"
                "请重新双击运行；详细日志见 _app\\logs\\install.log" % (_port, extra),
            )
            return

    try:
        cfg = _read_cfg()
    except Exception as exc:  # noqa: BLE001
        _message("RelayExec Agent", f"配置文件读取失败：\n{exc}")
        return
    port = int(cfg.localApiPort)

    if not _is_agent(port):
        if service.is_admin():
            try:
                _ensure_service_running()
            except Exception as exc:  # noqa: BLE001
                _message("RelayExec Agent", f"启动后台服务失败：\n{exc}")
                return
        else:
            if not service.elevate(["--start-service"]):
                _message("RelayExec Agent", "启动后台服务需要管理员权限，请在弹窗中允许。")
                return
        if not _wait_agent(port, 90):
            extra = f"\n\n端口 {port} 现在被其他程序占用，请关闭该程序或换端口。" if _port_in_use(port) else ""
            _message("RelayExec Agent", f"后台服务未在 90 秒内启动（127.0.0.1:{port}）。{extra}")
            return
        try:
            cfg = _read_cfg()
        except Exception:  # noqa: BLE001
            pass

    from relay_agent.gui import app_window

    # 不在开窗口时自动连中继：由用户在窗口里登录后才会 resume（见 localapi 登录逻辑）
    ok = app_window.open_window(
        port,
        cfg.localToken,
        app_data_dir() / "window-profile",
        log=_log,
    )
    if ok:
        _log("App 窗口已关闭，连接已暂停，退出窗口进程")


def main() -> None:
    args = sys.argv[1:]
    if "--service" in args or "--run" in args:
        _run_foreground()
        return
    if "--uninstall" in args:
        service.uninstall_service(SERVICE_NAME)
        print("服务已卸载")
        return
    if "--start-service" in args:
        if not service.is_admin():
            service.elevate(["--start-service"])
            return
        _ensure_service_running()
        return
    if "--install-only" in args:
        _install_interactive()
        return
    if "--install" in args or not args:
        _app_mode()
        return
    print("用法: RelayAgent.exe [--install|--install-only|--start-service|--uninstall|--run]")


def _ensure_std_streams() -> None:
    """windowed 打包时 sys.stdout/stderr 为 None，避免 print/logging 报错。"""
    for name in ("stdout", "stderr"):
        if getattr(sys, name, None) is None:
            try:
                setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass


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
            ctypes.windll.user32.MessageBoxW(
                0, text[-1500:], "RelayExec Agent 启动失败（详见 _app\\logs\\crash.log）", 0x10
            )
        except Exception:  # noqa: BLE001
            pass

    sys.excepthook = hook


if __name__ == "__main__":
    _ensure_std_streams()
    _install_excepthook()
    main()
