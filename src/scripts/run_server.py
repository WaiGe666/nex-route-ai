import hashlib
import os
import secrets
import sys
import time
import urllib.request
from pathlib import Path

# 源码模式：把 src 和 .deps 放进 sys.path；exe 模式由 PyInstaller 处理
if not getattr(sys, "frozen", False):
    _src = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(_src), str(_src / ".deps")]

from shared import service  # noqa: E402
from shared.paths import app_root  # noqa: E402

import uvicorn  # noqa: E402
import yaml  # noqa: E402

ROOT = app_root()
SERVICE_NAME = service.SERVICE_NAME
EXE_NAME = "RelayServer.exe"


def _relay_config() -> dict:
    path = ROOT / "relay_server" / "data" / "relay.yaml"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
        return data if isinstance(data, dict) else {}
    except (OSError, yaml.YAMLError):
        return {}


def _write_first_install(password: str, enroll: str) -> None:
    """把首次安装信息落盘，避免弹窗没看到就再也找不到密码。"""
    try:
        text = (
            "RelayExec 首次安装信息\n"
            "======================\n"
            f"面板地址：http://127.0.0.1:10100/admin/\n"
            f"账号：admin\n"
            f"密码：{password}\n"
            f"注册密钥：{enroll}\n\n"
            "本文件含明文密码，仅限本机保管。\n"
            "忘记密码：管理员命令行运行 RelayServer.exe --reset-password\n"
        )
        (ROOT / "首次安装.txt").write_text(text, encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _ensure_config() -> tuple[str, str]:
    """首次运行时生成配置，返回 (密码, 注册密钥)。"""
    data = ROOT / "relay_server" / "data"
    data.mkdir(parents=True, exist_ok=True)
    relay = data / "relay.yaml"
    if relay.exists():
        return "", ""

    password = secrets.token_urlsafe(9)[:12]
    enroll = secrets.token_hex(12)
    cfg = {
        "host": "0.0.0.0",
        "port": 10100,
        "syncWaitSeconds": 20,
        "enrollEnabled": True,
        "enrollSecret": enroll,
        "adminUser": "admin",
        "adminPasswordSha256": hashlib.sha256(password.encode()).hexdigest(),
        "ipAllow": [],
        "pathAllow": [r"D:\TIS", r"D:\Relay"],
        "limits": {"perClientQps": 5, "perServerConcurrency": 2, "queueSize": 20},
    }
    relay.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (data / "servers.yaml").write_text("servers: {}\n", encoding="utf-8")
    (data / "clients.yaml").write_text("clients: {}\n", encoding="utf-8")
    _write_first_install(password, enroll)
    return password, enroll


def _healthz(port: int, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:  # noqa: BLE001
        return False


def _run_foreground() -> None:
    from relay_server.app.main import app

    cfg = _relay_config()
    host = os.environ.get("RELAY_HOST") or str(cfg.get("host") or "127.0.0.1")
    port = int(os.environ.get("RELAY_PORT") or cfg.get("port") or 10100)
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
        ssl_certfile=os.environ.get("RELAY_TLS_CERT") or None,
        ssl_keyfile=os.environ.get("RELAY_TLS_KEY") or None,
    )


def _show_first_install(password: str, enroll: str) -> None:
    import ctypes

    text = (
        "RelayExec 首次安装完成\n\n"
        f"面板地址：http://127.0.0.1:10100/admin/\n"
        f"账号：admin\n"
        f"密码：{password}\n"
        f"注册密钥：{enroll}\n\n"
        "请记录以上信息（只显示这一次）。\n"
        "配置位置：relay_server\\data\\relay.yaml"
    )
    try:
        ctypes.windll.user32.MessageBoxW(0, text, "RelayExec", 0x40)
    except Exception:  # noqa: BLE001
        print(text)


def _install() -> None:
    if not service.is_admin():
        if service.elevate(["--install"]):
            return
        print("需要管理员权限才能注册服务。请右键“以管理员身份运行”。")
        return

    password, enroll = _ensure_config()
    cfg = _relay_config()
    port = int(cfg.get("port") or 10100)

    if not service.has_winsw():
        print("缺少 WinSW.exe，无法注册为 Windows 服务。")
        return

    print("正在注册服务 RelayExecServer ...")
    try:
        service.install_service(SERVICE_NAME, EXE_NAME)
    except Exception as exc:  # noqa: BLE001
        import ctypes

        try:
            ctypes.windll.user32.MessageBoxW(
                0, f"注册服务失败：\n{exc}\n\n详见 logs\\install.log", "RelayExec", 0x10
            )
        except Exception:  # noqa: BLE001
            print(f"注册服务失败: {exc}")
        return
    for _ in range(30):
        if _healthz(port):
            break
        time.sleep(1)

    if password:
        _show_first_install(password, enroll)

    if _healthz(port):
        service.open_panel(port)
    else:
        print("服务已注册，但面板暂未响应，请查看 relay_server\\logs\\relay\\relay.log")


def _reset_password() -> None:
    if not service.is_admin():
        if service.elevate(["--reset-password"]):
            return
        print("需要管理员权限")
        return
    relay = ROOT / "relay_server" / "data" / "relay.yaml"
    if not relay.exists():
        print("还没有配置，直接双击 RelayServer.exe 安装")
        return
    cfg = yaml.safe_load(relay.read_text(encoding="utf-8-sig")) or {}
    password = secrets.token_urlsafe(9)[:12]
    cfg["adminPasswordSha256"] = hashlib.sha256(password.encode()).hexdigest()
    relay.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    enroll = cfg.get("enrollSecret", "")
    _write_first_install(password, enroll)
    _show_first_install(password, enroll)
    try:
        service.restart_service(SERVICE_NAME)
    except Exception as exc:  # noqa: BLE001
        print(f"服务重启失败: {exc}")
    service.open_panel(int(cfg.get("port") or 10100))


def main() -> None:
    args = sys.argv[1:]
    if "--service" in args or "--run" in args:
        _run_foreground()
        return
    if "--reset-password" in args:
        _reset_password()
        return
    if "--uninstall" in args:
        service.uninstall_service(SERVICE_NAME)
        print("服务已卸载")
        return
    if "--panel" in args:
        cfg = _relay_config()
        service.open_panel(int(cfg.get("port") or 10100))
        return
    if "--install" in args or not args:
        _install()
        return
    print("用法: RelayServer.exe [--install|--uninstall|--reset-password|--panel|--run]")


if __name__ == "__main__":
    main()
