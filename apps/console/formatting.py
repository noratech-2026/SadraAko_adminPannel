"""Persian date/time formatting, matching the prototype's core/format.js (Intl fa-IR, persian calendar)."""

from datetime import datetime
from zoneinfo import ZoneInfo

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

TEHRAN = ZoneInfo("Asia/Tehran")
_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
MONTHS = [
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
]
WEEKDAYS = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]  # Python weekday() order


def fa(value):
    return str(value).translate(_FA)


def gregorian_to_jalali(gy, gm, gd):
    """Standard arithmetic conversion (valid for the whole Gregorian range used here)."""
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + g_d_m[gm - 1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def to_local(value):
    if isinstance(value, str):
        value = parse_datetime(value)
    if value is None:
        return None
    if timezone.is_naive(value):
        value = timezone.make_aware(value, TEHRAN)
    return value.astimezone(TEHRAN)


def jdate(value):
    if isinstance(value, str) and len(value) == 10:  # DateField ("2026-10-18"): a calendar day, no time zone
        day = parse_date(value)
        if day:
            y, m, d = gregorian_to_jalali(day.year, day.month, day.day)
            return f"{fa(d)} {MONTHS[m - 1]} {fa(y)}"
    local = to_local(value)
    if local is None:
        return "—"
    y, m, d = gregorian_to_jalali(local.year, local.month, local.day)
    return f"{fa(d)} {MONTHS[m - 1]} {fa(y)}"


def weekday(value):
    if isinstance(value, str) and len(value) == 10:  # "2026-10-18": a calendar day
        day = parse_date(value)
        return WEEKDAYS[day.weekday()] if day else "—"
    local = to_local(value)
    return WEEKDAYS[local.weekday()] if local else "—"


def jdatetime(value):
    local = to_local(value)
    return f"{jdate(local)}، ساعت {fa(local.strftime('%H:%M'))}" if local else "—"


def relative(value, now=None):
    local = to_local(value)
    if local is None:
        return "—"
    now = now or timezone.now()
    diff = (local - now).total_seconds()
    past, size = diff < 0, abs(diff)
    if size < 60:
        return "همین حالا"
    if size < 3600:
        return f"{fa(round(size / 60))} دقیقه {'پیش' if past else 'بعد'}"
    if size < 86400:
        return f"{fa(round(size / 3600))} ساعت {'پیش' if past else 'بعد'}"
    if size < 86400 * 30:
        days = round(size / 86400)
        named = {(True, 1): "دیروز", (True, 2): "پریروز", (False, 1): "فردا", (False, 2): "پس‌فردا"}
        return named.get((past, days)) or f"{fa(days)} روز {'پیش' if past else 'دیگر'}"
    return jdate(local)


def initials(name):
    words = (name or "").removeprefix("دکتر ").removeprefix("مهندس ").split()
    return "‌".join(w[0] for w in words[:2])


def today():
    return datetime.now(TEHRAN)


def hm(value):
    local = to_local(value)
    return fa(local.strftime("%H:%M")) if local else "—"
