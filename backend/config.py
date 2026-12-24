import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"


def _load_env_file(path: Path) -> None:
    """Minimal .env loader (no external dependency required)."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_env_file(ENV_PATH)


class Config:
    BASE_DIR = BASE_DIR
    DB_PATH = Path(os.environ.get("EDITH_DB_PATH", "").strip() or BASE_DIR / "edith.db")
    EDITH_PIN = os.environ.get("EDITH_PIN", "2607").strip()
    SESSION_SECRET = os.environ.get("SESSION_SECRET", "").strip() or secrets.token_hex(32)
    AUTO_LOCK_MINUTES = max(1, int(os.environ.get("AUTO_LOCK_MINUTES", "5") or 5))
    AI_PROVIDER = os.environ.get("AI_PROVIDER", "gemini").strip().lower()
    AI_API_KEY = os.environ.get("AI_API_KEY", "").strip()
    AI_MODEL = os.environ.get("AI_MODEL", "gemini-2.0-flash").strip()
    AI_BASE_URL = os.environ.get("AI_BASE_URL", "").strip()
    HOST = os.environ.get("HOST", "127.0.0.1").strip()
    PORT = int(os.environ.get("PORT", "5000") or 5000)
    DEBUG = os.environ.get("DEBUG", "false").strip().lower() == "true"
    CROSS_SITE_COOKIES = os.environ.get("CROSS_SITE_COOKIES", "false").strip().lower() == "true"
    ALLOWED_ORIGINS = [
        origin.strip()
        for origin in os.environ.get(
            "ALLOWED_ORIGINS",
            "https://thilak-maker.github.io,http://127.0.0.1:5000,http://localhost:5000",
        ).split(",")
        if origin.strip()
    ]

    @classmethod
    def public_status(cls) -> dict:
        """Safe configuration snapshot with NO secrets or PIN exposed."""
        return {
            "ai_configured": bool(cls.AI_API_KEY),
            "ai_provider": cls.AI_PROVIDER,
            "ai_model": cls.AI_MODEL,
            "auto_lock_minutes": cls.AUTO_LOCK_MINUTES,
        }
