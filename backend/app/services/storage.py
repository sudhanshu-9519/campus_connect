"""File storage behind a small interface.

Only ``LocalFileStorage`` exists today. Object storage (S3, Azure Blob, …) can
be added later by implementing the same four methods.

Storage keys are always generated here (``<32 hex chars>.<ext>``) and checked
against a strict pattern before touching the filesystem, so user input can
never influence a path.
"""

import hashlib
import os
import re
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Protocol

from app.config import get_settings

_KEY_RE = re.compile(r"^[0-9a-f]{32}\.[a-z0-9]{1,8}$")
CHUNK_SIZE = 1024 * 1024


class StorageError(Exception):
    pass


class FileTooLarge(StorageError):
    pass


@dataclass(frozen=True)
class StoredFile:
    key: str
    size_bytes: int
    sha256: str


class FileStorage(Protocol):
    def save(self, stream: BinaryIO, ext: str, *, max_bytes: int, prefix: bytes = b"") -> StoredFile: ...
    def path_for(self, key: str) -> Path: ...
    def exists(self, key: str) -> bool: ...
    def delete(self, key: str) -> None: ...


class LocalFileStorage:
    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir).resolve()

    def _safe_path(self, key: str) -> Path:
        if not _KEY_RE.match(key):
            raise StorageError("Invalid storage key.")
        # Two-level fan-out keeps directories small: ab/abcdef....pdf
        path = (self.base_dir / key[:2] / key).resolve()
        if self.base_dir not in path.parents:
            raise StorageError("Invalid storage key.")
        return path

    def save(self, stream: BinaryIO, ext: str, *, max_bytes: int, prefix: bytes = b"") -> StoredFile:
        """Stream to disk, enforcing ``max_bytes``. ``prefix`` = bytes already read for sniffing."""
        if not re.fullmatch(r"[a-z0-9]{1,8}", ext):
            raise StorageError("Invalid file extension.")
        key = f"{secrets.token_hex(16)}.{ext}"
        path = self._safe_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".part")

        digest = hashlib.sha256()
        size = 0
        try:
            # "xb" fails if the file somehow exists, so nothing is ever overwritten.
            with open(tmp, "xb") as out:
                chunk = prefix
                while True:
                    if chunk:
                        size += len(chunk)
                        if size > max_bytes:
                            raise FileTooLarge()
                        digest.update(chunk)
                        out.write(chunk)
                    chunk = stream.read(CHUNK_SIZE)
                    if not chunk:
                        break
            os.replace(tmp, path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return StoredFile(key=key, size_bytes=size, sha256=digest.hexdigest())

    def path_for(self, key: str) -> Path:
        return self._safe_path(key)

    def exists(self, key: str) -> bool:
        try:
            return self._safe_path(key).is_file()
        except StorageError:
            return False

    def delete(self, key: str) -> None:
        self._safe_path(key).unlink(missing_ok=True)


def get_storage() -> FileStorage:
    """FastAPI dependency (and helper) returning the configured storage backend."""
    return LocalFileStorage(get_settings().upload_dir)
