"""Catalog badges and toman formatting for the back office (same output as the core's site helpers)."""

from django import template
from django.utils.html import format_html

from apps.console.formatting import jdate
from apps.console.templatetags.ui import fa_num

register = template.Library()
_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
AVAIL = {
    "in_showroom": ("badge-success", "موجود در شوروم"),
    "importing": ("badge-warning", "در حال واردات"),
    "custom_order": ("badge-primary", "سفارشی"),
}
COND = {
    "new": ("badge-ink", "نو"),
    "refurbished": ("badge-primary", "بازسازی‌شده"),
    "used": ("badge-outline", "کارکرده"),
}


@register.simple_tag
def availability_badge(key, eta=None):
    cls, label = AVAIL.get(key, ("", key))
    if key == "importing" and eta:
        return format_html(
            '<span class="badge badge-dot {}">{} · {}</span>', cls, label, jdate(eta + "T12:00:00")
        )
    return format_html('<span class="badge badge-dot {}">{}</span>', cls, label)


@register.simple_tag
def condition_badge(key):
    cls, label = COND.get(key, ("", key))
    return format_html('<span class="badge {}">{}</span>', cls, label)


def _fa_decimal(number):
    return f"{number:.2f}".rstrip("0").rstrip(".").replace(".", "٫").translate(_FA)


@register.filter
def toman_short(value):
    if value is None or value == "":
        return "—"
    v = float(value)
    for size, unit in ((1e12, "هزار میلیارد"), (1e9, "میلیارد"), (1e6, "میلیون")):
        if abs(v) >= size:
            return f"{_fa_decimal(v / size)} {unit}"
    return fa_num(round(v))


@register.simple_tag
def toman_range(low, high):
    if low is None or high is None:
        return "استعلام قیمت"
    if low == high:
        return f"{toman_short(low)} تومان"
    return f"{toman_short(low)} تا {toman_short(high)} تومان"
