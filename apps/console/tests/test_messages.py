"""Back office «پیام‌ها» (core proposal 014-A) against a fake core: the plan renders the timeline in order
(«قبل» ← رویداد ← «بعد»), the drawer has the editor, a save posts the fields (digits normalised), a 422
re-renders the page with the drawer open and the error, toggle / test / delete post the right calls, the log
renders statuses and exports CSV, the template checklist saves an ID, and an order page loads its messages
card."""

import pytest

from apps.core_api import client
from apps.core_api.client import CoreError


def rule(pk, name, summary, position, **kw):
    return {
        "id": pk,
        "event": "showroom.visit",
        "name": name,
        "builtin": "",
        "text": "صدرا آکو: {NAME} عزیز، وقت شما {DAY}.",
        "preview": "صدرا آکو: سارا محمدی عزیز، وقت شما شنبه ۱ آذر.",
        "parts": 1,
        "chars": 46,
        "category": "reminder",
        "category_label": "یادآوری",
        "timing": "before" if position < 0 else "after",
        "amount": 1,
        "unit": "days",
        "offset_minutes": 1440,
        "position": position,
        "send_at": "10:00",
        "summary": summary,
        "sms_template_id": 0,
        "is_active": True,
        "deletable": True,
        "locked_essential": False,
        "updated_at": None,
        "updated_by": "",
    } | kw


VISIT = {
    "key": "showroom.visit",
    "label": "وقت بازدید",
    "timed": True,
    "anchor_label": "وقت بازدید",
    "date_anchor": False,
    "variables": [{"name": "NAME", "label": "نام مشتری", "sample": "سارا محمدی"}],
    "rules": [
        rule(1, "یادآوری فردا", "۱ روز قبل از وقت بازدید، ساعت ۱۰:۰۰", -1440),
        rule(2, "ممنون از بازدید", "۱ روز بعد از وقت بازدید، ساعت ۱۰:۰۰", 1440, is_active=False),
    ],
}
PLAN = {
    "families": [
        {
            "key": "showroom",
            "label": "شوروم",
            "icon": "calendar",
            "events": [VISIT],
            "active": 1,
            "no_template": 1,
        },
        {
            "key": "shop",
            "label": "قطعات و سفارش",
            "icon": "cart",
            "events": [],
            "active": 0,
            "no_template": 0,
        },
    ],
    "can": {"manage": True, "update": True},
    "categories": [],
    "units": [],
}
DETAIL = {
    "rule": VISIT["rules"][0],
    "event": VISIT | {"family": "showroom"},
    "history": [],
    "can": {"manage": True},
}
LOG = {
    "items": [
        {
            "id": 7,
            "at": "2026-10-22T10:00:00+03:30",
            "created_at": "2026-10-22T10:00:00+03:30",
            "channel": "sms",
            "status": "sent",
            "status_label": "ارسال شد",
            "rule": {"id": 1, "name": "یادآوری فردا"},
            "event": {"key": "showroom.visit", "label": "وقت بازدید", "family": "showroom"},
            "customer": {"id": 2, "name": "کلینیک رز", "phone": "…0303"},
            "ref": "SA-A-1",
            "text": "صدرا آکو: یادآوری وقت فردا",
            "reason": "",
            "error": "",
            "attempts": 1,
        },
        {
            "id": 8,
            "at": "2026-10-22T11:00:00+03:30",
            "created_at": "2026-10-22T09:00:00+03:30",
            "channel": "auto",
            "status": "skipped",
            "status_label": "لغو خودکار",
            "rule": {"id": 2, "name": "ممنون از بازدید"},
            "event": None,
            "customer": None,
            "ref": "SA-A-1",
            "text": "",
            "reason": "وقت لغو شده است.",
            "error": "",
            "attempts": 1,
        },
    ],
    "page": 1,
    "page_size": 30,
    "total": 2,
    "kpis": {"sent_today": 1, "failed_week": 0, "scheduled": 3, "skipped_week": 1},
    "families": [{"key": "showroom", "label": "شوروم"}],
    "statuses": [{"key": "sent", "label": "ارسال شد"}],
    "can_retry": True,
}


@pytest.fixture
def fake(core, monkeypatch):
    calls, answers = [], {}
    real = client.call

    def call(request, method, path, **kwargs):
        if not path.startswith("/messages"):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "POST" and path in answers:
            raise answers[path]
        if method == "GET":
            if path == "/messages/log" and kwargs.get("params", {}).get("export") == "1":
                return {"items": LOG["items"], "capped": False}
            return {
                "/messages/plan": PLAN,
                "/messages/rules/1": DETAIL,
                "/messages/rules/new": {"event": VISIT | {"family": "showroom"}},
                "/messages/log": LOG,
                "/messages/for": {"items": LOG["items"]},
            }[path]
        return {"sent": True, "phone": "0303"}

    monkeypatch.setattr(client, "call", call)
    return calls, answers


@pytest.mark.parametrize(
    "path", ["/messages", "/messages?family=shop", "/messages/log", "/messages/templates"]
)
def test_pages_render(signed_in, fake, path):
    assert signed_in.get(path).status_code == 200, path


def test_timeline_order_and_drawer(signed_in, fake):
    html = signed_in.get("/messages").content.decode()
    before, anchor, after = (
        html.index("یادآوری فردا"),
        html.index("msg-anchor"),
        html.index("ممنون از بازدید"),
    )
    assert (
        before < anchor < after
        and "is-off" in html
        and "بدون قالب" in html
        and 'id="ev-showroom-visit"' in html
    )
    drawer = signed_in.get("/messages/rules/1?family=showroom").content.decode()
    assert "data-msg-editor" in drawer and "data-autoopen" in drawer and "قبل از وقت بازدید" in drawer
    assert "ارسال آزمایشی به شماره‌ی من" in drawer and 'data-insert="NAME"' in drawer
    new = signed_in.get("/messages/rules/new?event=showroom.visit").content.decode()
    assert "پیام تازه" in new and 'value="before" checked' in new


def test_save_error_toggle_test_delete(signed_in, fake):
    calls, answers = fake
    form = {
        "action": "save",
        "id": "1",
        "event": "showroom.visit",
        "family": "showroom",
        "name": "یادآوری",
        "text": "صدرا آکو: {NAME}",
        "category": "reminder",
        "timing": "before",
        "amount": "۲",
        "unit": "days",
        "send_at": "10:00",
        "sms_template_id": "۱۲۳",
        "is_active": "1",
    }
    signed_in.post("/messages?family=showroom", form)
    body = calls[-1][2]["json"]
    assert calls[-1][1] == "/messages/rules/1" and body["amount"] == "2" and body["sms_template_id"] == "123"
    answers["/messages/rules/1"] = CoreError(
        422, "این متغیرها در این رویداد نیست: SECRET", {"text": "SECRET"}
    )
    html = signed_in.post("/messages?family=showroom", form | {"text": "{SECRET}"}).content.decode()
    assert "data-autoopen" in html and "این متغیرها در این رویداد نیست" in html and "{SECRET}" in html
    del answers["/messages/rules/1"]
    signed_in.post("/messages", {"action": "test", "id": "1", "event": "showroom.visit"})
    assert calls[-1][1] == "/messages/rules/1/test"
    signed_in.post("/messages", {"action": "toggle", "id": "1", "event": "showroom.visit"})
    assert calls[-1][1] == "/messages/rules/1" and calls[-1][2]["json"]["is_active"] == "0"
    signed_in.post("/messages", {"action": "delete", "id": "2", "event": "showroom.visit"})
    assert calls[-1][1] == "/messages/rules/2/delete"


def test_log_csv_templates_and_object_card(signed_in, fake):
    calls, _ = fake
    html = signed_in.get("/messages/log").content.decode()
    assert "ارسال شد" in html and "وقت لغو شده است." in html and 'data-open-drawer="msg-7"' in html
    csv = signed_in.get("/messages/log?export=csv")
    assert csv["Content-Type"].startswith("text/csv") and "یادآوری فردا" in csv.content.decode("utf-8-sig")
    page = signed_in.get("/messages/templates").content.decode()
    assert "بدون قالب (۱)" in page and "کپی متن برای sms.ir" in page
    signed_in.post("/messages/templates", {"id": "1", "action": "save", "sms_template_id": "۴۵۶"})
    assert calls[-1][1] == "/messages/rules/1" and calls[-1][2]["json"]["sms_template_id"] == "456"
    card = signed_in.get("/messages/for?ref=SA-A-1&label=وقت&mt=1").content.decode()
    assert 'id="messages"' in card and "mt-4" in card and "یادآوری فردا" in card
