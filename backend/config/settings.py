from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    SMS_BACKEND=(str, "accounts.sms.ConsoleSmsBackend"),
    WHATSAPP_BACKEND=(str, "viewings.messaging.ConsoleWhatsAppBackend"),
    MOBILE_MONEY_BACKEND=(str, "deposits.gateway.ConsoleMobileMoneyBackend"),
    BANK_TRANSFER_BACKEND=(str, "deals.bank.ConsoleBankTransferBackend"),
    PAYOUT_BACKEND=(str, "deals.payouts.ConsolePayoutBackend"),
    IDENTITY_BACKEND=(str, "deals.identity.ConsoleIdentityBackend"),
    BILL_PAY_BACKEND=(str, "bills.provider.ConsoleBillPayBackend"),
    LENDER_BACKEND=(str, "financing.lender.ConsoleLenderBackend"),
)
environ.Env.read_env(BASE_DIR.parent / ".env", overwrite=False)

SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-insecure-secret-key-not-for-production-use")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "django_filters",
    "accounts",
    "listings",
    "scouting",
    "viewings",
    "deposits",
    "deals",
    "signs",
    "rent",
    "bills",
    "moving",
    "financing",
    "staff",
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

ROOT_URLCONF = "config.urls"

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

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": env.db("DATABASE_URL", default="postgis://dalali:dalali@localhost:5432/dalali"),
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("sw", "Kiswahili")]
TIME_ZONE = "Africa/Dar_es_Salaam"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# Consent slips etc. — never served under MEDIA_URL (Constitution II, research R4).
PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "config.exceptions.api_exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "USER_ID_FIELD": "id",
}

# Staff web (Phase 8): staff-scoped JWTs (staff.tokens) with their own short lifetimes.
STAFF_ACCESS_TOKEN_LIFETIME = timedelta(minutes=env.int("STAFF_ACCESS_MINUTES", 15))
STAFF_REFRESH_TOKEN_LIFETIME = timedelta(hours=env.int("STAFF_REFRESH_HOURS", 12))

SMS_BACKEND = env("SMS_BACKEND")
# Viewing alerts (Phase 3): WhatsApp channel of the messaging gateway (viewings.messaging).
WHATSAPP_BACKEND = env("WHATSAPP_BACKEND")
# Commitment deposit (Phase 4): mobile-money gateway (deposits.gateway) and the shared secret
# that signs provider callbacks (POST /api/v1/payments/callback/).
MOBILE_MONEY_BACKEND = env("MOBILE_MONEY_BACKEND")
PAYMENT_CALLBACK_SECRET = env("PAYMENT_CALLBACK_SECRET", default="dev-secret")
# Deal closing (Phase 5): bank-transfer collection, landlord payouts and NIDA identity checks
# (deals.bank / deals.payouts / deals.identity), the platform account shown for bank transfers,
# and the public base URL used in lease links.
BANK_TRANSFER_BACKEND = env("BANK_TRANSFER_BACKEND")
PAYOUT_BACKEND = env("PAYOUT_BACKEND")
IDENTITY_BACKEND = env("IDENTITY_BACKEND")
PLATFORM_BANK_NAME = env("PLATFORM_BANK_NAME", default="CRDB Bank")
PLATFORM_BANK_ACCOUNT_NAME = env("PLATFORM_BANK_ACCOUNT_NAME", default="Digital Dalali Ltd")
PLATFORM_BANK_ACCOUNT_NUMBER = env("PLATFORM_BANK_ACCOUNT_NUMBER", default="0150000000000")
PUBLIC_BASE_URL = env("PUBLIC_BASE_URL", default="http://localhost:8000")
# QR gate signs (Phase 6): the "Get the app" link on the public sign page, and the Android app
# identity published at /.well-known/assetlinks.json so sign links open the app (App Links).
PLAY_STORE_URL = env(
    "PLAY_STORE_URL", default="https://play.google.com/store/apps/details?id=tz.dalali.dalali"
)
ANDROID_APP_PACKAGE = env("ANDROID_APP_PACKAGE", default="")
ANDROID_CERT_SHA256 = env.list("ANDROID_CERT_SHA256", default=[])
# Add-on services (Phase 7): LUKU/DAWASA bill-pay provider (bills.provider), the partner lender
# (financing.lender) and the secret that signs lender decisions (POST /api/v1/financing/callback/).
BILL_PAY_BACKEND = env("BILL_PAY_BACKEND")
LENDER_BACKEND = env("LENDER_BACKEND")
LENDER_CALLBACK_SECRET = env("LENDER_CALLBACK_SECRET", default="dev-lender-secret")

OTP_TTL_SECONDS = 300
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_SECONDS = 60
OTP_MAX_PER_HOUR = 5

# Scout Mode (Phase 2)
SCOUT_MATCH_RADIUS_M = 150
LANDLORD_REQUESTS_PER_DAY = 5
SCOUT_MAX_VIDEOS = 2
SCOUT_MAX_PHOTOS = 10
CONSENT_TEXT_VERSION = "v1"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"dalali": {"handlers": ["console"], "level": "INFO"}},
}
