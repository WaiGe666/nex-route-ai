"""App 窗口：用系统 Edge 的 --app 模式承载 Agent 面板。

- 使用独立 user-data-dir（_app/window-profile），不影响用户日常浏览器，
  同时保留已登录状态，重开窗口不用再登录
- 关闭窗口 -> Edge 进程退出 -> 断开与中继的连接（pause）
- 找不到 Edge 时降级为默认浏览器打开
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

WINDOW_SIZE = "1280,860"


def find_edge() -> str | None:
    """定位 msedge.exe（注册表 App Paths 优先，其次标准安装目录）。"""
    candidates: list[str] = []
    try:
        import winreg

        key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(root, key) as k:
                    candidates.append(str(winreg.QueryValue(k, None)))
            except OSError:
                pass
    except Exception:  # noqa: BLE001
        pass
    for var in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(var)
        if base:
            candidates.append(str(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"))
    for cand in candidates:
        if cand and Path(cand).exists():
            return cand
    return None


def _visible_windows() -> list[tuple[int, int, str]]:
    user32 = ctypes.windll.user32
    out: list[tuple[int, int, str]] = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd, _lparam):  # type: ignore[no-untyped-def]
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if not n:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        out.append((hwnd, int(pid.value), buf.value))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", wt.LONG),
        ("top", wt.LONG),
        ("right", wt.LONG),
        ("bottom", wt.LONG),
    ]


def _resize_to_workarea(hwnd: int, ratio_w: float = 0.86, ratio_h: float = 0.9) -> None:
    """把窗口调整为桌面工作区的 86%x90% 并居中（不受 DPI 缩放影响）。"""
    try:
        user32 = ctypes.windll.user32
        rc = _RECT()
        # SPI_GETWORKAREA = 0x0030（不含任务栏）
        if not user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0):
            return
        ww = rc.right - rc.left
        wh = rc.bottom - rc.top
        if ww <= 0 or wh <= 0:
            return
        w = int(ww * ratio_w)
        h = int(wh * ratio_h)
        x = rc.left + (ww - w) // 2
        y = rc.top + (wh - h) // 2
        user32.MoveWindow(hwnd, x, y, w, h, True)
    except Exception:  # noqa: BLE001
        pass


def _window_rect(hwnd: int) -> tuple[int, int, int, int]:
    rc = _RECT()
    try:
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rc))
        return rc.left, rc.top, rc.right, rc.bottom
    except Exception:  # noqa: BLE001
        return 0, 0, 0, 0


def wait_for_window(proc: subprocess.Popen, timeout: float = 25.0) -> int:
    """等 Edge 把主窗口建出来，返回窗口句柄（0 表示失败）。

    Edge 会先建几个很小的隐藏/辅助窗口，所以按面积挑最大的那个（>400x300）。
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            return 0
        best, best_area = 0, 0
        for hwnd, wpid, _title in _visible_windows():
            if wpid != proc.pid:
                continue
            left, top, right, bottom = _window_rect(hwnd)
            area = max(0, right - left) * max(0, bottom - top)
            if area > best_area:
                best, best_area = hwnd, area
        if best_area >= 400 * 300:
            return best
        time.sleep(0.4)
    return 0


def pause_agent(port: int, token: str) -> bool:
    """通知 Agent 断开与中继的连接（本地 API 仍在运行）。"""
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/agent/pause",
        method="POST",
        headers={"X-Local-Token": token},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return bool(json.loads(resp.read() or b"{}").get("ok"))
    except Exception:  # noqa: BLE001
        return False


def resume_agent(port: int, token: str) -> bool:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/agent/resume",
        method="POST",
        headers={"X-Local-Token": token},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return bool(json.loads(resp.read() or b"{}").get("ok"))
    except Exception:  # noqa: BLE001
        return False


def _kill_profile_processes(profile_dir: Path) -> None:
    """结束还在用这个窗口 profile 的 Edge 进程（不影响用户自己的 Edge）。"""
    name = str(profile_dir).replace("'", "''")
    script = (
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*{name}*' }} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            timeout=25,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:  # noqa: BLE001
        pass


def start_app_window(port: int, profile_dir: Path) -> subprocess.Popen | None:
    """启动 Edge app 窗口，返回进程句柄；找不到 Edge 返回 None。"""
    edge = find_edge()
    if not edge:
        return None
    profile_dir.mkdir(parents=True, exist_ok=True)
    url = f"http://127.0.0.1:{port}/admin/?app=1"
    args = [
        edge,
        f"--app={url}",
        f"--user-data-dir={profile_dir}",
        f"--window-size={WINDOW_SIZE}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-mode",
        "--disable-sync",
        "--disable-features=Translate,msEdgeSidebarV2,msEdgeIdentityFloatingCard",
    ]
    try:
        return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None


def open_window(port: int, token: str, profile_dir: Path, log=None) -> bool:
    """打开 App 窗口并阻塞到窗口关闭，随后暂停与中继的连接。

    返回 True 表示窗口正常打开并被用户关闭（已暂停连接）；
    返回 False 表示降级到默认浏览器（无法检测关闭，调用方不要暂停/退出）。
    """
    proc = None
    hwnd = 0
    for attempt in range(2):
        # 上一次的 Edge 没退干净时会锁住 profile，先清掉再启动
        if attempt:
            _kill_profile_processes(profile_dir)
            time.sleep(1.5)
        proc = start_app_window(port, profile_dir)
        if proc is None:
            break
        hwnd = wait_for_window(proc, timeout=25)
        if hwnd:
            break
        if log:
            log(f"App 窗口第 {attempt + 1} 次启动失败，重试")

    if proc is None:
        if log:
            log("未找到 Edge，改用默认浏览器打开面板")
        os.startfile(f"http://127.0.0.1:{port}/admin/")
        return False

    if not hwnd:
        if log:
            log("App 窗口未能启动，改用默认浏览器")
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass
        os.startfile(f"http://127.0.0.1:{port}/admin/")
        return False

    time.sleep(0.6)
    _resize_to_workarea(hwnd)

    if log:
        log("App 窗口已打开，关闭窗口将断开与中继的连接")
    try:
        proc.wait()
    except KeyboardInterrupt:
        pass
    if log:
        log("窗口已关闭，正在断开与中继的连接")
    pause_agent(port, token)
    time.sleep(1.5)
    _kill_profile_processes(profile_dir)
    return True
