"""Application settings, loaded from environment variables or backend/.env.

All variables use the ``CC_`` prefix, e.g. ``CC_DATABASE_URL``.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CC_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Campus Connection API"
    app_version: str = "0.4.0"
    environment: str = "development"

    # SQLite by default; any SQLAlchemy URL can be substituted later.
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'campus_connection.db').as_posix()}"

    # Comma-separated list of origins allowed to call the API from a browser.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Sessions: an opaque random token in an HttpOnly cookie; only its SHA-256
    # hash is stored server-side, so a leaked database can't be replayed.
    session_cookie_name: str = "cc_session"
    session_ttl_hours: int = 12
    # Set to true whenever the app is served over HTTPS (always in production).
    cookie_secure: bool = False

    # Login throttling: max failed attempts per email within the window.
    login_max_failures: int = 5
    login_window_minutes: int = 15

    # Used from Milestone 3 onward; files are stored here, never in the database.
    upload_dir: Path = BACKEND_DIR / "uploads"
    max_upload_mb: int = 20

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
