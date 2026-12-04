"""An "existing site": HTML views, the admin, sessions, with django-gemini added."""

SECRET_KEY = "tests"
DEBUG = False
ALLOWED_HOSTS = ["localhost", "testserver", "example.org"]
ROOT_URLCONF = "tests.urls"
USE_TZ = True

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django_gemini",
    "tests",
]

MIDDLEWARE = [
    "django_gemini.middleware.GeminiMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_gemini.auth.CertificateAuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django_gemini.middleware.GemtextToHtmlMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    },
    {
        "NAME": "gemtext",
        "BACKEND": "django_gemini.template.GemtextTemplates",
        "APP_DIRS": True,
    },
]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
LOGIN_URL = "/accounts/login/"
GEMINI_HIDDEN_PATHS = ["/admin/"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
