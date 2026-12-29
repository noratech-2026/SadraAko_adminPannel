"""«آمار بازدید» (core proposal 026): small server-drawn SVG charts and number formats. No chart library."""

from django import template
from django.utils.dateparse import parse_date
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from apps.console.formatting import MONTHS, fa, gregorian_to_jalali

from .ui import fa_num

register = template.Library()

W, H = 720, 230
LEFT, RIGHT, TOP, BOTTOM = 44, 12, 14, 30


def _jalali(day, month=True):
    d = parse_date(day)
    if d is None:
        return ""
    _, m, dd = gregorian_to_jalali(d.year, d.month, d.day)
    return f"{fa(dd)} {MONTHS[m - 1]}" if month else fa(dd)


def _top(values):
    """A round axis maximum just above the largest value."""
    peak = max([*values, 0])
    if peak <= 4:
        return 4
    step = 10 ** (len(str(int(peak))) - 1)
    for mult in (1, 2, 4, 5, 8, 10):
        if peak <= step * mult:
            return step * mult
    return step * 10


def _frame(series, top, unit=""):
    """Grid lines with their numbers and the day labels under the chart."""
    plot_h = H - TOP - BOTTOM
    grid = format_html_join(
        "",
        '<line x1="{}" x2="{}" y1="{}" y2="{}" stroke="var(--color-border)" stroke-width="1"/>'
        '<text x="{}" y="{}" text-anchor="end">{}</text>',
        (
            (LEFT, W - RIGHT, y, y, LEFT - 8, y + 4, fa_num(round(top * i / 4)) + unit)
            for i in range(5)
            for y in [round(TOP + plot_h * (1 - i / 4), 1)]
        ),
    )
    n = len(series)
    every = max(1, round(n / 7))
    labels = format_html_join(
        "",
        '<text x="{}" y="{}" text-anchor="middle">{}</text>',
        ((_x(i, n), H - 8, _jalali(row["day"])) for i, row in enumerate(series) if (n - 1 - i) % every == 0),
    )
    return grid + labels


def _x(i, n):
    span = W - LEFT - RIGHT
    return round(LEFT + span * (i + 0.5) / n, 1)


def _y(value, top):
    return round(TOP + (H - TOP - BOTTOM) * (1 - value / top), 1)


@register.simple_tag
def visits_chart(series):
    """Visitors (filled line) and visits (line) per day; hovering a day shows its numbers."""
    n = len(series)
    if not n:
        return ""
    top = _top([row["visits"] for row in series] + [row["visitors"] for row in series])
    base = H - BOTTOM

    def points(key):
        return " ".join(f"{_x(i, n)},{_y(row[key], top)}" for i, row in enumerate(series))

    area = f"{_x(0, n)},{base} {points('visitors')} {_x(n - 1, n)},{base}"
    band = (W - LEFT - RIGHT) / n
    hover = format_html_join(
        "",
        '<g class="chart__day"><rect x="{}" y="{}" width="{}" height="{}" fill="transparent"/>'
        '<circle cx="{}" cy="{}" r="3.5" fill="var(--chart-1)"/><title>{}</title></g>',
        (
            (
                round(LEFT + band * i, 1),
                TOP,
                round(band, 1),
                base - TOP,
                _x(i, n),
                _y(row["visitors"], top),
                f"{_jalali(row['day'])}: {fa_num(row['visitors'])} بازدیدکننده، "
                f"{fa_num(row['visits'])} بازدید، {fa_num(row['views'])} صفحه",
            )
            for i, row in enumerate(series)
        ),
    )
    return format_html(
        '<svg viewBox="0 0 {} {}" role="img" aria-label="بازدید روزانه">{}'
        '<polygon points="{}" fill="var(--chart-1)" opacity="0.12"/>'
        '<polyline points="{}" fill="none" stroke="var(--chart-2)" stroke-width="2" stroke-dasharray="5 4" '
        'stroke-linejoin="round"/>'
        '<polyline points="{}" fill="none" stroke="var(--chart-1)" stroke-width="2.5" '
        'stroke-linejoin="round" stroke-linecap="round"/>{}</svg>',
        W,
        H,
        _frame(series, top),
        area,
        points("visits"),
        points("visitors"),
        hover,
    )


@register.simple_tag
def bars_chart(series, key, label):
    """One bar per day for `key` (seconds are shown as minutes)."""
    n = len(series)
    if not n:
        return ""
    minutes = key == "avg_seconds"
    values = [row[key] / 60 if minutes else row[key] for row in series]
    top = _top([round(v + 0.499) for v in values])
    base = H - BOTTOM
    band = (W - LEFT - RIGHT) / n
    width = max(2, round(band * 0.62, 1))
    bars = format_html_join(
        "",
        '<rect x="{}" y="{}" width="{}" height="{}" rx="2" fill="var(--chart-1)"><title>{}</title></rect>',
        (
            (
                round(_x(i, n) - width / 2, 1),
                _y(value, top),
                width,
                round(base - _y(value, top), 1),
                f"{_jalali(row['day'])}: {duration(row[key]) if minutes else fa_num(row[key])} {label}",
            )
            for i, (row, value) in enumerate(zip(series, values, strict=True))
        ),
    )
    return format_html(
        '<svg viewBox="0 0 {} {}" role="img" aria-label="{}">{}{}</svg>',
        W,
        H,
        label,
        _frame(series, top),
        bars,
    )


@register.filter
def duration(seconds):
    """95 → «۱ دقیقه و ۳۵ ثانیه»; 40 → «۴۰ ثانیه»."""
    try:
        seconds = int(seconds or 0)
    except (TypeError, ValueError):
        return "—"
    m, s = divmod(seconds, 60)
    if not m:
        return f"{fa(s)} ثانیه"
    return f"{fa(m)} دقیقه و {fa(s)} ثانیه" if s else f"{fa(m)} دقیقه"


@register.filter
def trend(percent):
    """Change against the period before: ▲ ۱۲٪ / ▼ ۸٪; nothing when there is no earlier number."""
    if percent is None:
        return ""
    if percent == 0:
        return mark_safe('<span class="t-muted">بدون تغییر</span>')
    cls, arrow = ("kpi__trend-up", "▲") if percent > 0 else ("kpi__trend-down", "▼")
    return format_html('<span class="{}">{} {}٪</span>', cls, arrow, fa(abs(percent)))


@register.filter
def path_label(path):
    return "صفحه‌ی اصلی" if path == "/" else path
