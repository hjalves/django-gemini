"""Middleware for serving one Django site over Gemini and HTTP.

``GeminiMiddleware`` (before Django's middleware) shapes Gemini requests and
responses; ``GemtextToHtmlMiddleware`` (last) lets web browsers read gemtext
views. ``CertificateAuthenticationMiddleware`` is in ``django_gemini.auth``.
"""

from __future__ import annotations

import urllib.parse

from django.http import HttpRequest, HttpResponse

from . import conf
from .auth import rewrite_login_redirect
from .convert import html_to_gemtext
from .html import from_gemini_status, gemtext_page
from .request import is_gemini
from .responses import GeminiResponse
from .status import GEMTEXT, META_HEADER, STATUS_HEADER


def _media_type(response) -> str:
    return response.get("Content-Type", "").split(";")[0].strip().lower()


class GeminiMiddleware:
    """For Gemini requests:

    * route them with GEMINI_URLCONF, if set;
    * answer 51 (not found) under GEMINI_HIDDEN_PATHS, before anything else runs;
    * send redirects to settings.LOGIN_URL to the Gemini login instead;
    * convert text/html responses to gemtext (GEMINI_CONVERT_HTML).

    HTTP requests are untouched. Put it before Django's middleware (only
    middleware that must see every request, like an access log, before it).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest):
        if not is_gemini(request):
            return self.get_response(request)

        prefixes = tuple(conf.get("GEMINI_HIDDEN_PATHS"))
        if prefixes:
            # "/admin" too, or the add-a-slash redirect would give it away.
            bare = {p.rstrip("/") for p in prefixes}
            if request.path.startswith(prefixes) or request.path in bare:
                return GeminiResponse(51, "Not found")

        urlconf = conf.get("GEMINI_URLCONF")
        if urlconf:
            request.urlconf = urlconf

        response = self.get_response(request)
        response = rewrite_login_redirect(request, response)
        if (
            conf.get("GEMINI_CONVERT_HTML")
            and _media_type(response) == "text/html"
            and 200 <= response.status_code <= 299
            and STATUS_HEADER not in response
            and not response.streaming
        ):
            response = self.convert(request, response)
        return response

    def convert(self, request: HttpRequest, response: HttpResponse) -> HttpResponse:
        document = response.content.decode(
            response.charset or "utf-8", errors="replace"
        )
        text = html_to_gemtext(
            document, base_url=request.path, host=request.get_host().partition(":")[0]
        )
        converted = HttpResponse(
            text, content_type=GEMTEXT, status=response.status_code
        )
        return converted


class GemtextToHtmlMiddleware:
    """For HTTP requests, turn Gemini views' responses into HTML pages.

    * text/gemini bodies become HTML pages (unless the client's Accept header
      asks for text/gemini);
    * ``GeminiResponse`` prompts (10/11) become forms that send the answer as
      ``?q=``, certificate requests (6x) a 403 page linking to the gemini://
      URL, and failures error pages.

    Pages use the ``django_gemini/*.html`` templates; override them to match
    your site. Put it last in MIDDLEWARE. Gemini requests are untouched.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest):
        response = self.get_response(request)
        if is_gemini(request) or response.streaming:
            return response

        if STATUS_HEADER in response:
            status = int(response[STATUS_HEADER])
            meta = urllib.parse.unquote(response.get(META_HEADER, ""))
            del response[STATUS_HEADER]
            if META_HEADER in response:
                del response[META_HEADER]
            if not 20 <= status <= 29:
                return from_gemini_status(request, status, meta)

        if _media_type(response) != "text/gemini":
            return response
        response.headers.setdefault("Vary", "Accept")
        if "text/gemini" in request.headers.get("Accept", ""):
            return response

        text = response.content.decode(response.charset or "utf-8", errors="replace")
        page = gemtext_page(request, text, status=response.status_code)
        page["Vary"] = "Accept"
        return page
