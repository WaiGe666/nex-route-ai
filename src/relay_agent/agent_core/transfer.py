import base64
import json
import uuid
from pathlib import Path

from relay_agent.agent_core.executor import PathGuard
from relay_agent.config.loader import TMP_DIR
from shared.protocol.errors import ErrorCode, RelayError

ROOT = TMP_DIR / "transfers"
DEFAULT_CHUNK = 256 * 1024


def _cleanup(folder: Path) -> None:
    if not folder.exists():
        return
    for item in folder.iterdir():
        if item.is_file():
            item.unlink()
    folder.rmdir()


class TransferManager:
    def __init__(self) -> None:
        ROOT.mkdir(parents=True, exist_ok=True)

    def _dir(self, transfer_id: str) -> Path:
        d = ROOT / transfer_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _meta_path(self, transfer_id: str) -> Path:
        return self._dir(transfer_id) / "meta.json"

    def _save(self, transfer_id: str, meta: dict) -> None:
        self._meta_path(transfer_id).write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

    def _load(self, transfer_id: str) -> dict:
        p = self._meta_path(transfer_id)
        if not p.exists():
            raise RelayError(ErrorCode.E_TRANSFER, "unknown transfer")
        return json.loads(p.read_text(encoding="utf-8"))

    def upload_start(self, data: dict, guard: PathGuard) -> dict:
        remote_path = data.get("remotePath", "")
        if remote_path:
            guard.check(remote_path)
        transfer_id = data.get("transferId") or uuid.uuid4().hex
        meta = {
            "kind": "upload",
            "remotePath": data.get("remotePath", ""),
            "totalSize": int(data.get("totalSize") or 0),
            "chunkSize": int(data.get("chunkSize") or DEFAULT_CHUNK),
            "chunks": [],
        }
        existing = self._meta_path(transfer_id)
        if existing.exists():
            meta = self._load(transfer_id)
        self._save(transfer_id, meta)
        return {
            "transferId": transfer_id,
            "chunkSize": meta["chunkSize"],
            "uploaded": sorted(meta["chunks"]),
        }

    def upload_chunk(self, transfer_id: str, index: int, chunk_b64: str) -> dict:
        meta = self._load(transfer_id)
        raw = base64.b64decode(chunk_b64)
        (self._dir(transfer_id) / f"{index:08d}.part").write_bytes(raw)
        if index not in meta["chunks"]:
            meta["chunks"].append(index)
            self._save(transfer_id, meta)
        return {"transferId": transfer_id, "received": index, "count": len(meta["chunks"])}

    def upload_finish(self, transfer_id: str, guard: PathGuard) -> dict:
        meta = self._load(transfer_id)
        target = guard.check(meta["remotePath"])
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb") as out:
            for idx in sorted(meta["chunks"]):
                out.write((self._dir(transfer_id) / f"{idx:08d}.part").read_bytes())
        size = target.stat().st_size
        _cleanup(self._dir(transfer_id))
        return {"transferId": transfer_id, "path": str(target), "size": size}

    def upload_cancel(self, transfer_id: str) -> dict:
        _cleanup(self._dir(transfer_id))
        return {"transferId": transfer_id, "cancelled": True}

    def download_start(self, data: dict, guard: PathGuard) -> dict:
        target = guard.check(data.get("remotePath", ""))
        if not target.is_file():
            raise RelayError(ErrorCode.E_BAD_REQUEST, "not a file")
        chunk_size = int(data.get("chunkSize") or DEFAULT_CHUNK)
        transfer_id = data.get("transferId") or uuid.uuid4().hex
        meta = {"kind": "download", "remotePath": str(target), "chunkSize": chunk_size}
        self._save(transfer_id, meta)
        total = target.stat().st_size
        return {
            "transferId": transfer_id,
            "totalSize": total,
            "chunkSize": chunk_size,
            "chunks": (total + chunk_size - 1) // chunk_size,
        }

    def download_chunk(self, transfer_id: str, index: int, guard: PathGuard) -> dict:
        meta = self._load(transfer_id)
        target = guard.check(meta["remotePath"])
        size = meta["chunkSize"]
        with target.open("rb") as fh:
            fh.seek(index * size)
            raw = fh.read(size)
        return {
            "transferId": transfer_id,
            "chunkIndex": index,
            "chunkData": base64.b64encode(raw).decode("ascii"),
            "eof": len(raw) < size,
        }

    def download_cancel(self, transfer_id: str) -> dict:
        _cleanup(self._dir(transfer_id))
        return {"transferId": transfer_id, "cancelled": True}
