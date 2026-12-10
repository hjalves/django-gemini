"""Client certificates as logins."""

from __future__ import annotations

import datetime
import urllib.parse

from asgiref.sync import sync_to_async
from django.core.cache import cache
from django.http import HttpRequest
from django.shortcuts import redirect
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.functional import SimpleLazyObject

from . import conf
from .request import get_fingerprint, is_gemini
from .responses import GeminiResponse, certificate_response

#: How often last_used is updated.
TOUCH_INTERVAL = datetime.timedelta(minutes=5)


def get_certificate(fingerprint: str | None):
    """The ClientCertificate for a fingerprint, with its user, or None."""
    from .models import ClientCertificate

    if not fingerprint:
        return None
    certificate = (
        ClientCertificate.objects.select_related("user")
        .filter(fingerprint=fingerprint)
        .first()
    )
    if certificate is not None:
        now = timezone.now()
        if (
            certificate.last_used is None
            or now - certificate.last_used > TOUCH_INTERVAL
        ):
            ClientCertificate.objects.filter(pk=certificate.pk).update(last_used=now)
            certificate.last_used = now
    return certificate


def get_certificate_user(fingerprint: str | None):
    """The active user a certificate is linked to, or AnonymousUser."""
    certificate = get_certificate(fingerprint)
    if certificate is not None and certificate.user.is_active:
        return certificate.user
    from django.contrib.auth.models import AnonymousUser

    return AnonymousUser()


class CertificateAuthenticationMiddleware:
    """Over Gemini, ``request.user`` is the user the client certificate is linked to.

    Put it after Django's AuthenticationMiddleware, which it replaces for
    Gemini requests (they have no session cookie). HTTP requests are untouched.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest):
        if is_gemini(request):
            fingerprint = get_fingerprint(request)
            request.user = SimpleLazyObject(lambda: get_certificate_user(fingerprint))

            async def auser():
                return await sync_to_async(get_certificate_user)(fingerprint)

            request.auser = auser
        return self.get_response(request)


# -- Sending Gemini clients to the login ------------------------------------


def _next_key(fingerprint: str) -> str:
    return f"django_gemini:next:{fingerprint}"


def remember_next(fingerprint: str, next_url: str) -> None:
    cache.set(_next_key(fingerprint), next_url, conf.get("GEMINI_LOGIN_WINDOW"))


def pop_next(fingerprint: str) -> str | None:
    key = _next_key(fingerprint)
    value = cache.get(key)
    cache.delete(key)
    return value


def gemini_login_url(request: HttpRequest) -> str | None:
    """The path of the Gemini login (GEMINI_LOGIN_URL), or None if it isn't routed."""
    target = conf.get("GEMINI_LOGIN_URL")
    if not target:
        return None
    if "/" in target:
        return target
    try:
        return reverse(target, urlconf=getattr(request, "urlconf", None))
    except NoReverseMatch:
        return None


def login_redirect(request: HttpRequest, next_url: str | None = None):
    """Send a Gemini client to the login, to come back to next_url afterwards.

    Without a certificate it gets a 60 (it needs one to log in at all); if
    there's no Gemini login view, a 61.
    """
    fingerprint = get_fingerprint(request)
    if fingerprint is None:
        return certificate_response("Log in with a client certificate")
    login_url = gemini_login_url(request)
    if login_url is None:
        return GeminiResponse(61, "Login required")
    remember_next(fingerprint, next_url or request.get_full_path())
    return redirect(login_url)


def rewrite_login_redirect(request: HttpRequest, response):
    """If a response redirects to settings.LOGIN_URL (``@login_required`` and
    friends), send the Gemini client to the Gemini login instead."""
    from django.conf import settings
    from django.shortcuts import resolve_url

    if (
        response.status_code not in (301, 302, 303, 307, 308)
        or "Location" not in response
    ):
        return response
    try:
        login_path = urllib.parse.urlsplit(resolve_url(settings.LOGIN_URL)).path
    except NoReverseMatch:
        return response
    location = urllib.parse.urlsplit(response["Location"])
    if location.path != login_path or login_path == gemini_login_url(request):
        return response
    next_url = urllib.parse.parse_qs(location.query).get("next", [None])[0]
    return login_redirect(request, next_url)
