"""A separate URLconf for Gemini (GEMINI_URLCONF)."""

from django.urls import include, path

from . import views

urlpatterns = [
    path("", views.gemini_home),
    path("guestbook/", views.guestbook),
    path("account/", include("django_gemini.urls")),
]
