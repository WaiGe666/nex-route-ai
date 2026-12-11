"""Windows 服务安装/卸载/提权（基于 WinSW）。

exe 双击时的默认行为：
- 没有服务 -> 安装为服务并启动
- 已有服务 -> 启动（如已停止）并打开面板
"""
import ctypes
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from shared.paths import app_data_dir, app_root

SERVICE_NAME = "RelayExecServer"
AGENT_SERVICE_NAME = "RelayExecAgent"


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def elevate(args: list[str]) -> bool:
    """以管理员权限重新启动当前 exe。返回 False 表示无法提权。"""
    if is_admin():
        return False
    exe = sys.executable
    params = " ".join(f'"{a}"' if " " in a else a for a in args)
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, str(app_root()), 1)
        return rc > 32
    except Exception:  # noqa: BLE001
        return False


def winsw_path() -> Path:
    return app_data_dir() / "WinSW.exe"


def has_winsw() -> bool:
    return winsw_path().exists()


def _run_winsw(*args: str, timeout: int = 45) -> int:
    exe = winsw_path()
    if not exe.exists():
        raise RuntimeError("WinSW.exe not found next to the exe")
    try:
        proc = subprocess.run(
            [str(exe), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        _log(
            f"WinSW {' '.join(args)} -> rc={proc.returncode}"
            f" | stdout={proc.stdout.strip()[:500]!r}"
            f" | stderr={proc.stderr.strip()[:500]!r}"
        )
        return proc.returncode
    except subprocess.TimeoutExpired as exc:
        _log(f"WinSW {' '.join(args)} timed out after {timeout}s")
        raise RuntimeError(f"WinSW {' '.join(args)} timed out") from exc


def _log(text: str) -> None:
    try:
        log_dir = app_data_dir() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / "install.log").open("a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except Exception:  # noqa: BLE001
        pass


def _delete_service_sc(name: str) -> None:
    """用 sc 直接删服务，避免 WinSW 在服务已存在时弹交互窗口。"""
    subprocess.run(["sc", "stop", name], capture_output=True, timeout=30)
    time.sleep(1)
    subprocess.run(["sc", "delete", name], capture_output=True, timeout=30)
    time.sleep(2)


def _write_service_xml(name: str, exe_name: str, startmode: str = "Automatic") -> Path:
    """WinSW 只认 exe 同名的配置（WinSW.exe -> WinSW.xml），所以固定写 WinSW.xml。"""
    # WinSW.xml 在 _app 下，%BASE% 就是 _app，exe 在上一级
    xml = f"""<service>
  <id>{name}</id>
  <name>{name}</name>
  <description>RelayExec {name}</description>
  <executable>%BASE%\\..\\{exe_name}</executable>
  <arguments>--service</arguments>
  <workingdirectory>%BASE%\\..</workingdirectory>
  <logpath>%BASE%\\logs</logpath>
  <logmode>rotate</logmode>
  <startmode>{startmode}</startmode>
  <onfailure action="restart" delay="10 sec"/>
</service>
"""
    path = app_data_dir() / "WinSW.xml"
    path.write_text(xml, encoding="utf-8")
    return path


def install_service(name: str, exe_name: str, startmode: str = "Automatic") -> None:
    log = _log
    xml = _write_service_xml(name, exe_name, startmode)
    log(f"service xml: {xml}")
    _delete_service_sc(name)
    log("old service removed (if any), installing")
    rc = _run_winsw("install")
    log(f"install rc={rc}")
    if rc != 0:
        raise RuntimeError(f"WinSW install failed (rc={rc})")
    time.sleep(1)
    rc = _run_winsw("start")
    log(f"start rc={rc}")
    if rc != 0:
        raise RuntimeError(f"WinSW start failed (rc={rc})")


def uninstall_service(name: str) -> None:
    _delete_service_sc(name)
    log = _log
    log(f"service {name} removed via sc")


def start_service(name: str) -> None:
    _run_winsw("start")


def restart_service(name: str) -> None:
    subprocess.run(["sc", "stop", name], capture_output=True, timeout=30)
    time.sleep(2)
    subprocess.run(["sc", "start", name], capture_output=True, timeout=30)


def service_exists(name: str) -> bool:
    try:
        proc = subprocess.run(["sc", "query", name], capture_output=True, text=True, timeout=10)
        return proc.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def service_running(name: str) -> bool:
    try:
        out = subprocess.run(["sc", "query", name], capture_output=True, text=True, timeout=10).stdout
        return "RUNNING" in out.upper()
    except Exception:  # noqa: BLE001
        return False


def open_panel(port: int, host: str = "127.0.0.1") -> None:
    url = f"http://{host}:{port}/admin/"
    try:
        os.startfile(url)  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        webbrowser.open(url)
