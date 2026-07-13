"""Configuration from environment variables only."""
import os

ALEM_URL = "https://llm.alem.ai/v1/chat/completions"
ALEM_AUDIO_URL = "https://llm.alem.ai/v1/audio/transcriptions"

PLAN_LIMITS = {"free": 5, "pro": 10**9, "school": 10**9}
PORT = int(os.environ.get("PORT", "8000"))
SESSION_MAX_AGE = int(os.environ.get("SESSION_MAX_AGE", str(86400 * 30)))

COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0").strip().lower() in ("1", "true", "yes")
DEV_MODE = os.environ.get("DEV_MODE", "0").strip().lower() in ("1", "true", "yes")
DEMO_BILLING = os.environ.get("DEMO_BILLING", "0").strip().lower() in ("1", "true", "yes")
ENABLE_ADMIN_RESET = os.environ.get("ENABLE_ADMIN_RESET", "0").strip().lower() in ("1", "true", "yes")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
INDEX_HTML = os.path.join(STATIC_DIR, "index.html")
MIGRATIONS_DIR = os.path.join(os.path.dirname(__file__), "migrations")

RATE_LIMIT_WINDOW = int(os.environ.get("RATE_LIMIT_WINDOW", "60"))
RATE_LIMIT_AUTH = int(os.environ.get("RATE_LIMIT_AUTH", "30"))
RATE_LIMIT_API = int(os.environ.get("RATE_LIMIT_API", "120"))
RATE_LIMIT_AI = int(os.environ.get("RATE_LIMIT_AI", "20"))


def _valid_sk_key(val):
    return val.startswith("sk-") and len(val) >= 20


def _env(name):
    val = os.environ.get(name, "").strip()
    if name == "KEY_KAZLLM" and not _valid_sk_key(val):
        alem = os.environ.get("KEY_ALEMLLM", "").strip()
        if _valid_sk_key(alem):
            return alem
    if val and val != "*":
        if name.startswith("KEY_") and not _valid_sk_key(val):
            return ""
        return val
    if DEV_MODE:
        return ""
    return ""


def _require(name):
    val = _env(name)
    if val:
        return val
    if DEV_MODE:
        return ""
    raise RuntimeError(f"Missing required environment variable: {name}")


def _optional_int(name, default):
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw else default


ADMIN_RESET_KEY = os.environ.get("ADMIN_RESET_KEY", "").strip()
if ENABLE_ADMIN_RESET and not ADMIN_RESET_KEY:
    if DEV_MODE:
        ADMIN_RESET_KEY = "dev-reset-only"
    else:
        raise RuntimeError("ENABLE_ADMIN_RESET=1 requires ADMIN_RESET_KEY")

GEMINI_API_KEY = _env("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest").strip() or "gemini-flash-latest"

KEYS = {
    "alemllm": _require("KEY_ALEMLLM"),
    "kazllm": _require("KEY_KAZLLM"),
    "ocr": _require("KEY_OCR"),
    "stt": _require("KEY_STT"),
}

DB = {
    "host": _env("PGHOST") or ("localhost" if DEV_MODE else _require("PGHOST")),
    "port": _optional_int("PGPORT", 5432),
    "user": _env("PGUSER") or ("postgres" if DEV_MODE else _require("PGUSER")),
    "password": _env("PGPASSWORD") or ("" if DEV_MODE else _require("PGPASSWORD")),
    "dbname": _env("PGDATABASE") or ("tort" if DEV_MODE else _require("PGDATABASE")),
}


def public_config():
    return {
        "demo_billing": DEMO_BILLING,
        "admin_reset": ENABLE_ADMIN_RESET,
    }
