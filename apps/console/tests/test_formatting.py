from datetime import UTC, datetime, timedelta

import pytest

from apps.console import formatting as f


@pytest.mark.parametrize(
    ("iso", "expected"),
    [  # ground truth: Node Intl fa-IR-u-ca-persian (the prototype's formatter)
        ("2026-10-16T12:00:00Z", "۲۴ مهر ۱۴۰۵"),
        ("2026-03-20T12:00:00Z", "۲۹ اسفند ۱۴۰۴"),
        ("2026-03-21T12:00:00Z", "۱ فروردین ۱۴۰۵"),
        ("2025-12-31T12:00:00Z", "۱۰ دی ۱۴۰۴"),
        ("2024-03-20T12:00:00Z", "۱ فروردین ۱۴۰۳"),
        ("2026-09-22T12:00:00Z", "۳۱ شهریور ۱۴۰۵"),
        ("2026-09-23T12:00:00Z", "۱ مهر ۱۴۰۵"),
    ],
)
def test_jalali_dates_match_intl(iso, expected):
    assert f.jdate(iso) == expected


def test_weekday_and_datetime():
    assert f.weekday("2026-10-16T12:00:00Z") == "جمعه"
    assert f.jdatetime("2026-10-16T12:00:00Z") == "۲۴ مهر ۱۴۰۵، ساعت ۱۵:۳۰"  # Tehran = UTC+3:30


@pytest.mark.parametrize(
    ("delta", "expected"),
    [
        (timedelta(seconds=-20), "همین حالا"),
        (timedelta(minutes=-5), "۵ دقیقه پیش"),
        (timedelta(hours=-3), "۳ ساعت پیش"),
        (timedelta(days=-1), "دیروز"),
        (timedelta(days=-2), "پریروز"),
        (timedelta(days=-4), "۴ روز پیش"),
        (timedelta(days=1), "فردا"),
        (timedelta(days=2), "پس‌فردا"),
        (timedelta(days=3), "۳ روز دیگر"),
        (timedelta(minutes=5), "۵ دقیقه بعد"),
        (timedelta(hours=2), "۲ ساعت بعد"),
    ],
)
def test_relative_matches_intl(delta, expected):
    now = datetime(2026, 10, 16, 12, tzinfo=UTC)
    assert f.relative((now + delta).isoformat(), now=now) == expected


def test_initials():
    assert f.initials("کیوان صدری") == "ک‌ص"
    assert f.initials("دکتر نگار رحیمی") == "ن‌ر"
    assert f.initials("") == ""
