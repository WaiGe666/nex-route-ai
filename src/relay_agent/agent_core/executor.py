import asyncio
import base64
import os
import shutil
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from relay_agent.config.loader import TMP_DIR
from shared.protocol.errors import ErrorCode, RelayError


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _clean_stderr(raw: bytes) -> str:
    """去掉 PowerShell 通过 stderr 回传的 CLIXML 进度序列化噪音。"""
    text = _decode(raw or b"")
    marker = text.find("#< CLIXML")
    if marker >= 0:
        text = text[:marker]
    return text.strip()


def _resolve_python(python_path: str) -> str:
    """优先用配置的解释器；不存在时回退到 PATH 上的 python。

    exe 模式下没有可用的 Python 时明确报错，避免把 RelayAgent.exe 当成解释器。
    """
    if python_path and os.path.exists(python_path):
        return python_path
    found = shutil.which("python")
    if found:
        return found
    if getattr(sys, "frozen", False):
        raise RelayError(
            ErrorCode.E_TOOL_DENIED,
            "exec_python unavailable: no Python installed on this machine (exe mode)",
        )
    return sys.executable


class PathGuard:
    """路径白名单；roots 为空表示不限制（放开所有路径）。"""

    def __init__(self, roots: list[str]) -> None:
        self.roots = [Path(r).resolve() for r in roots if r]

    def check(self, remote_path: str) -> Path:
        target = Path(remote_path).resolve()
        if not self.roots:
            return target
        if not any(str(target).lower().startswith(str(r).lower()) for r in self.roots):
            raise RelayError(ErrorCode.E_PATH_DENIED, remote_path)
        return target


async def _kill_tree(pid: int) -> None:
    await asyncio.create_subprocess_exec(
        "taskkill", "/F", "/T", "/PID", str(pid), stdout=asyncio.subprocess.DEVNULL
    )


async def run_shell(command: str, cwd: str | None, timeout: int) -> dict:
    # 强制 PowerShell 用 UTF-8 输出，否则中文会按 GBK 输出、被当成 UTF-8 解码而乱码
    wrapped = (
        "$ProgressPreference='SilentlyContinue'; "
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
        "$OutputEncoding=[System.Text.Encoding]::UTF8; "
        + command
    )
    encoded = base64.b64encode(wrapped.encode("utf-16-le")).decode("ascii")
    args = ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]
    started = time.time()
    proc = await asyncio.create_subprocess_exec(
        *args,
        cwd=cwd or None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        creationflags=0x08000000,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        timed_out = False
    except TimeoutError:
        await _kill_tree(proc.pid)
        out, err = await proc.communicate()
        timed_out = True
    code = proc.returncode if not timed_out else -1
    return {
        "success": code == 0,
        "exitCode": code,
        "stdout": _decode(out or b"")[: 1024 * 1024],
        "stderr": _clean_stderr(err)[: 1024 * 1024],
        "durationMs": int((time.time() - started) * 1000),
    }


async def run_python(script: str, cwd: str | None, python_path: str, timeout: int) -> dict:
    work = TMP_DIR / "tasks" / uuid.uuid4().hex
    work.mkdir(parents=True, exist_ok=True)
    script_file = work / "task.py"
    script_file.write_text(script, encoding="utf-8")
    exe = _resolve_python(python_path)
    started = time.time()
    env = os.environ.copy()
    # 子进程统一 UTF-8 输出，避免中文变 ???? / 乱码
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = await asyncio.create_subprocess_exec(
        exe,
        "-u",
        str(script_file),
        cwd=cwd or str(work),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        creationflags=0x08000000,
        env=env,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        timed_out = False
    except TimeoutError:
        await _kill_tree(proc.pid)
        out, err = await proc.communicate()
        timed_out = True
    return {
        "success": proc.returncode == 0 and not timed_out,
        "exitCode": proc.returncode if not timed_out else -1,
        "stdout": _decode(out or b"")[: 1024 * 1024],
        "stderr": _clean_stderr(err)[: 1024 * 1024],
        "durationMs": int((time.time() - started) * 1000),
        "pythonUsed": exe,
    }


def list_dir(guard: PathGuard, remote_path: str) -> dict:
    target = guard.check(remote_path)
    if not target.is_dir():
        raise RelayError(ErrorCode.E_BAD_REQUEST, "not a directory")
    items = []
    for idx, entry in enumerate(os.scandir(target)):
        if idx >= 1000:
            break
        st = entry.stat()
        items.append(
            {
                "name": entry.name,
                "isDir": entry.is_dir(),
                "size": st.st_size,
                "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    return {"path": str(target), "items": items}


def stat_path(guard: PathGuard, remote_path: str) -> dict:
    target = guard.check(remote_path)
    if not target.exists():
        raise RelayError(ErrorCode.E_BAD_REQUEST, "not found")
    st = target.stat()
    return {
        "path": str(target),
        "isDir": target.is_dir(),
        "size": st.st_size,
        "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
    }


def search_files(guard: PathGuard, remote_path: str, pattern: str) -> dict:
    base = guard.check(remote_path)
    found = []
    for p in base.glob(pattern):
        found.append({"path": str(p), "isDir": p.is_dir(), "size": p.stat().st_size})
        if len(found) >= 500:
            break
    return {"items": found}


def delete_file(guard: PathGuard, remote_path: str) -> dict:
    target = guard.check(remote_path)
    if not target.is_file():
        raise RelayError(ErrorCode.E_BAD_REQUEST, "only single file delete is allowed")
    target.unlink()
    return {"deleted": str(target)}


def tail_file(guard: PathGuard, remote_path: str, lines: int) -> dict:
    target = guard.check(remote_path)
    if not target.is_file():
        raise RelayError(ErrorCode.E_BAD_REQUEST, "not a file")
    with target.open("rb") as fh:
        fh.seek(0, os.SEEK_END)
        size = fh.tell()
        fh.seek(max(size - 256 * 1024, 0))
        content = _decode(fh.read())
    return {"path": str(target), "content": "\n".join(content.splitlines()[-lines:])}


async def service_control(service_name: str, action: str) -> dict:
    mapping = {"start": "start", "stop": "stop", "status": "query"}
    verb = mapping.get(action, "query" if action == "restart" else action)
    if action == "restart":
        await asyncio.create_subprocess_exec("sc.exe", "stop", service_name)
        await asyncio.sleep(2)
        await asyncio.create_subprocess_exec("sc.exe", "start", service_name)
    proc = await asyncio.create_subprocess_exec(
        "sc.exe", verb, service_name, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    out, err = await proc.communicate()
    return {"success": proc.returncode == 0, "stdout": _decode(out), "stderr": _decode(err)}


async def dispatch(action: str, data: dict, guard: PathGuard, python_path: str) -> dict:
    if action == "exec_shell":
        return await run_shell(data.get("command", ""), data.get("cwd"), int(data.get("timeout") or 60))
    if action == "exec_python":
        return await run_python(
            data.get("scriptContent", ""),
            data.get("cwd"),
            data.get("pythonPath") or python_path,
            int(data.get("timeout") or 60),
        )
    if action == "file_list":
        return list_dir(guard, data.get("remotePath", ""))
    if action == "file_stat":
        return stat_path(guard, data.get("remotePath", ""))
    if action == "file_search":
        return search_files(guard, data.get("remotePath", ""), data.get("pattern", "*"))
    if action == "file_delete":
        return delete_file(guard, data.get("remotePath", ""))
    if action == "log_tail":
        return tail_file(guard, data.get("path", ""), int(data.get("lines") or 100))
    if action == "service_control":
        return await service_control(data.get("serviceName", ""), data.get("action", "status"))
    if action == "agent_status":
        return {
            "connected": True,
            "python": python_path,
            "switches": {},
        }
    raise RelayError(ErrorCode.E_BAD_REQUEST, f"unsupported action {action}")
