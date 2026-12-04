from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", views.html_login, name="login"),
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("private/", views.private, name="private"),
    path("guestbook/", views.guestbook, name="guestbook"),
    path("sign/", views.sign, name="sign"),
    path("secret/", views.secret, name="secret"),
    path("async/", views.async_view, name="async"),
    path("gemini-only/", views.gemini_only_view),
    path("abs/", views.absolute),
    path("crash/", views.crash),
    path("gone/", views.gone),
    path("account/", include("django_gemini.urls")),
]
