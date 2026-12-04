from django.apps import AppConfig


class DjangoGeminiConfig(AppConfig):
    name = "django_gemini"
    verbose_name = "Gemini"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import checks as _checks  # noqa: F401  (registers the checks)
