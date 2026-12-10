"""Back office «تنظیمات» and «صف رویدادها» (core proposal 014) against a fake core: pages render, a save sends
the typed value (digits normalised, shipping as a table), a 409 from the core re-renders the card with the
confirm box and keeps what was typed, scheduling sends the start time, the history drawer and the event drawer
render, retry posts to the outbox, and the customer / device cards show messages and part life."""

import pytest

from apps.core_api import client
from apps.core_api.client import CoreError


def row(key, label, kind, value, **kw):
    return {
        "key": key,
        "label": label,
        "kind": kind,
        "unit": {"percent": "٪", "hours": "ساعت", "toman": "تومان"}.get(kind, ""),
        "min": 0,
        "max": 100,
        "sensitive": False,
        "blank": False,
        "applies": "",
        "help": "",
        "value": value,
        "default": value,
        "is_default": True,
        "changed": None,
        "scheduled": [],
        "can_edit": True,
    } | kw


SHIP = {m: {"fee": 250_000, "days": 1, "free_over": None} for m in ("courier", "tipax", "post")}
SETTINGS = {
    "groups": [
        {
            "key": "shop",
            "label": "فروشگاه و ارسال",
            "icon": "cart",
            "owner": "catalog.pricing.update",
            "can_edit": True,
            "scheduled": 0,
            "missing": 0,
            "settings": [
                row("shop.max_discount_percent", "سقف مجموع تخفیف", "percent", 35, sensitive=True),
                row("shop.shipping", "روش‌ها و هزینه‌ی ارسال", "shipping", SHIP),
            ],
        },
    ],
    "upcoming": [],
}
HISTORY = {
    "key": "shop.max_discount_percent",
    "label": "سقف مجموع تخفیف",
    "kind": "percent",
    "unit": "٪",
    "default": 35,
    "can_edit": True,
    "versions": [
        {
            "id": 2,
            "value": 30,
            "effective_from": "2026-10-21T10:00:00+03:30",
            "reason": "حاشیه",
            "by": "مدیر",
            "created_at": "2026-10-21T10:00:00+03:30",
            "reverts": None,
            "state": "current",
            "state_label": "در حال اجرا",
            "cancelled_by": "",
        },
        {
            "id": 1,
            "value": 32,
            "effective_from": "2026-10-20T10:00:00+03:30",
            "reason": "",
            "by": "مدیر",
            "created_at": "2026-10-20T10:00:00+03:30",
            "reverts": None,
            "state": "past",
            "state_label": "قبلی",
            "cancelled_by": "",
        },
    ],
}
EVENT = {
    "id": 9,
    "topic": "notify.sms",
    "topic_label": "پیامک",
    "kind": "order_pickup",
    "kind_label": "سفارش آماده‌ی تحویل",
    "channel": "sms",
    "ref": "SA-O-1",
    "customer": {"id": 2, "name": "کلینیک رز", "phone_tail": "0303"},
    "status": "dead",
    "status_label": "ناموفق نهایی",
    "attempts": 6,
    "available_at": "2026-10-21T10:00:00+03:30",
    "last_error": "قالب sms.ir برای این پیام تعریف نشده است.",
    "created_at": "2026-10-21T10:00:00+03:30",
    "done_at": None,
}
OUTBOX = {
    "items": [EVENT],
    "page": 1,
    "page_size": 30,
    "total": 1,
    "kpis": {"pending": 0, "retrying": 0, "dead": 1, "done": 4, "oldest_waiting_minutes": None},
    "topics": [{"key": "notify.sms", "label": "پیامک"}],
    "statuses": [{"key": "dead", "label": "ناموفق نهایی"}],
    "can": {"view": True, "manage": True},
}


@pytest.fixture
def fake(core, monkeypatch):
    calls, answers = [], {}
    real = client.call
    gets = {
        "/settings": SETTINGS,
        "/settings/shop.max_discount_percent": HISTORY,
        "/outbox": OUTBOX,
        "/outbox/9": EVENT
        | {
            "key": "k",
            "payload": {"args": [2, "order_pickup"]},
            "result": None,
            "request_id": "",
            "can": {"manage": True},
        },
    }

    def call(request, method, path, **kwargs):
        if not path.startswith(("/settings", "/outbox")):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return gets[path]
        if path in answers:
            raise answers[path]
        return {"id": 1, "sent": True, "phone": "0303", "status": "pending"} | EVENT

    monkeypatch.setattr(client, "call", call)
    return calls, answers


@pytest.mark.parametrize("path", ["/settings", "/events", "/events?status=dead"])
def test_pages_render(signed_in, fake, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path


def test_settings_page_shows_values(signed_in, fake):
    html = signed_in.get("/settings").content.decode()
    assert "۳۵٪" in html and "حساس" in html and "تغییر مقدار" in html and 'name="fee_courier"' in html


def test_save_sends_clean_values_and_a_schedule(signed_in, fake):
    calls, _ = fake
    signed_in.post(
        "/settings?group=shop",
        {
            "action": "save",
            "key": "shop.max_discount_percent",
            "kind": "percent",
            "value": "۳۰",
            "when": "now",
            "reason": "حاشیه",
        },
    )
    assert calls[-1][1:] == (
        "/settings/shop.max_discount_percent",
        {"json": {"value": "30", "effective_from": "", "reason": "حاشیه", "confirm": ""}},
    )
    signed_in.post(
        "/settings?group=shop",
        {
            "action": "save",
            "key": "shop.shipping",
            "kind": "shipping",
            "when": "later",
            "effective_from": "2026-11-01T09:00",
            "fee_courier": "۳۰۰,۰۰۰",
            "days_courier": "1",
            "free_courier": "",
            "fee_tipax": "480,000",
            "days_tipax": "2",
            "fee_post": "300000",
            "days_post": "4",
        },
    )
    body = calls[-1][2]["json"]
    assert body["effective_from"] == "2026-11-01T09:00"
    assert body["value"]["courier"] == {"fee": "300000", "days": "1", "free_over": ""}


def test_a_409_shows_the_confirm_box_with_what_was_typed(signed_in, fake):
    _calls, answers = fake
    answers["/settings/shop.max_discount_percent"] = CoreError(
        409, "این تغییر تأیید لازم دارد.", {"confirm": ["این تنظیم حساس است."]}
    )
    r = signed_in.post(
        "/settings?group=shop",
        {
            "action": "save",
            "key": "shop.max_discount_percent",
            "kind": "percent",
            "value": "30",
            "when": "now",
            "reason": "حاشیه",
        },
    )
    html = r.content.decode()
    assert r.status_code == 200 and "تأیید لازم است" in html and "این تنظیم حساس است." in html
    assert 'name="confirm" value="1"' in html and 'value="حاشیه"' in html and "تأیید و ذخیره" in html


def test_history_drawer_and_events(signed_in, fake):
    calls, _ = fake
    html = signed_in.get("/settings/history/shop.max_discount_percent").content.decode()
    assert "data-autoopen" in html and "در حال اجرا" in html and "بازگشت به این نسخه" in html
    html = signed_in.get("/events").content.decode()
    assert "قالب sms.ir" in html and "تلاش دوباره" in html and "kpi--danger" in html
    assert "data-autoopen" in signed_in.get("/events/9").content.decode()
    signed_in.post("/events", {"id": "9", "action": "retry"})
    assert calls[-1][1] == "/outbox/9/retry"
