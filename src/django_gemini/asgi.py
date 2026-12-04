"""The ASGI side: serve a Django project over Gemini with asgi-gemini.

In your project's asgi.py::

    import os
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mysite.settings")

    from django_gemini.asgi import get_asgi_application
    application = get_asgi_application()

Run it with ``asgi-gemini mysite.asgi:application`` (or ``manage.py
rungemini`` while developing). The same application still serves HTTP with
any ASGI server: HTTP scopes go to Django untouched.

Django only understands ``http`` scopes, so ``GeminiBridge`` turns each Gemini
request into an HTTP GET (with the Gemini scope in ``scope["gemini"]``) and
Django's response back into a Gemini response.
"""

from __future__ import annotations

import django
from django.core.handlers.asgi import ASGIHandler, ASGIRequest

from .status import to_gemini_status


class GeminiASGIRequest(ASGIRequest):
    """An ASGI request that knows Gemini is always over TLS.

    ``request.scheme`` is "gemini", so ``build_absolute_uri()`` gives gemini://
    URLs, and ``is_secure()`` is True, so SECURE_SSL_REDIRECT doesn't send
    Gemini clients to https://.
    """

    def is_secure(self):
        return "gemini" in self.scope or super().is_secure()


class GeminiASGIHandler(ASGIHandler):
    request_class = GeminiASGIRequest


def get_asgi_application() -> GeminiBridge:
    """Like Django's get_asgi_application(), but serving Gemini too."""
    django.setup(set_prefix=False)
    return GeminiBridge(GeminiASGIHandler())


class GeminiBridge:
    """ASGI app that serves an ASGI application (Django's) over Gemini.

    Gemini scopes are translated; HTTP and WebSocket scopes are passed through,
    so it can wrap anything, a Channels router included. A plain Django
    ``ASGIHandler`` gets ``GeminiASGIRequest`` as its request class.
    """

    def __init__(self, app):
        if isinstance(app, ASGIHandler) and app.request_class is ASGIRequest:
            app.request_class = GeminiASGIRequest
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "gemini":
            await self.handle_gemini(scope, receive, send)
        elif scope["type"] == "lifespan" and isinstance(self.app, ASGIHandler):
            await self._lifespan(receive, send)  # Django has no lifespan support
        else:
            await self.app(scope, receive, send)

    async def _lifespan(self, receive, send):
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return

    async def handle_gemini(self, scope, receive, send):
        request_sent = False
        gemini_status = None

        async def http_receive():
            nonlocal request_sent
            if not request_sent:
                request_sent = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await receive()  # only ever gemini.disconnect
            return {"type": "http.disconnect"}

        async def http_send(message):
            nonlocal gemini_status
            if message["type"] == "http.response.start":
                headers = {
                    name.decode("latin-1").lower(): value.decode("latin-1")
                    for name, value in message.get("headers", [])
                }
                gemini_status, meta = to_gemini_status(message["status"], headers)
                await send(
                    {
                        "type": "gemini.response.start",
                        "status": gemini_status,
                        "meta": meta,
                    }
                )
            elif message["type"] == "http.response.body":
                # Only 2x Gemini responses have a body.
                if gemini_status is not None and 20 <= gemini_status <= 29:
                    await send(
                        {
                            "type": "gemini.response.body",
                            "body": message.get("body", b""),
                            "more_body": message.get("more_body", False),
                        }
                    )

        await self.app(to_http_scope(scope), http_receive, http_send)


def to_http_scope(scope: dict) -> dict:
    """The HTTP GET scope Django sees for a Gemini request."""
    host, _, port = scope["netloc"].rpartition("@")[2].partition(":")
    host_header = host.encode("idna") + (f":{port}".encode() if port else b"")
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": scope["scheme"],
        "path": scope["path"] or "/",
        "raw_path": scope["raw_path"] or b"/",
        "query_string": scope["query"].encode("utf-8"),
        "root_path": scope["root_path"],
        "headers": [(b"host", host_header)],
        "client": scope["client"],
        "server": scope["server"],
        "state": scope.get("state", {}),
        "gemini": scope,
    }
