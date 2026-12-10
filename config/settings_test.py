"""Settings used by the test-suite: always offline, SQLite by default (PostgreSQL via TEST_DATABASE_URL), no throttling."""
import os

import dj_database_url

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

from .settings import *  # noqa: F401,F403
from .settings import NIVARAN, REST_FRAMEWORK

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
if os.environ.get("TEST_DATABASE_URL"):  # run the same suite against PostgreSQL (what Neon runs): TEST_DATABASE_URL=postgres://...
    DATABASES = {"default": dj_database_url.parse(os.environ["TEST_DATABASE_URL"])}
NIVARAN = {
    **NIVARAN,
    "LLM_PROVIDER": "none",
    "GEMINI_API_KEY": "",
    "OPENAI_API_KEY": "",
    "LANGFUSE_PUBLIC_KEY": "",
    "LANGFUSE_SECRET_KEY": "",
    "WEBHOOK_URL": "",
    "PUBLIC_STATS_TTL": 0,
    "CLOUDINARY_URL": "",
    "CLOUDINARY_CLOUD_NAME": "",
    "CLOUDINARY_API_KEY": "",
    "CLOUDINARY_API_SECRET": "",
    "TWILIO_ACCOUNT_SID": "",
    "TWILIO_AUTH_TOKEN": "",
    "TWILIO_WHATSAPP_FROM": "",
    "TWILIO_SMS_FROM": "",
    "OTP_MODE": "auto",
    "ALLOW_ANONYMOUS_COMPLAINTS": True,  # the v1-v3 tests file without signing in; the v4 tests switch this off to check the real default
}
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": [],
                  "DEFAULT_THROTTLE_RATES": {k: "100000/min" for k in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
DEBUG = False
ALLOWED_HOSTS = ["*"]
