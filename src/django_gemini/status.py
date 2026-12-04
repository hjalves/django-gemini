"""Mapping between HTTP and Gemini statuses."""

from __future__ import annotations

import urllib.parse

STATUS_HEADER = "X-Gemini-Status"
META_HEADER = "X-Gemini-Meta"  # percent-encoded UTF-8, since headers are latin-1
GEMTEXT = "text/gemini; charset=utf-8"

#: The spec limits the meta to 1024 bytes.
MAX_META = 1024

_HTTP_TO_GEMINI = {
    400: (59, "Bad request"),
    401: (60, "Client certificate required"),
    403: (61, "Not authorised"),
    404: (51, "Not found"),
    405: (59, "Method not allowed"),
    410: (52, "Gone"),
    421: (53, "Proxy request refused"),
    500: (42, "Internal server error"),
    502: (43, "Bad gateway"),
    503: (41, "Server unavailable"),
}

_GEMINI_TO_HTTP = {
    10: 200,
    11: 200,
    20: 200,
    30: 302,
    31: 301,
    40: 503,
    41: 503,
    42: 500,
    43: 502,
    44: 429,
    50: 400,
    51: 404,
    52: 410,
    53: 421,
    59: 400,
    60: 403,
    61: 403,
    62: 403,
}


def clean_meta(meta: str) -> str:
    """One line, at most MAX_META bytes of UTF-8."""
    meta = " ".join(meta.splitlines()).strip()
    encoded = meta.encode("utf-8")
    if len(encoded) > MAX_META:
        meta = encoded[:MAX_META].decode("utf-8", errors="ignore")
    return meta


def http_status_for(gemini_status: int) -> int:
    """The closest HTTP status to a Gemini one."""
    if gemini_status in _GEMINI_TO_HTTP:
        return _GEMINI_TO_HTTP[gemini_status]
    first = gemini_status // 10
    return {1: 200, 2: 200, 3: 302, 4: 503, 5: 400, 6: 403}.get(first, 500)


def to_gemini_status(http_status: int, headers: dict[str, str]) -> tuple[int, str]:
    """Map a Django response's status and (lowercase) headers to (status, meta).

    An explicit ``X-Gemini-Status`` (from ``GeminiResponse``) wins; otherwise
    2xx becomes 20 with the Content-Type, redirects become 30/31, and errors
    the closest 4x/5x/6x status.
    """
    if STATUS_HEADER.lower() in headers:
        status = int(headers[STATUS_HEADER.lower()])
        meta = urllib.parse.unquote(headers.get(META_HEADER.lower(), ""))
        if 20 <= status <= 29 and not meta:
            meta = headers.get("content-type", GEMTEXT)
        return status, clean_meta(meta)

    if 200 <= http_status <= 299:
        return 20, clean_meta(headers.get("content-type", "application/octet-stream"))
    if 300 <= http_status <= 399 and "location" in headers:
        status = 31 if http_status in (301, 308) else 30
        return status, clean_meta(headers["location"])
    if http_status == 429:
        return 44, headers.get("retry-after", "60")
    if http_status in _HTTP_TO_GEMINI:
        return _HTTP_TO_GEMINI[http_status]
    if 400 <= http_status <= 499:
        return 50, "Permanent failure"
    return 40, "Temporary failure"
