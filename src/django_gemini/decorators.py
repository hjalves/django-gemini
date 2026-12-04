"""View decorators. They work on sync and async views.

For logins use Django's own ``login_required`` / ``permission_required``:
``GeminiMiddleware`` sends their redirects to the Gemini login.
"""

from __future__ import annotations

import functools
import inspect

from django.http import Http404

from .request import get_client_cert, is_gemini
from .responses import certificate_response


def _decorator(check):
    """Build a decorator from check(request) -> response or None."""

    def decorator(view):
        if inspect.iscoroutinefunction(view):

            @functools.wraps(view)
            async def wrapper(request, *args, **kwargs):
                return check(request) or await view(request, *args, **kwargs)
        else:

            @functools.wraps(view)
            def wrapper(request, *args, **kwargs):
                return check(request) or view(request, *args, **kwargs)

        return wrapper

    return decorator


def _gemini_only(request):
    if not is_gemini(request):
        raise Http404("Only over Gemini")


def _http_only(request):
    if is_gemini(request):
        raise Http404("Only over HTTP")


def _certificate(request):
    # Always None over HTTP: browsers get a page pointing to the gemini:// URL.
    if get_client_cert(request) is None:
        return certificate_response()
    return None


#: The view is "not found" over HTTP.
gemini_only = _decorator(_gemini_only)
#: The view is "not found" over Gemini.
http_only = _decorator(_http_only)
#: The view needs a client certificate (60 without one; over HTTP, a page
#: saying so).
certificate_required = _decorator(_certificate)
