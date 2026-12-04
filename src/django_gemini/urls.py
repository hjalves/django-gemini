from django.urls import path

from . import views

app_name = "gemini"

urlpatterns = [
    path("", views.account, name="account"),
    path("login/", views.login, name="login"),
    path("login/failed/", views.login_failed, name="login_failed"),
    path("login/as/<path:username>/", views.login, name="login_password"),
    path("logout/", views.logout, name="logout"),
    path("logout/<str:token>/", views.logout, name="logout_confirm"),
]
