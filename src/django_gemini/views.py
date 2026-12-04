"""Logging in over Gemini by linking a client certificate to a user.

Include them in your Gemini URLconf::

    path("account/", include("django_gemini.urls")),

``account/`` shows who you are; ``account/login/`` asks for a username (10)
and a password (11), then links the certificate, so the password is needed
once per certificate; ``account/logout/`` unlinks it.

The password travels in the request's URL (Gemini has no request body), so
it can end up in access logs. Set GEMINI_PASSWORD_LOGIN = False to only link
certificates in the admin.
"""

from __future__ import annotations

from django.contrib.auth import authenticate
from django.core.cache import cache
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.http import url_has_allowed_host_and_scheme

from . import conf
from .auth import get_certificate, pop_next
from .decorators import gemini_only
from .gemtext import link, one_line, text_line
from .models import ClientCertificate
from .request import get_fingerprint, get_input
from .responses import (
    GeminiResponse,
    certificate_response,
    gemtext_response,
    input_response,
)


def _fingerprint_or_60(request):
    fingerprint = get_fingerprint(request)
    if fingerprint is None:
        return certificate_response("Log in with a client certificate"), None
    return None, fingerprint


def _after_login(request, fingerprint):
    next_url = pop_next(fingerprint)
    if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}):
        return redirect(next_url)
    return redirect("gemini:account")


def _logout_token(fingerprint):
    return salted_hmac(
        "django_gemini.logout", fingerprint, algorithm="sha256"
    ).hexdigest()[:32]


@gemini_only
def account(request):
    denied, fingerprint = _fingerprint_or_60(request)
    if denied:
        return denied
    certificate = get_certificate(fingerprint)
    lines = ["# Account", "", f"Certificate: {fingerprint}"]
    if certificate is not None and certificate.user.is_active:
        lines += [
            f"Logged in as {one_line(certificate.user.get_username())}.",
            "",
            link(reverse("gemini:logout"), "Log out"),
        ]
    else:
        lines += ["Not logged in.", ""]
        if conf.get("GEMINI_PASSWORD_LOGIN"):
            lines.append(link(reverse("gemini:login"), "Log in"))
        else:
            lines.append(
                text_line("Ask an administrator to link this certificate to your user.")
            )
    return gemtext_response(lines)


@gemini_only
def login(request, username=None):
    denied, fingerprint = _fingerprint_or_60(request)
    if denied:
        return denied
    if not conf.get("GEMINI_PASSWORD_LOGIN"):
        raise Http404("Password login is off")
    certificate = get_certificate(fingerprint)
    if certificate is not None and certificate.user.is_active:
        return _after_login(request, fingerprint)

    text = get_input(request)
    if username is None:
        if not text:
            return input_response("Log in: username")
        return redirect("gemini:login_password", username=text.strip())

    failures_key = f"django_gemini:login-failures:{fingerprint}"
    window = conf.get("GEMINI_LOGIN_WINDOW")
    if cache.get(failures_key, 0) >= conf.get("GEMINI_LOGIN_ATTEMPTS"):
        return GeminiResponse(44, str(window))
    if not text:
        return input_response(f"Password for {one_line(username, 100)}", sensitive=True)
    user = authenticate(request, username=username, password=text)
    if user is None or not user.is_active:
        cache.add(failures_key, 0, window)
        try:
            cache.incr(failures_key)
        except ValueError:  # expired meanwhile
            cache.set(failures_key, 1, window)
        return redirect("gemini:login_failed")
    if certificate is not None:  # linked to a user who is no longer active
        certificate.delete()
    try:
        ClientCertificate.objects.create(
            user=user, fingerprint=fingerprint, label="Linked by logging in over Gemini"
        )
    except IntegrityError:
        pass  # linked meanwhile
    cache.delete(failures_key)
    return _after_login(request, fingerprint)


@gemini_only
def login_failed(request):
    return gemtext_response(
        [
            "# Login failed",
            "",
            "Wrong username or password.",
            "",
            link(reverse("gemini:login"), "Try again"),
        ]
    )


@gemini_only
def logout(request, token=None):
    denied, fingerprint = _fingerprint_or_60(request)
    if denied:
        return denied
    if token is None:
        if not ClientCertificate.objects.filter(fingerprint=fingerprint).exists():
            return redirect("gemini:account")
        return gemtext_response(
            [
                "# Log out?",
                "",
                "This certificate will be unlinked from your user; logging in again "
                "will need your password.",
                "",
                link(
                    reverse("gemini:logout_confirm", args=[_logout_token(fingerprint)]),
                    "Yes, log out",
                ),
                link(reverse("gemini:account"), "No, go back"),
            ]
        )
    # The token keeps a link someone else made from logging you out.
    if not constant_time_compare(token, _logout_token(fingerprint)):
        return GeminiResponse(59, "Bad logout link")
    ClientCertificate.objects.filter(fingerprint=fingerprint).delete()
    return gemtext_response(
        [
            "# Logged out",
            "",
            "This certificate is no longer linked to a user.",
            "",
            link(reverse("gemini:account"), "Account"),
        ]
    )
