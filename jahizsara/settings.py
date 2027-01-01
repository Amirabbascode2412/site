"""تنظیمات پروژه جهیزیه‌سرا. همه مقادیر حساس از متغیر محیطی خوانده می‌شوند."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


_env_file = BASE_DIR / ".env"
if _env_file.exists():  # متغیرهای خود سیستم اولویت دارند
    for _line in _env_file.read_text(encoding="utf-8-sig").splitlines():
        if "=" in _line and not _line.lstrip().startswith("#"):
            _key, _value = _line.split("=", 1)
            os.environ.setdefault(_key.strip(), _value.strip().strip('"'))


def env(name, default=""):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    return env(name, "1" if default else "0").lower() in ("1", "true", "yes")


DEBUG = env_bool("DJANGO_DEBUG", False)  # پیش‌فرض امن: خاموش
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-key")
if not DEBUG and SECRET_KEY == "dev-only-insecure-key":
    raise ImproperlyConfigured("DJANGO_SECRET_KEY باید در محیط production تنظیم شود")

ALLOWED_HOSTS = [h for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
SITE_URL = env("SITE_URL", "http://127.0.0.1:8000")

# کلید رمزنگاری اطلاعات حساس. در توسعه کلید نمونه استفاده می‌شود و در production اجباری است.
DEV_FIELD_KEY = "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY")
if not FIELD_ENCRYPTION_KEY:
    if DEBUG:
        FIELD_ENCRYPTION_KEY = DEV_FIELD_KEY
    else:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY باید در production تنظیم شود")
if not DEBUG and FIELD_ENCRYPTION_KEY == DEV_FIELD_KEY:
    raise ImproperlyConfigured("کلید نمونه توسعه در production مجاز نیست؛ کلید تصادفی بسازید")

INSTALLED_APPS = [
    "axes",  # قفل کردن ورود پس از تلاش‌های ناموفق
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
]

# دامنه‌هایی که فرم‌ها را از آن‌ها می‌پذیریم (پشت HTTPS و Nginx لازم است)
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("CSRF_TRUSTED_ORIGINS", env("SITE_URL")).split(",") if o.strip().startswith("http")]

ROOT_URLCONF = "jahizsara.urls"
WSGI_APPLICATION = "jahizsara.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "core" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site_settings",
            ],
        },
    },
]

# دیتابیس: اگر POSTGRES_DB تنظیم باشد PostgreSQL، وگرنه SQLite برای توسعه
if env("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB"),
            "USER": env("POSTGRES_USER"),
            "PASSWORD": env("POSTGRES_PASSWORD"),
            "HOST": env("POSTGRES_HOST", "localhost"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "60")),
            "OPTIONS": {"connect_timeout": 5},
        }
    }
else:
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    }

AUTH_USER_MODEL = "core.User"
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]
AXES_FAILURE_LIMIT = 5          # بعد از ۵ تلاش ناموفق
AXES_COOLOFF_TIME = 1           # ساعت، قفل می‌شود
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"], ["ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_CLIENT_IP_CALLABLE = "core.views.client_ip"  # IP واقعی پشت Nginx
# ورود دومرحله‌ای پنل مدیریت: روی سرور واقعی روشن و در حالت توسعه خاموش است
ADMIN_2FA_REQUIRED = env_bool("ADMIN_2FA_REQUIRED", not DEBUG)
# سقف کل پیامک در ۲۴ ساعت؛ جلوی خالی شدن شارژ پنل پیامک را می‌گیرد
SMS_DAILY_LIMIT = int(env("SMS_DAILY_LIMIT", "500"))

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "account"

# ورود کاربران با پیامک است؛ این اعتبارسنج‌ها برای رمز مدیران اعمال می‌شود
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "core" / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# امنیت نشست و کوکی‌ها و هدرها
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
# جلوگیری از نشت نشست در چند دامنه
SESSION_COOKIE_NAME = "jahizsara_session"
CSRF_COOKIE_NAME = "jahizsara_csrf"
ADMIN_SESSION_SECONDS = int(env("ADMIN_SESSION_SECONDS", str(60 * 60 * 2)))  # ورود مدیر ۲ ساعته
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 0 if DEBUG else 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 3 * 1024 * 1024

# مسیر پنل ادمین را قابل تغییر می‌کنیم تا از حملات خودکار کمتر دیده شود
ADMIN_URL = env("ADMIN_URL", "admin/")

# پیامک: console فقط در DEBUG مجاز است، در production از kavenegar استفاده کنید
SMS_BACKEND = env("SMS_BACKEND", "console" if DEBUG else "kavenegar")
KAVENEGAR_API_KEY = env("KAVENEGAR_API_KEY")
KAVENEGAR_TEMPLATE = env("KAVENEGAR_TEMPLATE", "otp")
KAVENEGAR_SENDER = env("KAVENEGAR_SENDER", "")

# درگاه پرداخت زیبال (API v1)
# روی سرور واقعی: ZIBAL_SANDBOX=0 و ZIBAL_MERCHANT=کد پذیرنده واقعی
# فقط برای تست محلی: ZIBAL_SANDBOX=1 (مرچنت تست zibal، بدون پول واقعی)
ZIBAL_MERCHANT = env("ZIBAL_MERCHANT", "")
ZIBAL_SANDBOX = env_bool("ZIBAL_SANDBOX", False)  # پیش‌فرض: واقعی (خاموش بودن سندباکس)

# بکاپ هفتگی
BACKUP_DIR = env("BACKUP_DIR", str(BASE_DIR / "backups"))
BACKUP_KEEP = int(env("BACKUP_KEEP", "12"))


# لاگ خطاها و رخدادهای امنیتی (بدون داده حساس)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "[{levelname}] {asctime} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "loggers": {
        "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "core": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}


# کش محلی برای منو، تنظیمات و rate limit (برای چند ورکر gunicorn در production می‌توان Redis گذاشت)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "jahizsara-cache",
        "TIMEOUT": 300,
        "OPTIONS": {"MAX_ENTRIES": 2000},
    }
}
