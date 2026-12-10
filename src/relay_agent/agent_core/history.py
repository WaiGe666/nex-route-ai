"""Agent 执行记录：内存环形缓冲 + history.jsonl 追加。"""
import json
import threading
import time
from pathlib import Path

from shared.paths import app_data_dir

HISTORY_PATH = app_data_dir() / "relay_agent" / "history.jsonl"


class HistoryStore:
    def __init__(self, limit: int = 2000) -> None:
        self.limit = max(100, int(limit))
        self._lock = threading.Lock()
        self._items: list[dict] = []
        self._since_compact = 0
        self._load()

    def _load(self) -> None:
        if not HISTORY_PATH.exists():
            return
        try:
            lines = HISTORY_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return
        for line in lines[-self.limit:]:
            try:
                self._items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        self._since_compact = len(lines)

    def _compact(self) -> None:
        try:
            tmp = HISTORY_PATH.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                for item in self._items[-self.limit:]:
                    fh.write(json.dumps(item, ensure_ascii=False) + "\n")
            tmp.replace(HISTORY_PATH)
            self._since_compact = len(self._items)
        except OSError:
            pass

    def add(self, record: dict) -> None:
        record.setdefault("ts", time.time())
        with self._lock:
            self._items.append(record)
            if len(self._items) > self.limit:
                self._items = self._items[-self.limit:]
            try:
                HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
                with HISTORY_PATH.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                self._since_compact += 1
            except OSError:
                pass
            if self._since_compact > self.limit * 2:
                self._compact()

    def list(self, limit: int = 200, keyword: str = "") -> list[dict]:
        with self._lock:
            items = list(reversed(self._items))
        if keyword:
            kw = keyword.lower()
            items = [i for i in items if kw in json.dumps(i, ensure_ascii=False).lower()]
        return items[: max(1, min(int(limit), 2000))]

    def count(self, exclude_actions: tuple[str, ...] = ()) -> int:
        with self._lock:
            if not exclude_actions:
                return len(self._items)
            return sum(1 for i in self._items if i.get("action") not in exclude_actions)
