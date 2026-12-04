from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.home, name="home"),
    path("members/", views.members, name="members"),
    path("hello/", views.hello, name="hello"),
    path("account/", include("django_gemini.urls")),            # Gemini logins
]
