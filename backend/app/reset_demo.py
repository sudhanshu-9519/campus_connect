"""Rebuild a clean local demo: fresh database, empty upload store, demo seed.

    python -m app.reset_demo --yes

Stop the backend first (Windows can't delete an open SQLite file).

Safety:
* refuses when CC_ENVIRONMENT=production, and without --yes;
* only works with SQLite (it deletes the database file);
* in the upload folder it deletes *only* files whose names look like
  generated storage keys (``ab/<32 hex>.<ext>``), so a misconfigured
  CC_UPLOAD_DIR can never wipe unrelated files.
"""

import argparse
import re
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

from app.config import BACKEND_DIR, get_settings

_KEY_FILE = re.compile(r"^[0-9a-f]{32}\.[a-z0-9]{1,8}(\.part)?$")


def _sqlite_path(url: str) -> Path:
    if not url.startswith("sqlite:///"):
        raise SystemExit("reset_demo only supports SQLite databases.")
    return Path(url.removeprefix("sqlite:///"))


def _clear_uploads(upload_dir: Path) -> int:
    removed = 0
    if not upload_dir.is_dir():
        return 0
    for sub in upload_dir.iterdir():
        if not (sub.is_dir() and re.fullmatch(r"[0-9a-f]{2}", sub.name)):
            continue
        for f in sub.iterdir():
            if f.is_file() and _KEY_FILE.match(f.name) and f.name.startswith(sub.name):
                f.unlink()
                removed += 1
        if not any(sub.iterdir()):
            sub.rmdir()
    return removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rebuild the local demo database and files.")
    parser.add_argument("--yes", action="store_true", help="confirm that local data may be deleted")
    args = parser.parse_args(argv)
    settings = get_settings()

    if settings.environment.lower() == "production":
        print("Refusing to reset data in production.", file=sys.stderr)
        return 1
    db_path = _sqlite_path(settings.database_url)
    if not args.yes:
        print(f"This deletes {db_path} and all uploaded files in {settings.upload_dir}.")
        print("Run again with --yes to continue.")
        return 1

    for suffix in ("", "-journal", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        try:
            p.unlink(missing_ok=True)
        except PermissionError:
            print(f"Couldn't delete {p} – stop the backend server first.", file=sys.stderr)
            return 1
    files = _clear_uploads(Path(settings.upload_dir))
    print(f"Removed database and {files} uploaded file(s).")

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(cfg, "head")

    from app.seed import run

    run(["--demo-docs"])
    print("Demo reset complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
