from django.test import override_settings

from django_gemini.checks import check_settings


def ids(**settings):
    with override_settings(**settings):
        return [e.id for e in check_settings(None)]


def test_clean():
    assert ids() == []


def test_missing_and_misplaced():
    assert ids(MIDDLEWARE=[]) == ["django_gemini.W001"]
    gemini = "django_gemini.middleware.GeminiMiddleware"
    assert ids(MIDDLEWARE=["myapp.AccessLog", gemini]) == []
    assert ids(MIDDLEWARE=["django.middleware.common.CommonMiddleware", gemini]) == [
        "django_gemini.W002"
    ]
    assert "django_gemini.E001" in ids(
        MIDDLEWARE=[
            "django_gemini.middleware.GeminiMiddleware",
            "django_gemini.auth.CertificateAuthenticationMiddleware",
            "django.contrib.auth.middleware.AuthenticationMiddleware",
        ]
    )
    assert ids(GEMINI_URLCONF="nope.urls") == ["django_gemini.E002"]
