from django.contrib import admin

from .models import ClientCertificate


@admin.register(ClientCertificate)
class ClientCertificateAdmin(admin.ModelAdmin):
    list_display = ["user", "label", "short_fingerprint", "created", "last_used"]
    list_select_related = ["user"]
    search_fields = ["fingerprint", "label", "user__username"]
    readonly_fields = ["created", "last_used"]
    raw_id_fields = ["user"]

    @admin.display(description="fingerprint", ordering="fingerprint")
    def short_fingerprint(self, obj):
        return obj.fingerprint[:16] + "…"
