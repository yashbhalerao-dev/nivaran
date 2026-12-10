"""Django settings for Nivaran.

Everything environment-specific comes from environment variables (or a local .env file),
so the same code runs on a laptop (SQLite), on Vercel + Neon (Postgres) or in Docker.
"""
import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", not os.getenv("VERCEL"))  # on by default for local work, off by default on Vercel, so a forgotten setting cannot expose debug pages
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "*" if DEBUG else ".vercel.app,localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "https://nivaran-pi-three.vercel.app/")

if not DEBUG:
    if SECRET_KEY.startswith("dev-only"):
        raise RuntimeError("Set DJANGO_SECRET_KEY when DJANGO_DEBUG is off.")
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # Vercel / most proxies terminate TLS
    # Cookies are HTTPS-only in production. NIVARAN_HTTPS=false exists only for trying the container on http://localhost.
    if env_bool("NIVARAN_HTTPS", True):
        SESSION_COOKIE_SECURE = True
        CSRF_COOKIE_SECURE = True
        SECURE_SSL_REDIRECT = True
        SECURE_HSTS_SECONDS = 31536000
        SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "core",
    "accounts",
    "grievances",
    "agents",
    "api",
    "web",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.security.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "web.context_processors.site",
            ],
        },
    },
]

# --- Database: SQLite locally, Neon/any Postgres when DATABASE_URL is set -------------------
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=int(os.getenv("DB_CONN_MAX_AGE", "0")),
    )
}
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    # Several requests can write at once (e.g. two people filing together). WAL lets readers continue during a write, a long timeout
    # waits instead of failing, and IMMEDIATE takes the write lock up front so two writers cannot deadlock on an upgrade.
    DATABASES["default"].setdefault("OPTIONS", {}).update({"timeout": 20, "transaction_mode": "IMMEDIATE",
                                                           "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;"})
if DATABASES["default"]["ENGINE"].endswith("postgresql"):
    # Neon's pooled endpoint (pgbouncer) does not support server-side cursors.
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
    if "-pooler" in (DATABASES["default"].get("HOST") or ""):
        # pgbouncer in transaction mode: do not use server-side prepared statements
        DATABASES["default"].setdefault("OPTIONS", {})["prepare_threshold"] = None

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

# --- Static files: served by WhiteNoise (works on Vercel without a collectstatic build) ------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = True

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"]
    + (["rest_framework.renderers.BrowsableAPIRenderer"] if DEBUG else []),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.getenv("NIVARAN_THROTTLE_ANON", "120/min"),
        "upload": os.getenv("NIVARAN_THROTTLE_UPLOAD", "30/hour"),   # photo uploads
        "speech": os.getenv("NIVARAN_THROTTLE_SPEECH", "30/hour"),   # server-side transcription (costs money)
        "account": os.getenv("NIVARAN_THROTTLE_ACCOUNT", "10/hour"),  # export / delete my data
        "reveal": os.getenv("NIVARAN_THROTTLE_REVEAL", "60/hour"),   # officers revealing a citizen's contact details
    },
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "INFO")},
}

# --- Nivaran application settings -----------------------------------------------------------
NIVARAN = {
    "PROJECT_NAME": os.getenv("NIVARAN_PROJECT_NAME", "Nivaran"),
    # Shows a "demo data" notice in the footer. Turn off once real data is loaded.
    "DEMO_MODE": env_bool("NIVARAN_DEMO_MODE", True),
    # One-click public demo sessions are opt-in and use only reserved synthetic accounts.
    "DEMO_LOGIN_ENABLED": env_bool("NIVARAN_DEMO_LOGIN_ENABLED", False),
    # Policy gate: below this combined confidence a case always goes to a human.
    "CONFIDENCE_THRESHOLD": float(os.getenv("NIVARAN_CONFIDENCE_THRESHOLD", "0.70")),
    "RAG_TOP_K": int(os.getenv("NIVARAN_RAG_TOP_K", "5")),
    # LLM: "auto" uses Gemini when GEMINI_API_KEY is set, else rules-only (offline) mode.
    "LLM_PROVIDER": os.getenv("LLM_PROVIDER", "auto"),  # auto | gemini | openai_compatible | none
    "GEMINI_API_KEY": os.getenv("GEMINI_API_KEY", ""),
    "GEMINI_MODEL": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    "GEMINI_EMBED_MODEL": os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001"),
    "GEMINI_EMBED_DIM": int(os.getenv("GEMINI_EMBED_DIM", "768")),
    "OPENAI_BASE_URL": os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1"),
    "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", ""),
    "OPENAI_MODEL": os.getenv("OPENAI_MODEL", "llama-3.3-70b-versatile"),
    "LLM_TIMEOUT": float(os.getenv("NIVARAN_LLM_TIMEOUT", "20")),
    # Observability (Langfuse ingestion API). Our own trace store is always on.
    "LANGFUSE_HOST": os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
    "LANGFUSE_PUBLIC_KEY": os.getenv("LANGFUSE_PUBLIC_KEY", ""),
    "LANGFUSE_SECRET_KEY": os.getenv("LANGFUSE_SECRET_KEY", ""),
    "LANGFUSE_PROJECT_ID": os.getenv("LANGFUSE_PROJECT_ID", ""),
    "LANGFUSE_PUBLIC_TRACES": env_bool("LANGFUSE_PUBLIC_TRACES", True),
    # Show complainant text in non-sensitive public traces (fine for synthetic data; set NIVARAN_PUBLIC_TRACE_TEXT=0 in real use).
    "PUBLIC_TRACE_TEXT": env_bool("NIVARAN_PUBLIC_TRACE_TEXT", True),
    "CRON_SECRET": os.getenv("CRON_SECRET", ""),
    "CONTACT_RETENTION_DAYS": int(os.getenv("NIVARAN_CONTACT_RETENTION_DAYS", "90")),
    "PUBLIC_STATS_TTL": int(os.getenv("NIVARAN_PUBLIC_STATS_TTL", "60")),  # seconds the public figures are reused; 0 = always fresh
    # Believe X-Forwarded-For (client address) only behind a proxy that overwrites it, such as Vercel.
    "TRUST_PROXY": env_bool("NIVARAN_TRUST_PROXY", bool(os.getenv("VERCEL"))),
    "OFFICER_KEY": os.getenv("NIVARAN_OFFICER_KEY", "demo-officer" if DEBUG else ""),
    # Mock webhook target (n8n / Zapier / webhook.site). Empty = record-only mock dispatch.
    "WEBHOOK_URL": os.getenv("NIVARAN_WEBHOOK_URL", ""),
    "GITHUB_URL": os.getenv("NIVARAN_GITHUB_URL", ""),
    "DEMO_VIDEO_URL": os.getenv("NIVARAN_DEMO_VIDEO_URL", ""),
    "LIVE_URL": os.getenv("NIVARAN_LIVE_URL", ""),
    # WhatsApp through Twilio (sandbox or approved sender). Empty = messages are recorded as SIMULATED.
    # Photos: Cloudinary when set, otherwise they are kept in the database.
    "CLOUDINARY_URL": os.getenv("CLOUDINARY_URL", ""),
    "CLOUDINARY_CLOUD_NAME": os.getenv("CLOUDINARY_CLOUD_NAME", ""),
    "CLOUDINARY_API_KEY": os.getenv("CLOUDINARY_API_KEY", ""),
    "CLOUDINARY_API_SECRET": os.getenv("CLOUDINARY_API_SECRET", ""),
    "TWILIO_ACCOUNT_SID": os.getenv("TWILIO_ACCOUNT_SID", ""),
    "TWILIO_AUTH_TOKEN": os.getenv("TWILIO_AUTH_TOKEN", ""),
    "TWILIO_WHATSAPP_FROM": os.getenv("TWILIO_WHATSAPP_FROM", ""),
    "TWILIO_SMS_FROM": os.getenv("TWILIO_SMS_FROM", ""),
    # One-time codes: auto = really send when an SMS provider / SMTP is set, otherwise show a labelled demo code while DEMO_MODE is on.
    "OTP_MODE": os.getenv("NIVARAN_OTP_MODE", "auto"),  # auto | demo
    # v4: a citizen must have a verified account to file. Turn on only for scripts and evaluators that file without signing in.
    "ALLOW_ANONYMOUS_COMPLAINTS": env_bool("NIVARAN_ALLOW_ANONYMOUS", False),
}

# Email through any SMTP server (Gmail app password, Brevo, Resend SMTP, ...). Empty host = messages are SIMULATED.
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Nivaran <no-reply@nivaran.invalid>")
