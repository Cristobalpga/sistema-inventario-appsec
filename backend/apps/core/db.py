from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction


def save_unique(instance, message: str, **options) -> None:
    """Guarda y convierte en error de validación el duplicado que gana una carrera simultánea."""
    try:
        with transaction.atomic():
            instance.save(**options)
    except IntegrityError as error:
        raise ValidationError(message) from error
