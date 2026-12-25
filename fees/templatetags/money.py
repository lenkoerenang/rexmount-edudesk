from decimal import Decimal, InvalidOperation

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def money(value):
    """Format a number as currency, e.g. M1,250.00 (negative shown as -M50.00)."""
    try:
        value = Decimal(value or 0)
    except (InvalidOperation, TypeError):
        return value
    sign = "-" if value < 0 else ""
    return f"{sign}{settings.CURRENCY}{abs(value):,.2f}"
