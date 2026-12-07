import gzip
import json
import shutil
import time
from datetime import date
from pathlib import Path


def _months_ago(months: int = 6) -> str:
    today = date.today()
    year, month = today.year, today.month - months
    while month <= 0:
        month += 12
        year -= 1
    return f"{year:04d}-{month:02d}"


class AuditLogger:
    def __init__(self, log_dir: Path) -> None:
        self.audit_path = log_dir / "audit" / "audit.log"
        self.security_path = log_dir / "security" / "security.log"
        self.archive_dir = log_dir / "audit" / "archive"
        for p in (self.audit_path, self.security_path):
            p.parent.mkdir(parents=True, exist_ok=True)
        self.archive_dir.mkdir(parents=True, exist_ok=True)

    def _append(self, path: Path, payload: dict) -> None:
        payload = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), **payload}
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def audit(self, **fields) -> None:
        self._append(self.audit_path, fields)

    def security(self, **fields) -> None:
        self._append(self.security_path, fields)

    def archive(self) -> None:
        if self.audit_path.exists() and self.audit_path.stat().st_size > 0:
            file_month = time.strftime("%Y-%m", time.localtime(self.audit_path.stat().st_mtime))
            current = time.strftime("%Y-%m")
            if file_month != current:
                dst = self.archive_dir / f"audit-{file_month}.log.gz"
                with self.audit_path.open("rb") as src, gzip.open(dst, "wb") as out:
                    shutil.copyfileobj(src, out)
                self.audit_path.write_text("", encoding="utf-8")
        cutoff = _months_ago(6)
        for item in self.archive_dir.glob("audit-*.log.gz"):
            month = item.name.replace("audit-", "").replace(".log.gz", "")
            if month < cutoff:
                item.unlink()
