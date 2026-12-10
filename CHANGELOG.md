# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.2] - 2026-12-10

### Changed

- HTML pages: link lines (`p.link a`) are no longer underlined, like in Gemini
  clients; they're underlined on hover and keyboard focus. Other links on a
  page (in an overridden `base.html`, for example) keep their underline.

## [0.1.1] - 2026-12-10

### Fixed

- `GeminiMiddleware` no longer needs `django.contrib.auth` in `INSTALLED_APPS`:
  it can be used in projects without auth or a database.

## [0.1.0]

First release.

- Serve an existing Django site over Gemini, next to HTTP, through
  [asgi-gemini](https://github.com/hjalves/asgi-gemini).
- HTML responses are converted to gemtext; paths can be hidden from Gemini
  with `GEMINI_HIDDEN_PATHS`.
- Gemtext responses are rendered as HTML pages for browsers, with input
  prompts as forms and certificate requests as a page.
- Client certificates linked to users act as logins, with a Gemini login view
  for `@login_required`.
- `GeminiResponse`, a gemtext template engine and the `rungemini` development
  server.

[Unreleased]: https://github.com/hjalves/django-gemini/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/hjalves/django-gemini/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/hjalves/django-gemini/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/hjalves/django-gemini/releases/tag/v0.1.0
