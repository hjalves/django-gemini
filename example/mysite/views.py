from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from django_gemini import get_input, input_response, render_gemtext


def home(request):
    """An existing HTML view: Gemini clients get it converted to gemtext."""
    return render(request, "mysite/home.html")


@login_required
def members(request):
    """Over Gemini, logging in means linking your client certificate."""
    return render(request, "mysite/members.html")


def hello(request):
    """A view written for Gemini: browsers get it as HTML, with a form."""
    name = get_input(request)
    if name is None:
        return input_response("What's your name?")
    return render_gemtext(request, "mysite/hello.gmi", {"name": name})
