import asyncio
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from shared.protocol.errors import ErrorCode, RelayError

MAX_OUTPUT = 1024 * 1024


@dataclass
class TaskRecord:
    task_id: str
    client_id: str
    server_id: str
    action: str
    timeout: int
    status: str = "pending"
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    error: str = ""
    python_used: str = ""
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    future: asyncio.Future | None = None

    def snapshot(self) -> dict:
        return {
            "taskId": self.task_id,
            "clientId": self.client_id,
            "serverId": self.server_id,
            "action": self.action,
            "status": self.status,
            "exitCode": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "error": self.error,
            "pythonUsed": self.python_used,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }


class TaskManager:
    def __init__(self, history_limit: int = 2000, path: Path | None = None) -> None:
        self.tasks: dict[str, TaskRecord] = {}
        self.history_limit = history_limit
        self.path = path
        self._load()

    def _load(self) -> None:
        if not self.path or not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, list):
            return
        for item in data[-self.history_limit :]:
            try:
                rec = TaskRecord(
                    task_id=item["taskId"],
                    client_id=item.get("clientId", ""),
                    server_id=item.get("serverId", ""),
                    action=item.get("action", ""),
                    timeout=0,
                )
                rec.status = item.get("status", "success")
                rec.stdout = item.get("stdout", "")
                rec.stderr = item.get("stderr", "")
                rec.exit_code = item.get("exitCode")
                rec.error = item.get("error", "")
                rec.python_used = item.get("pythonUsed", "")
                rec.created_at = item.get("createdAt", time.time())
                rec.updated_at = item.get("updatedAt", time.time())
                self.tasks[rec.task_id] = rec
            except (KeyError, TypeError):
                continue

    def _save(self) -> None:
        if not self.path:
            return
        try:
            items = [r.snapshot() for r in self.tasks.values()]
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(items[-self.history_limit :], ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            pass

    def create(self, client_id: str, server_id: str, action: str, timeout: int) -> TaskRecord:
        task_id = uuid.uuid4().hex
        rec = TaskRecord(task_id, client_id, server_id, action, timeout)
        rec.future = asyncio.get_running_loop().create_future()
        self.tasks[task_id] = rec
        self._trim()
        self._save()
        return rec

    def get(self, task_id: str) -> TaskRecord:
        rec = self.tasks.get(task_id)
        if not rec:
            raise RelayError(ErrorCode.E_TASK_NOT_FOUND, task_id)
        return rec

    def mark_running(self, task_id: str) -> None:
        rec = self.tasks.get(task_id)
        if rec and rec.status == "pending":
            rec.status = "running"
            rec.updated_at = time.time()

    def resolve(self, task_id: str, payload: dict) -> None:
        rec = self.tasks.get(task_id) if task_id in self.tasks else None
        if not rec or rec.status in ("killed", "timeout"):
            return
        rec.exit_code = payload.get("exitCode")
        rec.stdout = (payload.get("stdout") or "")[:MAX_OUTPUT]
        rec.stderr = (payload.get("stderr") or "")[:MAX_OUTPUT]
        rec.python_used = payload.get("pythonUsed") or ""
        rec.status = "success" if payload.get("success") else "failed"
        rec.updated_at = time.time()
        if rec.future and not rec.future.done():
            rec.future.set_result(rec.snapshot())
        self._save()

    def fail_server(self, server_id: str, code: ErrorCode) -> None:
        changed = False
        for rec in self.tasks.values():
            if rec.server_id == server_id and rec.status in ("pending", "running"):
                rec.status = "failed"
                rec.error = code.value
                rec.updated_at = time.time()
                changed = True
                if rec.future and not rec.future.done():
                    rec.future.set_result(rec.snapshot())
        if changed:
            self._save()

    def kill(self, task_id: str) -> dict:
        rec = self.get(task_id)
        if rec.status in ("pending", "running"):
            rec.status = "killed"
            rec.updated_at = time.time()
            if rec.future and not rec.future.done():
                rec.future.set_result(rec.snapshot())
            self._save()
        return rec.snapshot()

    def output(self, task_id: str, offset: int = 0) -> dict:
        rec = self.get(task_id)
        return {
            "taskId": task_id,
            "status": rec.status,
            "offset": len(rec.stdout),
            "stdout": rec.stdout[max(offset, 0):],
            "stderr": rec.stderr,
        }

    def list(self, state: str | None = None) -> list[dict]:
        items = [r.snapshot() for r in self.tasks.values()]
        if state:
            items = [i for i in items if i["status"] == state]
        return sorted(items, key=lambda x: x["createdAt"], reverse=True)

    def _trim(self) -> None:
        if len(self.tasks) <= self.history_limit:
            return
        done = [r for r in self.tasks.values() if r.status not in ("pending", "running")]
        for rec in sorted(done, key=lambda r: r.updated_at)[: len(self.tasks) - self.history_limit]:
            self.tasks.pop(rec.task_id, None)
