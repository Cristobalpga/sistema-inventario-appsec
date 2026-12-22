from django import template

register = template.Library()


@register.filter
def can(user, codename: str) -> bool:
    """Solo decide qué enlaces se muestran; el control real está en AccessMiddleware."""
    return bool(getattr(user, "is_authenticated", False)) and user.can(codename)
