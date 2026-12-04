from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseGone
from django.shortcuts import render

from django_gemini import (
    GeminiResponse,
    gemtext_response,
    get_input,
    input_response,
    is_gemini,
    render_gemtext,
)
from django_gemini.decorators import certificate_required, gemini_only


def html_login(request):
    return HttpResponse("<form method=post>HTML login</form>")


def home(request):
    return render(request, "tests/home.html", {"name": "<World>"})


def about(request):
    return render(request, "tests/about.html")


@login_required
def private(request):
    return HttpResponse(f"<h1>Hello {request.user.username}</h1>")


def guestbook(request):
    return render_gemtext(
        request,
        "tests/guestbook.gmi",
        {"entries": ["first\n=> evil link", "# not a heading"]},
    )


def sign(request):
    text = get_input(request)
    if text is None:
        return input_response("Your message")
    return gemtext_response([f"You said: {text}"])


@certificate_required
def secret(request):
    return gemtext_response(["# Secret", f"user: {request.user}"])


async def async_view(request):
    return gemtext_response(["# Async", f"gemini: {is_gemini(request)}"])


@gemini_only
def gemini_only_view(request):
    return gemtext_response("only gemini\n")


def absolute(request):
    return gemtext_response(
        [request.build_absolute_uri("/x/"), str(request.is_secure())]
    )


def crash(request):
    raise RuntimeError("boom")


def gone(request):
    return HttpResponseGone()


def gemini_home(request):
    return GeminiResponse(20, content="# Gemini home\n")
