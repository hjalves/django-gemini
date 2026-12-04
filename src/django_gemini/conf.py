"""Settings, with their defaults."""

from django.conf import settings

DEFAULTS = {
    # URLconf for Gemini requests; None means ROOT_URLCONF, like HTTP.
    "GEMINI_URLCONF": None,
    # Path prefixes that are "not found" (51) over Gemini, e.g. ["/admin/"].
    "GEMINI_HIDDEN_PATHS": [],
    # Convert text/html responses to gemtext for Gemini clients.
    "GEMINI_CONVERT_HTML": True,
    # Where Gemini clients log in (a URL name or path); redirects to
    # settings.LOGIN_URL are sent here instead.
    "GEMINI_LOGIN_URL": "gemini:login",
    # Allow linking a certificate by username and password over Gemini.
    "GEMINI_PASSWORD_LOGIN": True,
    # Wrong passwords allowed per certificate in GEMINI_LOGIN_WINDOW seconds.
    "GEMINI_LOGIN_ATTEMPTS": 5,
    "GEMINI_LOGIN_WINDOW": 15 * 60,
}


def get(name):
    return getattr(settings, name, DEFAULTS[name])
