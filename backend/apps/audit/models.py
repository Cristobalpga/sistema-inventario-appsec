from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    """Registro de solo inserción: la cuenta de la aplicación no tiene UPDATE ni DELETE."""

    class Outcome(models.TextChoices):
        SUCCESS = "success", "Correcto"
        FAILURE = "failure", "Fallido"
        DENIED = "denied", "Denegado"

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    action = models.CharField(max_length=60, db_index=True)
    outcome = models.CharField(max_length=10, choices=Outcome)
    resource_type = models.CharField(max_length=40, blank=True)
    resource_id = models.CharField(max_length=64, blank=True)
    ip_address = models.GenericIPAddressField(null=True)
    request_id = models.CharField(max_length=32)
    details = models.JSONField(default=dict)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M:%S} {self.action} {self.outcome}"
