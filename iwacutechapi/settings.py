from pathlib import Path
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

try:
    from decouple import config
except ImportError:

    def config(key, default=None, cast=None):
        import os

        value = os.environ.get(key, default)
        if cast and value is not None:
            return cast(value)
        return value


BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config("SECRET_KEY", default="replace_me")
DEBUG = config("DEBUG", default=False, cast=bool)

ALLOWED_HOSTS = config(
    "ALLOWED_HOSTS", default="umuhoratech.btcshule.com,192.168.43.117"
).split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "accounts",
    "wallet",
    "transactions",
    "core",
    "chatbot",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "iwacutechapi.urls"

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
            ],
        },
    },
]

WSGI_APPLICATION = "iwacutechapi.wsgi.application"

# --- Database MySQL ---
# DATABASES = {
#     "default": {
#         "ENGINE": "django.db.backends.mysql",
#         "NAME": config(
#             "DB_NAME", default="btcshulevgfhnehg_btcshulevgfhnehg_iwacutechadb"
#         ),
#         "USER": config("DB_USER", default="btcshulevgfhnehg_iwacutechuser"),
#         "PASSWORD": config("DB_PASSWORD", default="JubuIsMyRealLifeIn+257"),
#         "HOST": config("DB_HOST", default="localhost"),
#         "PORT": config("DB_PORT", default="3306"),
#         "OPTIONS": {
#             "charset": "utf8mb4",
#         },
#     }
# }


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
CORS_ALLOW_ALL_ORIGINS = DEBUG

# Blockchain
BLOCKCHAIN_NETWORK = config("BLOCKCHAIN_NETWORK", default="testnet")
BTC_TESTNET_URL = "https://blockstream.info/testnet/api/"
BTC_MAINNET_URL = "https://blockstream.info/api/"

# Email
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = config("EMAIL_HOST", default="send.one.com")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_USE_TLS = True
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="interserver@kit-hub.com")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="kithub")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="interserver@kit-hub.com")
ADMIN_EMAIL = config("ADMIN_EMAIL", default="jubuniyoko257@gmail.com")
EMAIL_TIMEOUT = 30
# ============================================
# Redis Local WSL Configuration
# ============================================
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")  # IP de WSL
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))  # Port Redis par défaut
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")  # Laisser vide si pas de mot de passe

# URL de connexion Redis pour Celery
if REDIS_PASSWORD:
    REDIS_URL = f"redis://:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}/0"
else:
    REDIS_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/0"

# ============================================
# Celery Configuration (Synchronisation Blockchain)
# ============================================
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "Africa/Bujumbura"
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# Sur Windows (si applicable)
CELERY_WORKER_POOL = "solo"

# ============================================
# Celery Beat Schedule - Tâches périodiques
# ============================================
CELERY_BEAT_SCHEDULE = {
    # Synchroniser tous les wallets BTC/ETH toutes les 5 minutes
    "sync-all-blockchain-balances": {
        "task": "core.tasks.sync_all_blockchain_balances",
        "schedule": 300.0,  # toutes les 5 minutes
    },
    # Vérifier les transactions en attente chaque minute
    "check-pending-transactions": {
        "task": "core.tasks.check_pending_transactions",
        "schedule": 60.0,  # chaque minute
    },
}


# API Keys (via .env)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
