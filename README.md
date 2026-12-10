# django-gemini

Serve an existing Django site over the [Gemini protocol](https://geminiprotocol.net/),
next to HTTP, from the same project. It runs on
[asgi-gemini](https://github.com/hjalves/asgi-gemini).

- **Existing HTML views work over Gemini**: their responses are converted to
  gemtext (headings, paragraphs, lists, quotes, preformatted text, tables and
  links). Parts that make no sense there, like the admin, can be hidden.
- **Views written for Gemini work in browsers**: gemtext becomes HTML pages
  in your site's look, input prompts become forms, and certificate requests a
  page pointing to the gemini:// URL.
- **Client certificates are logins**: a certificate linked to a user makes
  `request.user` that user over Gemini. Django's `@login_required` sends
  Gemini clients to a login that links the certificate with their username
  and password, then back to the page.
- Gemini statuses for Django responses (404 → 51, redirects → 30/31, …),
  `GeminiResponse` for explicit ones, a gemtext template engine, and a
  `rungemini` development server.

Django 4.2 or later, Python 3.10 or later.

## Setup

```sh
pip install django-gemini
```

In `settings.py`:

```python
INSTALLED_APPS = [
    ...,
    "django_gemini",
]

MIDDLEWARE = [
    "django_gemini.middleware.GeminiMiddleware",  # before Django's middleware
    ...,
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_gemini.auth.CertificateAuthenticationMiddleware",  # after auth
    ...,
    "django_gemini.middleware.GemtextToHtmlMiddleware",  # last
]

TEMPLATES = [
    {...},  # your HTML engine, unchanged
    {
        "NAME": "gemtext",
        "BACKEND": "django_gemini.template.GemtextTemplates",
        "APP_DIRS": True,
    },
]

GEMINI_HIDDEN_PATHS = ["/admin/"]
```

In `urls.py`, the Gemini login (optional):

```python
urlpatterns = [
    ...,
    path("account/", include("django_gemini.urls")),
]
```

In `asgi.py`:

```python
from django_gemini.asgi import get_asgi_application

application = get_asgi_application()
```

Then `python manage.py migrate` and, while developing:

```sh
python manage.py rungemini                 # gemini://localhost/ on 127.0.0.1:1965
```

In production, run the same application with asgi-gemini, with your
certificate:

```sh
asgi-gemini mysite.asgi:application --host 0.0.0.0 --hostname example.org \
    --tls-certfile cert.pem --tls-keyfile key.pem
```

HTTP keeps working as before, from your WSGI app or from this ASGI
application with any ASGI server. Gemini requests must be for a host in
`ALLOWED_HOSTS`. The [example](example/) project is an ordinary site with
these lines added.

## Writing views for Gemini

```python
from django_gemini import GeminiResponse, get_input, input_response, render_gemtext


def hello(request):
    name = get_input(request)  # the answer to a prompt, or None
    if name is None:
        return input_response("What's your name?")  # 10; sensitive=True for 11
    return render_gemtext(request, "hello.gmi", {"name": name})
```

```
# Hello, {{ name|oneline:50 }}!
=> / Home
```

- `render_gemtext` renders `.gmi` templates with the gemtext engine:
  Django's template language without HTML escaping. Gemtext has no escaping
  at all, so keep user text on one line with the built-in filters:
  `|oneline` (whitespace collapsed; for after a line marker like `#` or `=>`),
  `|textline` (also can't start a link, heading, list item or quote),
  `|gemurl` (for link URLs) and `|pre` (inside a preformatted block).
  `django_gemini.gemtext` has the same as functions, for building gemtext in
  Python (`gemtext_response(lines)` returns it).
- `GeminiResponse(status, meta, content)` sends any Gemini status;
  `certificate_response()` is a 60.
- `is_gemini(request)`, `get_client_cert(request)` (DER bytes) and
  `get_fingerprint(request)` (SHA-256, hex) tell views about the request.
  Over Gemini, `request.scheme` is `"gemini"`, so `build_absolute_uri()`
  gives gemini:// URLs, and `request.is_secure()` is True.
- Decorators in `django_gemini.decorators`: `gemini_only`, `http_only`
  (404 over the other protocol) and `certificate_required`.

Over HTTP, `GemtextToHtmlMiddleware` turns gemtext into HTML with the
templates in `django_gemini/` (`base.html`, `page.html`, `input.html`,
`certificate.html`, `error.html`). Override them to use your site's layout,
for example `templates/django_gemini/page.html`:

```django
{% extends "base.html" %}
{% block content %}{{ content }}{% endblock %}
```

Each gemtext link becomes its own line (`<p class="link">`) marked with an arrow and,
as in Gemini clients, not underlined unless pointed at or focused. To change the look,
override `base.html` and extend the original from it (Django allows a template to
extend one with the same name), keeping the default style with `{{ block.super }}`:

```django
{% extends "django_gemini/base.html" %}
{% block style %}{{ block.super }}<style>p.link::before { content: "→ "; }</style>{% endblock %}
```

A client sending `Accept: text/gemini` gets the gemtext itself.

## A separate Gemini site

To serve Gemini clients different URLs from the web site, give them their own
URLconf:

```python
GEMINI_URLCONF = "mysite.gemini_urls"
```

## Logins

`ClientCertificate` links a certificate's fingerprint to a user. Gemini has no
cookies, so it plays the part of the session: with
`CertificateAuthenticationMiddleware`, requests with a linked certificate have
`request.user` set to its (active) user, and `login_required`,
`permission_required` and `user.has_perm` work as usual.

Certificates get linked:

- over Gemini, at `account/login/` (from `django_gemini.urls`): a username
  prompt, a password prompt, and the certificate is linked, so the password
  is needed once per certificate. Wrong passwords are limited to
  `GEMINI_LOGIN_ATTEMPTS` per certificate per `GEMINI_LOGIN_WINDOW` seconds.
  `account/` shows the certificate and user, and `account/logout/` unlinks it;
- in the admin, by pasting the fingerprint (`account/` shows it).

Redirects to `settings.LOGIN_URL`, which is what `@login_required` does, are
sent to `GEMINI_LOGIN_URL` instead (60 if the client has no certificate), and
the client comes back to the page after logging in.

Gemini has no request body: the password travels in the URL's query, like
all input, so it ends up in access logs, asgi-gemini's included (it prints
each request's URL to stdout, so to the journal under systemd). Set
`GEMINI_PASSWORD_LOGIN = False` to link certificates only in the admin.

## Settings

| Setting | Default | |
|---|---|---|
| `GEMINI_URLCONF` | `None` | URLconf for Gemini requests (`None`: `ROOT_URLCONF`) |
| `GEMINI_HIDDEN_PATHS` | `[]` | Path prefixes that are 51 (not found) over Gemini |
| `GEMINI_CONVERT_HTML` | `True` | Convert `text/html` responses to gemtext for Gemini |
| `GEMINI_LOGIN_URL` | `"gemini:login"` | Where Gemini clients log in (URL name or path) |
| `GEMINI_PASSWORD_LOGIN` | `True` | Allow linking a certificate by username and password |
| `GEMINI_LOGIN_ATTEMPTS` | `5` | Wrong passwords allowed per certificate... |
| `GEMINI_LOGIN_WINDOW` | `900` | ...in this many seconds |

## How it works

asgi-gemini hands the application `gemini` scopes. `GeminiBridge` turns each
one into an HTTP GET scope for Django, with the original in
`request.scope["gemini"]`, and turns Django's response back into a Gemini
status and body: an explicit status from `GeminiResponse` (sent in
`X-Gemini-*` headers), otherwise one mapped from the HTTP status. HTTP scopes
are passed through unchanged.

## Tests

```sh
uv run pytest
```
