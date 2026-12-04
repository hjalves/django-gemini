from importlib import import_module

from django.conf import settings
from django.core import checks

GEMINI = "django_gemini.middleware.GeminiMiddleware"
CERT_AUTH = "django_gemini.auth.CertificateAuthenticationMiddleware"
DJANGO_AUTH = "django.contrib.auth.middleware.AuthenticationMiddleware"


@checks.register()
def check_settings(app_configs, **kwargs):
    errors = []
    middleware = list(settings.MIDDLEWARE)
    if GEMINI not in middleware:
        errors.append(
            checks.Warning(
                f"{GEMINI} isn't in MIDDLEWARE.",
                hint="Add it first: it hides GEMINI_HIDDEN_PATHS, routes GEMINI_URLCONF, "
                "converts HTML and sends login redirects to the Gemini login.",
                id="django_gemini.W001",
            )
        )
    else:
        # Middleware that must see every request (an access log) can come first,
        # but Django's own should run after it.
        before = [
            m for m in middleware[: middleware.index(GEMINI)] if m.startswith("django.")
        ]
        if before:
            errors.append(
                checks.Warning(
                    f"{GEMINI} comes after {before[0]}.",
                    hint="Put it before Django's middleware, which otherwise sees "
                    "Gemini requests for hidden paths, and responses before the "
                    "Gemini login redirect.",
                    id="django_gemini.W002",
                )
            )
    if (
        CERT_AUTH in middleware
        and DJANGO_AUTH in middleware
        and middleware.index(CERT_AUTH) < middleware.index(DJANGO_AUTH)
    ):
        errors.append(
            checks.Error(
                f"{CERT_AUTH} must come after {DJANGO_AUTH}.",
                hint="Otherwise AuthenticationMiddleware replaces the certificate's user.",
                id="django_gemini.E001",
            )
        )
    urlconf = getattr(settings, "GEMINI_URLCONF", None)
    if urlconf:
        try:
            import_module(urlconf)
        except ImportError as e:
            errors.append(
                checks.Error(
                    f"GEMINI_URLCONF {urlconf!r} can't be imported: {e}",
                    id="django_gemini.E002",
                )
            )
    return errors
