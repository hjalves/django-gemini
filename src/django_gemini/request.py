"""Reading Gemini requests in views.

Over Gemini, ``request.scope["gemini"]`` is the original Gemini scope from
asgi-gemini; these helpers read the useful parts of it and fall back to
something sensible over HTTP.
"""

from __future__ import annotations

import hashlib
import urllib.parse

from django.http import HttpRequest

#: Over HTTP, the input for a 10/11 prompt comes back in this query parameter.
INPUT_PARAM = "q"


def gemini_scope(request: HttpRequest) -> dict | None:
    """The Gemini scope of a request, or None if it came in over HTTP."""
    return getattr(request, "scope", {}).get("gemini")


def is_gemini(request: HttpRequest) -> bool:
    """True if the request came in over Gemini (through ``GeminiBridge``)."""
    return gemini_scope(request) is not None


def get_input(request: HttpRequest) -> str | None:
    """The user's answer to a 10/11 prompt (the URL's query, decoded), or None.

    Over HTTP it's the ``q`` parameter, which the HTML form for a prompt sends.
    """
    scope = gemini_scope(request)
    if scope is None:
        return request.GET.get(INPUT_PARAM) or None
    query = scope["query"]
    return urllib.parse.unquote(query) if query else None


def get_client_cert(request: HttpRequest) -> bytes | None:
    """The client's TLS certificate (DER bytes), if it sent one. None over HTTP."""
    scope = gemini_scope(request)
    return scope.get("client_cert") if scope else None


def cert_fingerprint(cert: bytes) -> str:
    """SHA-256 of a DER certificate, as lowercase hex."""
    return hashlib.sha256(cert).hexdigest()


def get_fingerprint(request: HttpRequest) -> str | None:
    """The fingerprint of the client's certificate, or None."""
    cert = get_client_cert(request)
    return cert_fingerprint(cert) if cert else None


def normalize_fingerprint(text: str) -> str:
    """Accept the forms people paste: ``SHA256:AB:CD:…``, uppercase, spaces."""
    text = text.strip().lower().removeprefix("sha256:").removeprefix("sha256 ")
    return "".join(c for c in text if c not in ": ")
