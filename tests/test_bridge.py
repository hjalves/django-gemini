"""Gemini requests through the bridge into an existing Django site."""

from django.test import override_settings

from django_gemini.status import clean_meta, http_status_for, to_gemini_status


async def test_html_page_is_converted(gemini):
    status, meta, body = await gemini("/", netloc="example.org")
    assert (status, meta) == (20, "text/gemini; charset=utf-8")
    assert body.startswith("=> / Home\n=> /about/ About\n\n# Hello <World>\n")
    assert "alert" not in body and "body{}" not in body


async def test_gemtext_view(gemini):
    status, meta, body = await gemini("/guestbook/")
    assert status == 20 and meta.startswith("text/gemini")
    assert body.splitlines() == [
        "# Guestbook",
        "",
        "first => evil link",
        "",
        " # not a heading",
        "",
    ]


async def test_input(gemini):
    assert (await gemini("/sign/"))[:2] == (10, "Your message")
    status, _, body = await gemini("/sign/", query="hi%20there")
    assert status == 20 and body == "You said: hi there\n"


async def test_async_view(gemini):
    status, _, body = await gemini("/async/")
    assert status == 20 and "gemini: True" in body


async def test_statuses(gemini):
    assert (await gemini("/nope/"))[:2] == (51, "Not found")
    assert (await gemini("/gone/"))[:2] == (52, "Gone")
    assert (await gemini("/crash/"))[:2] == (42, "Internal server error")
    assert (await gemini("/about"))[:2] == (31, "/about/")  # APPEND_SLASH
    assert (await gemini("/", netloc="evil.example"))[0] == 59  # ALLOWED_HOSTS


async def test_hidden_paths(gemini):
    assert (await gemini("/admin/"))[:2] == (51, "Not found")
    assert (await gemini("/admin"))[:2] == (51, "Not found")
    assert (await gemini("/admin/login/"))[:2] == (51, "Not found")


async def test_scheme_and_secure(gemini):
    with override_settings(SECURE_SSL_REDIRECT=True):
        status, _, body = await gemini("/abs/")
    assert status == 20
    assert body.splitlines() == ["gemini://localhost/x/", "True"]


@override_settings(GEMINI_URLCONF="tests.gemini_urls")
async def test_gemini_urlconf(gemini):
    assert (await gemini("/"))[2] == "# Gemini home\n"
    assert (await gemini("/guestbook/"))[0] == 20
    assert (await gemini("/about/"))[0] == 51


@override_settings(GEMINI_CONVERT_HTML=False)
async def test_html_not_converted(gemini):
    status, meta, body = await gemini("/about/")
    assert status == 20 and meta.startswith("text/html")


def test_http_still_works(client, settings):
    settings.SECURE_SSL_REDIRECT = True
    assert client.get("/about/").status_code == 301  # to https://
    assert client.get("/about/", secure=True).content.startswith(b"<title>About us")


def test_status_mapping():
    assert to_gemini_status(200, {"content-type": "text/plain"}) == (20, "text/plain")
    assert to_gemini_status(302, {"location": "/x"}) == (30, "/x")
    assert to_gemini_status(308, {"location": "/x"}) == (31, "/x")
    assert to_gemini_status(304, {}) == (40, "Temporary failure")
    assert to_gemini_status(403, {}) == (61, "Not authorised")
    assert to_gemini_status(429, {"retry-after": "5"}) == (44, "5")
    assert to_gemini_status(418, {}) == (50, "Permanent failure")
    assert to_gemini_status(
        200, {"x-gemini-status": "10", "x-gemini-meta": "a%20b"}
    ) == (10, "a b")
    assert (
        http_status_for(60) == 403
        and http_status_for(51) == 404
        and http_status_for(31) == 301
    )


def test_clean_meta():
    assert clean_meta("a\r\nb") == "a b"
    assert len(clean_meta("é" * 1000).encode()) <= 1024
