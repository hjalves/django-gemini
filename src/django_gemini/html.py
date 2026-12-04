"""Gemtext to HTML, for serving Gemini views to web browsers.

Pages are rendered with the templates in ``django_gemini/`` (``page.html``,
``input.html``, ``certificate.html``, ``error.html``, all extending
``django_gemini/base.html``). Override them in your project's templates to
give these pages your site's look; the fragment is in ``{{ content }}``.
"""

from __future__ import annotations

import html
import urllib.parse

from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from .request import INPUT_PARAM
from .status import http_status_for

#: Link schemes kept as links in HTML; others (javascript:, data:) become text.
SAFE_SCHEMES = {
    "",
    "gemini",
    "http",
    "https",
    "gopher",
    "mailto",
    "finger",
    "spartan",
    "titan",
}


def _link(line: str) -> str:
    url, _, label = line[2:].strip().partition(" ")
    url = url.strip()
    label = label.strip() or url
    scheme = urllib.parse.urlsplit(url).scheme.lower()
    if scheme not in SAFE_SCHEMES:
        return f'<p class="link">{html.escape(label)}</p>'
    return f'<p class="link"><a href="{html.escape(url)}">{html.escape(label)}</a></p>'


def gemtext_to_html(text: str) -> tuple[str, str]:
    """Convert gemtext to an HTML fragment. Returns (title, fragment).

    The title is the first heading, or "". Everything is escaped, so the
    gemtext can't add markup.
    """
    out: list[str] = []
    title = ""
    in_pre = False
    in_list = False

    for line in text.splitlines():
        if line.startswith("```"):
            if in_list:
                out.append("</ul>")
                in_list = False
            if in_pre:
                out.append("</pre>")
            else:
                alt = line[3:].strip()
                label = f' aria-label="{html.escape(alt)}"' if alt else ""
                out.append(f"<pre{label}>")
            in_pre = not in_pre
            continue
        if in_pre:
            out.append(html.escape(line))
            continue

        if line.startswith("* "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{html.escape(line[2:].strip())}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False

        if line.startswith("=>"):
            out.append(_link(line))
        elif line.startswith("#"):
            level = min(len(line) - len(line.lstrip("#")), 3)
            content = line[level:].strip()
            title = title or content
            out.append(f"<h{level}>{html.escape(content)}</h{level}>")
        elif line.startswith(">"):
            out.append(f"<blockquote>{html.escape(line[1:].strip())}</blockquote>")
        elif line.strip():
            out.append(f"<p>{html.escape(line)}</p>")

    if in_pre:
        out.append("</pre>")
    if in_list:
        out.append("</ul>")
    return title, "\n".join(out)


def html_page(
    request: HttpRequest, template: str, context: dict, status: int = 200
) -> HttpResponse:
    page = render_to_string(f"django_gemini/{template}", context, request)
    return HttpResponse(page, status=status, content_type="text/html; charset=utf-8")


def gemtext_page(request: HttpRequest, text: str, status: int = 200) -> HttpResponse:
    title, fragment = gemtext_to_html(text)
    return html_page(
        request,
        "page.html",
        {"title": title or request.get_host(), "content": mark_safe(fragment)},
        status,
    )


def gemini_url(request: HttpRequest) -> str:
    """The gemini:// URL of the page an HTTP request is for."""
    host = request.get_host()
    if host.startswith("["):
        host = host[: host.index("]") + 1]
    else:
        host = host.partition(":")[0]
    return f"gemini://{host}{request.get_full_path()}"


def from_gemini_status(request: HttpRequest, status: int, meta: str) -> HttpResponse:
    """The HTTP version of a non-2x ``GeminiResponse``."""
    if status in (10, 11):
        return html_page(
            request,
            "input.html",
            {
                "title": meta,
                "prompt": meta,
                "sensitive": status == 11,
                "action": request.path,
                "param": INPUT_PARAM,
            },
        )
    if 30 <= status <= 39:
        return HttpResponseRedirect(meta, status=301 if status == 31 else 302)
    if 60 <= status <= 69:
        message = meta or "Client certificate required"
        return html_page(
            request,
            "certificate.html",
            {"title": message, "message": message, "gemini_url": gemini_url(request)},
            status=403,
        )
    message = meta or "Error"
    return html_page(
        request,
        "error.html",
        {"title": message, "message": message, "gemini_status": status},
        status=http_status_for(status),
    )
