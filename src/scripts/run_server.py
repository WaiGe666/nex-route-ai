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

from shared import config_dialog, service  # noqa: E402
from shared.paths import app_root  # noqa: E402

import uvicorn  # noqa: E402
import yaml  # noqa: E402

ROOT = app_root()
SERVICE_NAME = service.SERVICE_NAME
EXE_NAME = "RelayServer.exe"
DATA_DIR = ROOT / "relay_server" / "data"
RELAY_YAML = DATA_DIR / "relay.yaml"


def _relay_config() -> dict:
    try:
        data = yaml.safe_load(RELAY_YAML.read_text(encoding="utf-8-sig")) or {}
        return data if isinstance(data, dict) else {}
    except (OSError, yaml.YAMLError):
        return {}


def _msg(text: str, title: str = "RelayExec") -> None:
    import ctypes

    try:
        ctypes.windll.user32.MessageBoxW(0, text, title, 0x40)
    except Exception:  # noqa: BLE001
        print(text)


def _write_config(port: int, password: str, enroll: str, paths: list[str]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cfg = {
        "host": "0.0.0.0",
        "port": port,
        "syncWaitSeconds": 20,
        "enrollEnabled": True,
        "enrollSecret": enroll,
        "adminUser": "admin",
        "adminPasswordSha256": hashlib.sha256(password.encode()).hexdigest(),
        "ipAllow": [],
        "pathAllow": paths,
        "limits": {"perClientQps": 5, "perServerConcurrency": 2, "queueSize": 20},
    }
    RELAY_YAML.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (DATA_DIR / "servers.yaml").write_text("servers: {}\n", encoding="utf-8")
    (DATA_DIR / "clients.yaml").write_text("clients: {}\n", encoding="utf-8")


def _write_first_install(password: str, enroll: str, port: int) -> None:
    try:
        text = (
            "RelayExec 首次安装信息\n"
            "======================\n"
            f"面板地址：http://127.0.0.1:{port}/admin/\n"
            f"账号：admin\n"
            f"密码：{password}\n"
            f"注册密钥：{enroll}\n\n"
            "本文件含明文密码，仅限本机保管。\n"
            "忘记密码：管理员命令行运行 RelayServer.exe --reset-password\n"
        )
        (ROOT / "首次安装.txt").write_text(text, encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _healthz(port: int, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:  # noqa: BLE001
        return False


def _wait_healthz(port: int, seconds: int = 30) -> bool:
    for _ in range(seconds):
        if _healthz(port):
            return True
        time.sleep(1)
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


def _install() -> None:
    if not service.is_admin():
        if service.elevate(["--install"]):
            return
        print("需要管理员权限才能注册服务。请右键“以管理员身份运行”。")
        return

    had_config = RELAY_YAML.exists()
    had_service = service.service_exists(SERVICE_NAME)

    # 已安装：只启动服务并打开面板
    if had_config:
        if not had_service:
            service.install_service(SERVICE_NAME, EXE_NAME)
        else:
            service.start_service(SERVICE_NAME)
        cfg = _relay_config()
        service.open_panel(int(cfg.get("port") or 10100))
        return

    # 首次安装：配置窗口
    values = config_dialog.ask_config()
    if not values:
        return

    port = int(values["port"])
    password = (values.get("password") or "").strip() or secrets.token_urlsafe(9)[:12]
    enroll = (values.get("enroll") or "").strip() or secrets.token_hex(12)
    paths = values.get("pathAllow") or [r"D:\TIS", r"D:\Relay"]

    if not service.has_winsw():
        _msg("缺少 WinSW.exe，无法注册为 Windows 服务。")
        return

    try:
        print(f"正在写入配置（端口 {port}）...")
        _write_config(port, password, enroll, paths)
        print("正在注册服务 RelayExecServer ...")
        service.install_service(SERVICE_NAME, EXE_NAME)
        if not _wait_healthz(port, 30):
            raise RuntimeError("服务已注册但 healthz 无响应")
    except Exception as exc:  # noqa: BLE001
        # 一体化回滚：失败就恢复到安装前，不留半成品
        try:
            service.uninstall_service(SERVICE_NAME)
        except Exception:  # noqa: BLE001
            pass
        if not had_config:
            for name in ("relay.yaml", "servers.yaml", "clients.yaml"):
                try:
                    (DATA_DIR / name).unlink(missing_ok=True)
                except OSError:
                    pass
        _msg(
            f"安装失败，已回滚到安装前状态。\n\n{exc}\n\n"
            "详见 logs\\install.log"
        )
        return

    _write_first_install(password, enroll, port)
    service.open_panel(port)
    _msg(
        f"安装成功！\n\n"
        f"面板：http://127.0.0.1:{port}/admin/\n"
        f"账号：admin\n"
        f"密码：{password}\n\n"
        "以上信息也写入了安装目录的 首次安装.txt"
    )


def _reset_password() -> None:
    if not service.is_admin():
        if service.elevate(["--reset-password"]):
            return
        print("需要管理员权限")
        return
    if not RELAY_YAML.exists():
        print("还没有配置，直接双击 RelayServer.exe 安装")
        return
    cfg = yaml.safe_load(RELAY_YAML.read_text(encoding="utf-8-sig")) or {}
    password = secrets.token_urlsafe(9)[:12]
    cfg["adminPasswordSha256"] = hashlib.sha256(password.encode()).hexdigest()
    RELAY_YAML.write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    enroll = cfg.get("enrollSecret", "")
    port = int(cfg.get("port") or 10100)
    _write_first_install(password, enroll, port)
    try:
        service.restart_service(SERVICE_NAME)
    except Exception as exc:  # noqa: BLE001
        print(f"服务重启失败: {exc}")
    _msg(f"密码已重置：{password}\n\n也写入了 首次安装.txt", "RelayExec")
    service.open_panel(port)


def main() -> None:
    args = sys.argv[1:]
    if "--test-tk" in args:
        from shared import config_dialog

        values = config_dialog.ask_config(auto_close_ms=1500)
        print(f"tk ok, values={values}")
        return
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
