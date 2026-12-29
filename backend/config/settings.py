import sys

import os
from decimal import Decimal
from pathlib import Path
from dotenv import load_dotenv
from datetime import timedelta
from celery.schedules import crontab
from apps.plugin_manager.bootstrap import load_plugin_configuration
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR.parent / ".env"
# The repository root .env is the source of truth for the local development
# server.  Override inherited process values so a long-lived IDE or shell
# cannot keep stale payment credentials after the .env file is updated.
load_dotenv(ENV_FILE, override=True)



RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
# Email Configuration

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp-relay.brevo.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))

EMAIL_USE_TLS = True
EMAIL_USE_SSL = False

EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD")

DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    "Pulse <noreply@example.com>",
)

# Celery background tasks. Set CELERY_TASK_ALWAYS_EAGER=true to run tasks
# inline without Redis or a worker (local development only).
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "")
# Tests always run tasks inline so no broker is needed.
_RUNNING_TESTS = "test" in sys.argv[1:2]
CELERY_TASK_ALWAYS_EAGER = _RUNNING_TESTS or os.getenv("CELERY_TASK_ALWAYS_EAGER", "false").lower() == "true"
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_ACKS_LATE = True
# Celery beat: run with `celery -A config beat` alongside a worker.
CELERY_BEAT_SCHEDULE = {
    "hrms-auto-checkout-open-sessions": {
        "task": "pulse_plugin_hrms.tasks.auto_checkout_open_sessions",
        # Every 5 minutes, so an open session is closed soon after midnight.
        # The recorded check-out time is midnight itself, not the run time.
        "schedule": crontab(minute="*/5"),
    },
    "project-management-deadline-reminders": {
        "task": "pulse_plugin_project_management.tasks.send_deadline_reminders",
        # Every 30 minutes. Each task is reminded once per period in the
        # ledger, so repeated runs are harmless.
        "schedule": crontab(minute="*/30"),
    },
    "notifications-email-outbox-dispatch": {
        "task": "apps.notifications.tasks.dispatch_email_outbox",
        # Sends queued notification emails. Rows are durable, so a missed
        # kick is recovered on the next run.
        "schedule": crontab(minute="*"),
    },
    "assistant-purge-old-records": {
        "task": "apps.assistant.tasks.purge_assistant_records",
        "schedule": crontab(hour="3", minute="20"),
    },
}

# Pulse assistant. On for every company; one company is switched off in the admin
# ("Assistant company access"). Set PULSE_AI_ENABLED=false to stop it everywhere.
def _env_list(name):
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]


PULSE_AI_ENABLED = os.getenv("PULSE_AI_ENABLED", "true").lower() == "true"
# Actions such as sending invitations. Keep off until each action is approved.
PULSE_AI_WRITES = os.getenv("PULSE_AI_WRITES", "false").lower() == "true"
# Tool names ("pm.my_tasks"), prefixes ("pm") or plugin keys to switch off.
PULSE_AI_DISABLED_TOOLS = _env_list("PULSE_AI_DISABLED_TOOLS")
# "openai" or "anthropic". Empty means no question ever leaves Pulse.
PULSE_AI_PROVIDER = os.getenv("PULSE_AI_PROVIDER", "")
PULSE_AI_MODEL = os.getenv("PULSE_AI_MODEL", "")
PULSE_AI_API_KEY = os.getenv("PULSE_AI_API_KEY", "")
# US dollars per million tokens, and per company per month.
PULSE_AI_INPUT_PRICE = Decimal(os.getenv("PULSE_AI_INPUT_PRICE", "0.10"))
PULSE_AI_OUTPUT_PRICE = Decimal(os.getenv("PULSE_AI_OUTPUT_PRICE", "0.50"))
PULSE_AI_MONTHLY_BUDGET = Decimal(os.getenv("PULSE_AI_MONTHLY_BUDGET", "10"))

FRONTEND_URL = os.getenv(
    "FRONTEND_URL",
    "http://localhost:5173",
)


# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
# On by default for local development. The Docker image sets this to false.
DEBUG = os.getenv("DJANGO_DEBUG", "true").lower() == "true"

ALLOWED_HOSTS = os.getenv(
    "ALLOWED_HOSTS",
    "localhost,127.0.0.1",
).split(",")



REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}



# Discover plugins before Django initializes its app registry.
(
    PLUGIN_DJANGO_APPS,
    PULSE_PLUGIN_REGISTRY,
    PULSE_PLUGIN_DISCOVERY_ERRORS,
) = load_plugin_configuration()

# Application definition
CORE_INSTALLED_APPS = [
    # Daphne first, so runserver serves HTTP and WebSockets (ASGI).
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Third-party apps
    "rest_framework",
    "corsheaders",
    "channels",
    "rest_framework_simplejwt.token_blacklist",

    # Pulse Core applications
    "apps.common.apps.CommonConfig",
    "apps.assistant.apps.AssistantConfig",
    "apps.accounts.apps.AccountsConfig",
    "apps.companies.apps.CompaniesConfig",
    "apps.memberships.apps.MembershipsConfig",
    "apps.invitations.apps.InvitationsConfig",
    "apps.company_modules.apps.CompanyModulesConfig",
    "apps.plugin_manager.apps.PluginManagerConfig",
    "apps.authorization.apps.AuthorizationConfig",
    "apps.platform_admin.apps.PlatformAdminConfig",
    "apps.billing.apps.BillingConfig",
    "apps.notifications.apps.NotificationsConfig",
]


# Plugin applications are included before Django initialization.
if len(CORE_INSTALLED_APPS + PLUGIN_DJANGO_APPS) != len(
    set(CORE_INSTALLED_APPS + PLUGIN_DJANGO_APPS)
):
    raise ImproperlyConfigured(
        "A Pulse plugin declares a duplicate installed Django application."
    )


INSTALLED_APPS = CORE_INSTALLED_APPS + PLUGIN_DJANGO_APPS


MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    "corsheaders.middleware.CorsMiddleware",
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

if not DEBUG:
    # Serves the collected admin assets. Must come right after SecurityMiddleware.
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")




# Production trusts only the public frontend address.
TRUSTED_FRONTEND_ORIGINS = (
    ["http://localhost:5173", "http://127.0.0.1:5173"]
    if DEBUG
    else [FRONTEND_URL.rstrip("/")]
)

# CORS configuration
CORS_ALLOWED_ORIGINS = TRUSTED_FRONTEND_ORIGINS


CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = TRUSTED_FRONTEND_ORIGINS

# Cookies are HTTPS-only in production.
REFRESH_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

if not DEBUG:
    # HTTPS ends at the reverse proxy, which reports the original scheme.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

REFRESH_COOKIE_HTTP_ONLY = True
REFRESH_COOKIE_SAMESITE = "Lax"
REFRESH_COOKIE_NAME = "pulse_refresh"
REFRESH_COOKIE_PATH = "/api/accounts/"

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = "config.asgi.application"

# Real-time notifications. Redis carries pushes between web, Daphne and
# Celery processes. Tests use the in-memory layer, so no Redis is needed.
CHANNEL_LAYERS = {
    "default": (
        {"BACKEND": "channels.layers.InMemoryChannelLayer"}
        if _RUNNING_TESTS
        else {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {
                "hosts": [{
                    "address": os.getenv("CHANNEL_REDIS_URL", "redis://localhost:6379/1"),
                    # Fail fast if Redis is down: clients fall back to polling.
                    "socket_connect_timeout": 1,
                    # Must exceed the 5 seconds Channels waits for a message,
                    # or idle WebSockets are dropped and reconnect in a loop.
                    "socket_timeout": 10,
                }],
            },
        }
    ),
}


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME"),
        "USER": os.getenv("DB_USER"),
        "PASSWORD": os.getenv("DB_PASSWORD"),
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT", "5432"),
    }
}

# Project Management evidence is private and stored outside MEDIA_ROOT. The
# application does not expose this path through its public media route.
_private_storage_base = Path(
    os.getenv("LOCALAPPDATA", str(Path.home() / ".local" / "share"))
)
PROJECT_MANAGEMENT_PRIVATE_STORAGE_ROOT = Path(
    os.getenv(
        "PULSE_PM_PRIVATE_STORAGE_ROOT",
        str(_private_storage_base / "Pulse" / "private-evidence"),
    )
)
# Days before a due date when an upcoming-deadline reminder is sent. Overdue
# reminders are sent once per company-local day until the task is finished.
PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS = max(
    0, int(os.getenv("PULSE_PM_REMINDER_LEAD_DAYS", "1")),
)
PROJECT_MANAGEMENT_UPLOAD_MAX_IMAGE_BYTES = 25 * 1024 * 1024
PROJECT_MANAGEMENT_UPLOAD_MAX_DOCUMENT_BYTES = 25 * 1024 * 1024
PROJECT_MANAGEMENT_UPLOAD_MAX_VIDEO_BYTES = 100 * 1024 * 1024
PROJECT_MANAGEMENT_UPLOAD_MAX_ATTACHMENTS = 10
PROJECT_MANAGEMENT_UPLOAD_MAX_SUBMISSION_BYTES = int(
    os.getenv("PULSE_PM_MAX_SUBMISSION_BYTES", str(150 * 1024 * 1024))
)


# Durable email outbox. Retry delays grow from the base up to the cap.
NOTIFICATION_EMAIL_MAX_ATTEMPTS = max(1, int(os.getenv("PULSE_EMAIL_MAX_ATTEMPTS", "5")))
NOTIFICATION_EMAIL_LEASE_SECONDS = int(os.getenv("PULSE_EMAIL_LEASE_SECONDS", "300"))
NOTIFICATION_EMAIL_RETRY_BASE_SECONDS = int(os.getenv("PULSE_EMAIL_RETRY_BASE_SECONDS", "60"))
NOTIFICATION_EMAIL_RETRY_MAX_SECONDS = int(os.getenv("PULSE_EMAIL_RETRY_MAX_SECONDS", "3600"))
NOTIFICATION_EMAIL_BATCH_SIZE = int(os.getenv("PULSE_EMAIL_BATCH_SIZE", "100"))


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / "staticfiles"

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = "accounts.User"
