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

from shared.paths import app_root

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
    return app_root() / "WinSW.exe"


def has_winsw() -> bool:
    return winsw_path().exists()


def _run_winsw(*args: str) -> int:
    exe = winsw_path()
    if not exe.exists():
        raise RuntimeError("WinSW.exe not found next to the exe")
    proc = subprocess.run([str(exe), *args], capture_output=True, text=True, timeout=120)
    return proc.returncode


def _write_service_xml(name: str, exe_name: str) -> Path:
    xml = f"""<service>
  <id>{name}</id>
  <name>{name}</name>
  <description>RelayExec {name}</description>
  <executable>%BASE%\\{exe_name}</executable>
  <arguments>--service</arguments>
  <workingdirectory>%BASE%</workingdirectory>
  <logpath>%BASE%\\logs</logpath>
  <logmode>rotate</logmode>
  <startmode>Automatic</startmode>
  <onfailure action="restart" delay="10 sec"/>
</service>
"""
    path = app_root() / f"{name}.xml"
    path.write_text(xml, encoding="utf-8")
    return path


def install_service(name: str, exe_name: str) -> None:
    _run_winsw("stop")
    _run_winsw("uninstall")
    time.sleep(1)
    xml = _write_service_xml(name, exe_name)
    _run_winsw("install", str(xml))
    _run_winsw("start")


def uninstall_service(name: str) -> None:
    _run_winsw("stop")
    _run_winsw("uninstall")


def start_service(name: str) -> None:
    _run_winsw("start")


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
