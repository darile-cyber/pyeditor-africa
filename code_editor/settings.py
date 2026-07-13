from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-in-production")
DEBUG = os.getenv("DEBUG", "True") == "True"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "channels",        # WebSocket pour output temps réel
    "editor",
    "users",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF     = "code_editor.urls"
WSGI_APPLICATION = "code_editor.wsgi.application"
ASGI_APPLICATION = "code_editor.asgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.debug",
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# Channel layers (Redis en prod, in-memory en dev)
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer"
    }
}

STATIC_URL  = "/static/"
#STATICFILES_DIRS = [BASE_DIR / "static"]
FIXTURE_DIRS = [BASE_DIR / "fixtures"]
MEDIA_URL   = "/media/"
MEDIA_ROOT  = BASE_DIR / "media"

LOGIN_URL           = "/users/login/"
LOGIN_REDIRECT_URL  = "/editor/"
LOGOUT_REDIRECT_URL = "/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "fr-fr"
TIME_ZONE     = "Africa/Dakar"
USE_TZ        = True

# ── Sandbox Docker config ──────────────────────────────────────────────────────
SANDBOX_ENABLED         = os.getenv("SANDBOX_ENABLED", "True") == "True"
SANDBOX_IMAGE           = os.getenv("SANDBOX_IMAGE", "code-sandbox:latest")
SANDBOX_TIMEOUT_SECONDS = int(os.getenv("SANDBOX_TIMEOUT", "10"))
SANDBOX_MAX_OUTPUT_BYTES = int(os.getenv("SANDBOX_MAX_OUTPUT", str(64 * 1024)))  # 64 KB
SANDBOX_MEMORY_LIMIT    = os.getenv("SANDBOX_MEMORY", "64m")
SANDBOX_CPU_QUOTA       = int(os.getenv("SANDBOX_CPU_QUOTA", "50000"))  # 50% d'un CPU

# Langages supportés
SUPPORTED_LANGUAGES = {
    "python":     {"name": "Python 3.11",   "ext": ".py",  "icon": "🐍"},
    "javascript": {"name": "JavaScript",    "ext": ".js",  "icon": "⚡"},
    "bash":       {"name": "Bash",          "ext": ".sh",  "icon": "🐚"},
    "c":          {"name": "C",             "ext": ".c",   "icon": "⚙️"},
}

# Plans et crédits
FREE_EXECUTIONS_PER_DAY = int(os.getenv("FREE_EXECUTIONS", "50"))
