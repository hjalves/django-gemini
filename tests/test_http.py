"""Gemini views served to web browsers."""

from django.test import override_settings


def test_gemtext_becomes_html(client):
    response = client.get("/guestbook/")
    assert response["Content-Type"] == "text/html; charset=utf-8"
    html = response.content.decode()
    assert "<title>Guestbook</title>" in html and "<h1>Guestbook</h1>" in html
    assert "<p>first =&gt; evil link</p>" in html
    assert response["Vary"] == "Accept"


def test_accept_gemtext(client):
    response = client.get("/guestbook/", HTTP_ACCEPT="text/gemini")
    assert response["Content-Type"].startswith("text/gemini")


def test_input_form(client):
    response = client.get("/sign/")
    html = response.content.decode()
    assert response.status_code == 200
    assert '<input type="text" name="q"' in html and "<h1>Your message</h1>" in html
    assert client.get("/sign/", {"q": "hello"}).content.count(b"You said: hello") == 1


def test_certificate_page(client):
    response = client.get("/secret/")
    assert response.status_code == 403
    assert b'href="gemini://testserver/secret/"' in response.content


def test_gemini_only_is_404(client):
    assert client.get("/gemini-only/").status_code == 404


def test_html_untouched(client):
    response = client.get("/about/")
    assert response.content.startswith(b"<title>About us")


@override_settings(MIDDLEWARE=["django_gemini.middleware.GeminiMiddleware"])
def test_without_html_middleware_statuses_are_sensible(client):
    response = client.get("/secret/")
    assert response.status_code == 403


def test_template_override(client, tmp_path, settings):
    (tmp_path / "django_gemini").mkdir()
    (tmp_path / "django_gemini" / "page.html").write_text(
        "MY SITE {{ title }} {{ content }}"
    )
    settings.TEMPLATES = [
        {**settings.TEMPLATES[0], "DIRS": [tmp_path]},
        settings.TEMPLATES[1],
    ]
    assert client.get("/guestbook/").content.startswith(b"MY SITE Guestbook <h1>")


def test_link_lines_not_underlined(client):
    html = client.get("/guestbook/").content.decode()
    assert "p.link a { text-decoration: none; }" in html
    assert (
        "p.link a:hover, p.link a:focus-visible { text-decoration: underline; }" in html
    )


def test_style_extends_default(client, tmp_path, settings):
    # The README's example: a base.html that extends the package's own.
    (tmp_path / "django_gemini").mkdir()
    (tmp_path / "django_gemini" / "base.html").write_text(
        '{% extends "django_gemini/base.html" %}'
        "{% block style %}{{ block.super }}<style>MINE</style>{% endblock %}"
    )
    settings.TEMPLATES = [
        {
            **settings.TEMPLATES[0],
            "DIRS": [tmp_path, *settings.TEMPLATES[0].get("DIRS", [])],
        },
        *settings.TEMPLATES[1:],
    ]
    html = client.get("/guestbook/").content.decode()
    assert (
        "p.link a { text-decoration: none; }" in html and "<style>MINE</style>" in html
    )
