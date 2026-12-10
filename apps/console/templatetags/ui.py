"""UI template helpers ported from the prototype: {% icon %} (core/icons.js) and Persian number
filters (core/format.js). Registered as a template builtin, so templates don't need {% load %}."""

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from apps.console.icons import ALIASES, PATHS

register = template.Library()

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


@register.simple_tag
def icon(name, cls="", label=""):
    """Same markup as icon() in core/icons.js: unknown names fall back to the "more" glyph."""
    # The only trusted HTML here is the SVG body, which comes from the static, generated icon table —
    # never from the caller. cls and label are escaped by format_html.
    body = mark_safe(PATHS.get(name) or PATHS.get(ALIASES.get(name, "")) or PATHS["more"])  # noqa: S308
    if label:
        return format_html(
            '<svg class="icon {}" viewBox="0 0 24 24" role="img" aria-label="{}">{}</svg>', cls, label, body
        )
    return format_html(
        '<svg class="icon {}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{}</svg>', cls, body
    )


@register.filter
def fa_digits(value):
    return str("" if value is None else value).translate(_FA_DIGITS)


@register.filter
def fa_num(value):
    """Persian digits with a legible ',' thousands separator (format.js num): 1241 → ۱,۲۴۱; empty → —."""
    if value is None or value == "":
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    text = f"{round(number):,}" if number == int(number) else f"{number:,}"
    return text.translate(_FA_DIGITS)


@register.filter
def toman(value):
    """Exact toman amount (format.js toman): 12500000 → ۱۲,۵۰۰,۰۰۰ تومان."""
    shown = fa_num(value)
    return shown if shown == "—" else f"{shown} تومان"


# Persian dates and labels (format.js / core/permissions.js) ------------------------------------------
from apps.console import formatting  # noqa: E402

SCOPE_LABELS = {
    "all": "همه",
    "organization": "دپارتمان",
    "team": "تیم",
    "assigned": "ارجاع‌شده",
    "own": "متعلق به خود",
}
RISK = {
    "high": ("badge-danger", "ریسک بالا"),
    "medium": ("badge-warning", "ریسک متوسط"),
    "low": ("badge-success", "ریسک کم"),
}

register.filter("jdate", formatting.jdate)
register.filter("jdatetime", formatting.jdatetime)
register.filter("weekday", formatting.weekday)
register.filter("hm", formatting.hm)
register.filter("relative", formatting.relative)
register.filter("initials", formatting.initials)


@register.filter
def scope_label(value):
    return SCOPE_LABELS.get(value, value)


@register.simple_tag
def risk_badge(risk):
    cls, label = RISK.get(risk, ("", risk))
    return format_html('<span class="badge {}">{}</span>', cls, label)


@register.filter
def get(mapping, key):
    return (mapping or {}).get(key)


@register.filter
def errtext(value):
    """Core error details are either a message or a list of messages."""
    return (
        " ".join(map(str, value))
        if isinstance(value, (list, tuple))
        else ("" if value is None else str(value))
    )


@register.filter
def phone(value):
    """Stored E.164 → the national form staff read and type: +989121234567 → 09121234567."""
    value = str(value or "")
    return "0" + value[3:] if value.startswith("+98") else value
