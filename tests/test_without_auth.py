"""GeminiMiddleware and the bridge work in a project without django.contrib.auth."""

import pathlib
import subprocess
import sys
import textwrap

SCRIPT = textwrap.dedent(
    """
    import asyncio
    import django
    from django.conf import settings
    from django.http import HttpResponse
    from django.urls import path

    urlpatterns = [path("", lambda request: HttpResponse("# Hi", content_type="text/gemini"))]
    settings.configure(
        INSTALLED_APPS=[],
        DATABASES={},
        ROOT_URLCONF=__name__,
        ALLOWED_HOSTS=["localhost"],
        MIDDLEWARE=["django_gemini.middleware.GeminiMiddleware"],
    )
    django.setup()
    from django_gemini.asgi import get_asgi_application
    from conftest import gemini_request

    print(asyncio.run(gemini_request(get_asgi_application(), "/")))
    """
)


def test_no_contrib_auth():
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
        cwd=pathlib.Path(__file__).parent,
    )
    assert result.returncode == 0, result.stderr
    assert "# Hi" in result.stdout
