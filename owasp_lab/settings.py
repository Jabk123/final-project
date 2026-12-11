from pathlib import Path
import os
from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "local-training-only-not-for-deployment"
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "demo",
]

MIDDLEWARE = [
    "demo.middleware.LocalOnlyMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "owasp_lab.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "owasp_lab.wsgi.application"
ASGI_APPLICATION = "owasp_lab.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = []
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "/login/"

FERNET_KEY = os.environ.get("FERNET_KEY", "")
if not FERNET_KEY:
    KEY_DIR = BASE_DIR / ".keys"
    KEY_DIR.mkdir(exist_ok=True)
    KEY_FILE = KEY_DIR / "fernet.key"
    if KEY_FILE.exists():
        FERNET_KEY = KEY_FILE.read_text(encoding="ascii").strip()
    else:
        FERNET_KEY = Fernet.generate_key().decode("ascii")
        KEY_FILE.write_text(FERNET_KEY, encoding="ascii")
try:
    Fernet(FERNET_KEY.encode("ascii"))
except (ValueError, UnicodeEncodeError) as exc:
    raise ImproperlyConfigured(
        "FERNET_KEY must be 32 url-safe base64-encoded bytes. "
        "Generate one with: python -c "
        "\"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
    ) from exc

LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "security": {
            "format": "%(asctime)s %(levelname)s event=%(event)s username=%(username)s "
                      "remote_addr=%(remote_addr)s result=%(result)s",
        },
        "console": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "security_console": {
            "class": "logging.StreamHandler",
            "formatter": "console",
        },
        "security_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": BASE_DIR / "logs" / "security.log",
            "maxBytes": 1024 * 1024,
            "backupCount": 5,
            "formatter": "security",
        },
    },
    "loggers": {
        "security": {
            "handlers": ["security_console", "security_file"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}
