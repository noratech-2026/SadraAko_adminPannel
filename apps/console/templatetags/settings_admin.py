"""Display helpers for «تنظیمات» and «صف رویدادها» (core proposal 014)."""

import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from apps.console import formatting

from .ui import fa_digits, fa_num, toman

register = template.Library()

UNITS = {"percent": "٪", "minutes": " دقیقه", "hours": " ساعت", "days": " روز", "count": ""}
METHODS = {"courier": "پیک", "tipax": "تیپاکس", "post": "پست"}
CATEGORY = {
    "essential": ("ضروری", "badge-danger"),
    "service": ("خدمات", "badge-primary"),
    "reminder": ("یادآوری", "badge-warning"),
    "marketing": ("تبلیغاتی", "badge-outline"),
}
STATUS_TONES = {
    "pending": "badge-outline",
    "running": "badge-primary",
    "retrying": "badge-warning",
    "done": "badge-success",
    "dead": "badge-danger",
    "cancelled": "",
}
CHANNEL_ICONS = {"sms": "sms", "bale": "message", "panel": "bell"}
PLACEHOLDER = re.compile(r"\{([A-Z_]+)\}")


@register.filter
def setting_display(value, kind):
    if kind == "toman":
        return toman(value)
    if kind in UNITS:
        if kind == "percent":
            return f"{fa_num(value)}٪"
        return f"{fa_num(value)}{UNITS[kind]}"
    if kind == "date":
        return formatting.jdate(value) if value else "—"
    if kind == "time":
        return fa_digits(value)
    if kind == "shipping" and isinstance(value, dict):
        return " · ".join(
            f"{label} {toman(row.get('fee')) if row.get('fee') else 'رایگان'}"
            for key, label in METHODS.items()
            if (row := value.get(key))
        )
    return value or "—"


@register.filter
def category_label(key):
    return CATEGORY.get(key, (key, ""))[0]


@register.filter
def category_tone(key):
    return CATEGORY.get(key, ("", ""))[1]


@register.filter
def outbox_tone(status):
    return STATUS_TONES.get(status, "")


@register.filter
def channel_icon(channel):
    return CHANNEL_ICONS.get(channel, "bell")


@register.filter
def anchor(key):
    return "s-" + str(key).replace(".", "-")


@register.filter
def notice_html(text):
    """The notice text with its {PARAMETERS} marked (they are the sms.ir template variables)."""
    return mark_safe(PLACEHOLDER.sub(r'<code class="ph">\1</code>', escape(text)))  # noqa: S308 — escaped above


@register.filter
def absval(value):
    try:
        return abs(int(value))
    except (TypeError, ValueError):
        return value


MSG_TONES = {
    "sent": "badge-success",
    "in_panel": "badge-outline",
    "queued": "badge-outline",
    "held": "badge-primary",
    "retrying": "badge-warning",
    "failed": "badge-danger",
    "scheduled": "badge-primary",
    "skipped": "",
    "cancelled": "",
}


@register.filter
def msg_tone(status):
    return MSG_TONES.get(status, "")
