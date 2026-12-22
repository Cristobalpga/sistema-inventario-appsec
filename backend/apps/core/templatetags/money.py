from django import template
from django.conf import settings
from django.utils.formats import number_format

register = template.Library()


@register.filter
def money(amount) -> str:
    return f"{settings.CURRENCY_SYMBOL} {number_format(amount, 2, force_grouping=True)}"
