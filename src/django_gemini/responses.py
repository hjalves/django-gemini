"""Responses for Gemini views."""

from __future__ import annotations

import typing
import urllib.parse

from django.http import HttpRequest, HttpResponse
from django.template import engines
from django.template.loader import render_to_string

from .status import GEMTEXT, META_HEADER, STATUS_HEADER, clean_meta, http_status_for


class GeminiResponse(HttpResponse):
    """A response with an explicit Gemini status and meta.

    For 2x statuses, meta is the MIME type (default gemtext) and content is the
    body; for the others the content is dropped over Gemini. Over HTTP it has
    the closest HTTP status (and a Location for 3x), and
    ``GemtextToHtmlMiddleware`` turns prompts and certificate requests into
    HTML pages.
    """

    def __init__(
        self, status: int, meta: str = "", content: typing.Any = b"", **kwargs
    ):
        if not 10 <= status <= 69:
            raise ValueError(f"Not a Gemini status: {status}")
        if 20 <= status <= 29:
            kwargs.setdefault("content_type", meta or GEMTEXT)
        kwargs.setdefault("status", http_status_for(status))
        super().__init__(content, **kwargs)
        self.gemini_status = status
        self.gemini_meta = clean_meta(meta)
        self[STATUS_HEADER] = str(status)
        self[META_HEADER] = urllib.parse.quote(self.gemini_meta)
        if 30 <= status <= 39:
            self["Location"] = self.gemini_meta


def input_response(prompt: str, sensitive: bool = False) -> GeminiResponse:
    """Ask for a line of input (10, or 11 to hide it as it's typed).

    The answer comes back as the query of the same URL; read it with
    ``get_input(request)``.
    """
    return GeminiResponse(11 if sensitive else 10, prompt)


def certificate_response(
    message: str = "Client certificate required",
) -> GeminiResponse:
    """Ask the client for a certificate (60)."""
    return GeminiResponse(60, message)


def gemtext_response(text: str | list[str], status: int = 200) -> HttpResponse:
    """A gemtext body; a list is joined as lines."""
    if not isinstance(text, str):
        text = "\n".join(text) + "\n"
    return HttpResponse(text, content_type=GEMTEXT, status=status)


def gemtext_engine_alias() -> str:
    """The alias of the first ``GemtextTemplates`` engine in TEMPLATES."""
    from .template import GemtextTemplates

    for engine in engines.all():
        if isinstance(engine, GemtextTemplates):
            return engine.name
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "render_gemtext() needs a django_gemini.template.GemtextTemplates engine in TEMPLATES"
    )


def render_gemtext(
    request: HttpRequest | None, template: str, context=None, status: int = 200
) -> HttpResponse:
    """Render a .gmi template with the gemtext engine (no HTML escaping)."""
    text = render_to_string(template, context, request, using=gemtext_engine_alias())
    return HttpResponse(text, content_type=GEMTEXT, status=status)
