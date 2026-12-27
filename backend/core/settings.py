import os
from pathlib import Path
from .hosts import allowed_hosts

ROOT = Path(__file__).resolve().parents[2]
MODE = os.environ.get("JASPER_MODE")
if MODE not in ("development", "production"):
    raise RuntimeError("Select an explicit Jasper One installation mode.")
# No production activation path in the qualification build.
SETUP_ONLY = MODE == "production"
SECRET_KEY = os.environ["JASPER_SECRET"]
if len(SECRET_KEY) < 50:
    raise RuntimeError("Invalid application secret")
ALLOWED_HOSTS = allowed_hosts(os.environ["JASPER_HOSTS"], os.getenv("JASPER_HOSTS_FILE"))
VERSION = (ROOT / "VERSION").read_text().strip()
BUILD = os.getenv("JASPER_BUILD", "working tree")
ROOT_URLCONF = "core.urls"
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth",
                  "django.contrib.sessions", "rest_framework", "core", "customers", "files", "equipment", "foundation", "projects", "workflows", "service", "configuration", "notifications", "credentials"]
JASPER_STORAGE = os.getenv("JASPER_STORAGE", "/var/lib/jasper-one/objects")
FILE_UPLOAD_MAX_MEMORY_SIZE = 0
DATA_UPLOAD_MAX_NUMBER_FILES = 1
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.Headers",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.Access",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
WHITENOISE_ROOT = ROOT / "frontend/dist"
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql",
                         "NAME": "jasperone", "OPTIONS": {"connect_timeout": 4}}}
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 8 * 3600
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 0  # self-signed LAN development certificate
SECURE_REFERRER_POLICY = "same-origin"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["foundation.policy.Administration"],
}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name}
    for name in ["UserAttributeSimilarityValidator", "CommonPasswordValidator",
                 "NumericPasswordValidator"]
] + [{"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
      "OPTIONS": {"min_length": 14}}]
LOGGING = {"version": 1, "disable_existing_loggers": False,
           "formatters": {"safe": {"()": "core.hosts.HostSafeFormatter"}},
           "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "safe"}},
           "loggers": {"django": {"handlers": ["console"], "propagate": False,
                                  "level": "WARNING"}}}
