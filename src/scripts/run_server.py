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
from shared.paths import app_data_dir, app_root  # noqa: E402

import uvicorn  # noqa: E402
import yaml  # noqa: E402

ROOT = app_root()
SERVICE_NAME = service.SERVICE_NAME
EXE_NAME = "RelayServer.exe"
DATA_DIR = app_data_dir() / "relay_server" / "data"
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


def _write_config(port: int, user: str, password: str, enroll: str, paths: list[str]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cfg = {
        "host": "0.0.0.0",
        "port": port,
        "publicUrl": "",
        "syncWaitSeconds": 20,
        "enrollEnabled": True,
        "enrollSecret": enroll,
        "adminUser": user,
        "adminPasswordSha256": hashlib.sha256(password.encode()).hexdigest(),
        "ipAllow": [],
        "pathAllow": paths,
        "limits": {"perClientQps": 5, "perServerConcurrency": 2, "queueSize": 20},
    }
    RELAY_YAML.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (DATA_DIR / "servers.yaml").write_text("servers: {}\n", encoding="utf-8")
    (DATA_DIR / "clients.yaml").write_text("clients: {}\n", encoding="utf-8")


def _write_first_install(password: str, enroll: str, port: int, user: str = "admin") -> None:
    try:
        text = (
            "RelayExec 首次安装信息\n"
            "======================\n"
            f"面板地址：http://127.0.0.1:{port}/admin/\n"
            f"账号：{user}\n"
            f"密码：{password}\n"
            f"注册密钥：{enroll}\n\n"
            "本文件含明文密码，仅限本机保管。\n"
            "忘记密码：管理员命令行运行 RelayServer.exe --reset-password\n"
        )
        (app_data_dir() / "首次安装.txt").write_text(text, encoding="utf-8")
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


def _do_install(values: dict, log) -> dict:
    """在窗口的后台线程里执行安装；失败回滚后抛出。"""
    port = int(values["port"])
    user = values.get("user") or "admin"
    password = values["password"]
    enroll = (values.get("enroll") or "").strip() or secrets.token_hex(12)
    paths = values.get("pathAllow") or []

    if not service.has_winsw():
        raise RuntimeError("缺少 WinSW.exe，无法注册为 Windows 服务")

    try:
        log("[1/5] 写入配置 relay.yaml ...")
        _write_config(port, user, password, enroll, paths)

        log("[2/5] 注册 Windows 服务 RelayExecServer ...")
        service.install_service(SERVICE_NAME, EXE_NAME)

        log("[3/5] 等待面板响应 ...")
        if not _wait_healthz(port, 30):
            raise RuntimeError("服务已注册，但 30 秒内 healthz 无响应")

        log("[4/5] 写入首次安装信息 ...")
        _write_first_install(password, enroll, port, user)
        log("[5/5] 完成")
        return {"port": port, "password": password, "user": user}
    except Exception:
        # 一体化回滚：删服务 + 删刚生成的配置，恢复到安装前
        try:
            service.uninstall_service(SERVICE_NAME)
        except Exception:  # noqa: BLE001
            pass
        for name in ("relay.yaml", "servers.yaml", "clients.yaml"):
            try:
                (DATA_DIR / name).unlink(missing_ok=True)
            except OSError:
                pass
        raise


def _install() -> None:
    if not service.is_admin():
        if service.elevate(["--install"]):
            return
        print("需要管理员权限才能注册服务。请右键“以管理员身份运行”。")
        return

    # 已安装：直接启动服务并打开面板
    if RELAY_YAML.exists():
        if not service.service_exists(SERVICE_NAME):
            service.install_service(SERVICE_NAME, EXE_NAME)
        else:
            service.start_service(SERVICE_NAME)
        cfg = _relay_config()
        service.open_panel(int(cfg.get("port") or 10100))
        return

    # 首次安装：窗口里填参数、看进度
    config_dialog.run_install_window(_do_install)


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
    user = cfg.get("adminUser") or "admin"
    _write_first_install(password, enroll, port, user)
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

        config_dialog.selftest()
        print("tk ok")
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


def _install_excepthook() -> None:
    """把未捕获异常写到 logs/crash.log 并弹窗，避免双击闪退看不到原因。"""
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
                0, text[-1500:], "RelayExec 启动失败（详见 logs\\crash.log）", 0x10
            )
        except Exception:  # noqa: BLE001
            pass

    sys.excepthook = hook


if __name__ == "__main__":
    _install_excepthook()
    main()
