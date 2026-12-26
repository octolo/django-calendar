"""Django settings for tests."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "django-insecure-test-key-only-for-testing"
DEBUG = True
ALLOWED_HOSTS: list[str] = ["*"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_boosted",
    "virtualqueryset",
    "django_providerkit",
    "django_calendar",
    "tests.meetings",
    "tests.tasks",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_boosted.middleware.CurrentUserMiddleware",
]

ROOT_URLCONF = "tests.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "/admin/login/"

DJANGO_CALENDAR = {
    "ENCRYPTION_KEY": "H-roFX3Dfbpg56_lUzb_aF_52eHSEaCZWtedx5qHw7M=",
    "PUBLIC_CONNECTORS": [
        {
            "provider": "global/holidays",
            "slug": "holidays-fr",
            "label": "Jours fériés",
            "config": {"COUNTRY": "FR"},
        }
    ],
    "PLATFORM_EVENT_PROCESSORS": [
        {
            "id": "platform",
            "label": "Platform",
            "processor": "tests.platform.platform_events",
        }
    ],
    "PLATFORM_EVENT_FIELDS": {
        "id": "calendar_id",
        "title": "title",
        "start": "start",
        "end": "end",
        "all_day": "all_day",
        "description": "description",
        "location": "location",
    },
}

PROVIDERKIT_PROVIDERS_CONFIG = {
    "google_calendar": {"CLIENT_ID": "google-id", "CLIENT_SECRET": "google-secret"},
    "microsoft_outlook": {"CLIENT_ID": "ms-id", "CLIENT_SECRET": "ms-secret"},
}
