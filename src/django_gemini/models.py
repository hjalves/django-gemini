from django.conf import settings
from django.db import models

from .request import normalize_fingerprint


class ClientCertificate(models.Model):
    """A Gemini client certificate that logs its holder in as a user.

    Gemini has no cookies, so the certificate is the session: once linked
    (by logging in over Gemini, or here in the admin), requests made with it
    have ``request.user`` set to this user.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gemini_certificates",
    )
    fingerprint = models.CharField(
        max_length=64,
        unique=True,
        help_text="SHA-256 of the certificate (DER), as hex. Colons, a SHA256: prefix "
        "and uppercase are accepted.",
    )
    label = models.CharField(
        max_length=100,
        blank=True,
        help_text="Which client or device it's on, for your reference.",
    )
    created = models.DateTimeField(auto_now_add=True)
    last_used = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Gemini client certificate"

    def __str__(self):
        return f"{self.user}: {self.label or self.fingerprint[:16] + '…'}"

    def save(self, *args, **kwargs):
        self.fingerprint = normalize_fingerprint(self.fingerprint)
        super().save(*args, **kwargs)
