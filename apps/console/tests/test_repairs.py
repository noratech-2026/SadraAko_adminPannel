"""Back office «تعمیرات» (core proposal 008) against a fake core: every page renders, and forms send the right
calls (assignment, intake, quote lines, decision, parts from stock, delivery, repair review moderation)."""

import pytest

from apps.core_api import client

CAN = {
    k: True
    for k in (
        "create",
        "update",
        "assign",
        "triage",
        "transition",
        "close",
        "quote_view",
        "quote",
        "quote_update",
        "work_view",
        "work",
        "files_view",
        "files",
        "dashboard",
        "reviews",
        "all",
    )
}
ROW = {
    "id": 3,
    "code": "SA-R-ABC123",
    "status": "repairing",
    "status_label": "در حال تعمیر",
    "service_type": "repair",
    "service_label": "تعمیر",
    "problem_label": "نشتی آب",
    "priority": "high",
    "priority_label": "بالا",
    "discipline_label": "خنک‌کننده",
    "channel": "dropoff",
    "channel_label": "تحویل حضوری به کارگاه",
    "express": True,
    "coverage": "device_warranty",
    "coverage_label": "پوشش پیشین دستگاه",
    "model": {"id": 7, "name": "Soprano Titanium", "brand": "Alma Lasers", "slug": "soprano-titanium"},
    "serial": "STI-1",
    "customer": {"id": 2, "full_name": "سالن رز", "phone": "+989121000303"},
    "technician": {"id": 6, "full_name": "کارشناس فنی"},
    "sla_due_at": "2026-10-20T10:00:00+03:30",
    "sla": "ok",
    "quote_total": 8_900_000,
    "quote_status": "approved",
    "customer_waiting": True,
    "created_at": "2026-10-18T10:00:00+03:30",
    "closed_at": None,
}
QUOTE = {
    "id": 1,
    "version": 1,
    "status": "approved",
    "status_label": "تأییدشده",
    "labor_toman": 3_500_000,
    "parts_toman": 2_400_000,
    "fees_toman": 3_000_000,
    "discount_toman": 0,
    "total_toman": 8_900_000,
    "inspection_fee_toman": 1_500_000,
    "diagnosis": "اورینگ فرسوده",
    "estimated_days": 3,
    "valid_until": None,
    "sent_at": "2026-10-18T10:00:00+03:30",
    "decided_at": "2026-10-18T11:00:00+03:30",
    "decided_via": "online",
    "decided_via_label": "آنلاین",
    "decision_note": "",
    "lines": [
        {
            "kind": "labor",
            "kind_label": "اجرت",
            "title": "اجرت",
            "part": None,
            "quantity": 1,
            "unit_price_toman": 3_500_000,
            "amount_toman": 3_500_000,
            "covered": False,
        },
        {
            "kind": "part",
            "kind_label": "قطعه",
            "title": "فیلتر آب",
            "part": {"id": 9, "sku": "PT-F", "name_fa": "فیلتر آب"},
            "quantity": 1,
            "unit_price_toman": 2_400_000,
            "amount_toman": 2_400_000,
            "covered": False,
        },
    ],
}
DETAIL = {
    "ticket": ROW
    | {
        "device": {
            "id": 4,
            "passport_code": "SA-AAAA-BBBB-CCCC",
            "warranty_until": "2027-01-01",
            "nickname": "",
        },
        "answers": [{"label": "محل نشتی کجاست؟", "value": "هندپیس"}],
        "description": "آب می‌چکد",
        "discipline": "cooling",
        "team": "کارگاه تعمیرات",
        "visit_at": None,
        "address": "",
        "inbound_tracking": "",
        "received_at": "2026-10-18T10:30:00+03:30",
        "accessories": ["هندپیس"],
        "condition_note": "",
        "return_method_label": "",
        "return_tracking": "",
        "settlement_label": "",
        "settlement_ref": "",
        "close_reason": "",
        "warranty_until": None,
        "rework_of": None,
        "created_by": None,
        "paused": False,
        "customer_can_cancel": False,
        "track_url": "http://localhost:8100/repairs/track/SA-R-ABC123",
    },
    "flow": [
        {"key": "submitted", "label": "ثبت درخواست", "done": True},
        {"key": "repairing", "label": "در حال تعمیر", "done": False},
    ],
    "moves": [{"to": "waiting_parts", "label": "در انتظار قطعه"}, {"to": "testing", "label": "تست کیفیت"}],
    "quotes": [QUOTE],
    "approved_quote": 1,
    "open_quote": None,
    "stock": {"9": [{"warehouse": "کارگاه", "on_hand": 2}]},
    "work": [
        {
            "id": 1,
            "kind": "part_used",
            "kind_label": "قطعه‌ی مصرفی",
            "body": "تعویض فیلتر",
            "minutes": None,
            "test_passed": None,
            "part": {"id": 9, "sku": "PT-F", "name_fa": "فیلتر آب"},
            "quantity": 1,
            "warehouse": "کارگاه",
            "off_quote": False,
            "technician": "کارشناس فنی",
            "created_at": "2026-10-18T12:00:00+03:30",
        }
    ],
    "parts_used": [{"part": {"id": 9, "sku": "PT-F", "name_fa": "فیلتر آب"}, "net": 1}],
    "minutes": 45,
    "files": [
        {
            "id": 5,
            "kind": "serial",
            "kind_label": "برچسب سریال",
            "url": "http://localhost:8100/repairs/files/5?s=x",
            "is_video": False,
            "caption": "",
            "internal": False,
            "by_customer": True,
            "size": 10,
            "created_at": None,
        }
    ],
    "events": [
        {
            "id": 1,
            "kind": "message",
            "kind_label": "پیام",
            "from_label": "",
            "to_status": "",
            "to_label": "",
            "body": "کی آماده می‌شود؟",
            "internal": False,
            "by_customer": True,
            "who": "مشتری",
            "created_at": "2026-10-18T12:00:00+03:30",
        }
    ],
    "earlier": [],
    "review": None,
    "can": CAN,
}
META = {
    "statuses": [["repairing", "در حال تعمیر"]],
    "service_types": [["repair", "تعمیر"], ["overhaul", "اورهال"]],
    "problems": [["water_leak", "نشتی آب", "drop"]],
    "questions": {
        "water_leak": [
            {
                "key": "location",
                "label": "محل نشتی کجاست؟",
                "kind": "choice",
                "options": ["هندپیس"],
                "placeholder": "",
            }
        ]
    },
    "channels": [["dropoff", "تحویل حضوری"], ["onsite", "بازدید در محل"]],
    "disciplines": [["cooling", "خنک‌کننده"]],
    "priorities": [["high", "بالا"]],
    "coverages": [["none", "بدون پوشش خدمات"]],
    "return_methods": [["pickup", "تحویل حضوری"]],
    "settlements": [["cash", "نقدی"], ["warranty", "پوشش خدمات"]],
    "decided_via": [["phone", "تلفنی"]],
    "file_kinds": [["after", "بعد از تعمیر"]],
    "accessories": ["هندپیس", "پدال"],
    "personas": [["clinic_manager", "مدیر کلینیک"]],
    "board": [["triage", "تریاژ"], ["repairing", "در حال تعمیر"], ["rejected", "رد"]],
    "inspection_fee_toman": 1_500_000,
    "express_fee_toman": 3_000_000,
    "technicians": [{"id": 6, "full_name": "کارشناس فنی", "title": "لیزر", "team": "کارگاه"}],
    "warehouses": [{"id": 3, "name": "کارگاه", "kind": "workshop"}],
    "can": CAN,
}
REVIEW = {
    "id": 8,
    "ticket": {"id": 3, "code": "SA-R-ABC123", "model": "Soprano Titanium"},
    "customer": {"id": 2, "full_name": "سالن رز", "phone": "+989121000303"},
    "rating": 5,
    "body": "عالی بود",
    "status": "pending",
    "status_label": "در انتظار بررسی",
    "reject_reason": "",
    "reply": "",
    "moderated_by": None,
    "moderated_at": None,
    "created_at": "2026-10-18T10:00:00+03:30",
}
GETS = {
    "/repairs/overview": {
        "kpis": {
            "open": 3,
            "unassigned": 1,
            "awaiting": 1,
            "waiting_parts": 0,
            "ready": 1,
            "breached": 0,
            "delivered_30d": 2,
            "tat_days": 1.5,
        },
        "attention": [ROW | {"reason": "آماده‌ی تحویل"}],
        "load": [{"id": 6, "full_name": "کارشناس فنی", "open": 2, "late": 0}],
        "can": CAN,
    },
    "/repairs/meta": META,
    "/repairs/tickets": {"items": [ROW], "can": CAN},
    "/repairs/tickets/3": DETAIL,
    "/repairs/parts": {
        "items": [
            {
                "id": 9,
                "sku": "PT-F",
                "name_fa": "فیلتر آب",
                "category": "یدکی",
                "price_toman": 2_400_000,
                "stock": 5,
                "workshop": 2,
                "fits": True,
            }
        ]
    },
    "/repairs/customer-lookup": {
        "customer": {"id": 2, "full_name": "سالن رز", "phone": "+989121000303", "persona": "salon"},
        "devices": [{"id": 4, "model": "Soprano Titanium", "model_id": 7, "serial": "STI-1", "nickname": ""}],
        "open": [],
        "models": [{"id": 7, "name": "Soprano Titanium", "brand__name": "Alma Lasers"}],
    },
    "/repairs/reviews": {
        "items": [REVIEW],
        "counts": {"pending": 1, "published": 0, "rejected": 0},
        "can": {"reviews": True},
    },
}


@pytest.fixture
def rep(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith("/repairs"):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return GETS[path]
        if path == "/repairs/tickets":
            return {"id": 3, "code": "SA-R-ABC123"}
        return {"id": 3, "status": "repairing"}

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize(
    "path",
    [
        "/repairs",
        "/repairs/board",
        "/repairs/list",
        "/repairs/new",
        "/repairs/new?phone=09121000303",
        "/repairs/3",
        "/reviews?kind=repairs",
    ],
)
def test_repair_pages_render(signed_in, rep, path):
    assert signed_in.get(path).status_code == 200, path


def test_ticket_page_shows_quote_work_files_and_actions(signed_in, rep):
    html = signed_in.get("/repairs/3").content.decode()
    assert "۸,۹۰۰,۰۰۰ تومان" in html and "تست کیفیت" in html and "در انتظار قطعه" in html
    assert "repairs/files/5?s=x" in html and "کسر از انبار" in html and "کی آماده می‌شود؟" in html
    assert 'id="repair-parts"' in html and "tpl-quote-row" in html


def test_ticket_actions_send_the_right_calls(signed_in, rep):
    signed_in.post(
        "/repairs/3",
        {
            "action": "quote",
            "diagnosis": "اورینگ",
            "estimated_days": "۳",
            "line_kind": ["labor", "part", "labor"],
            "line_title": ["اجرت تعمیر", "", ""],
            "line_part": ["", "9", ""],
            "line_qty": ["1", "۲", "1"],
            "line_price": ["۳,۵۰۰,۰۰۰", "", ""],
            "line_covered": ["", "1", ""],
        },
    )
    _method, path, kw = rep[-1]
    assert path == "/repairs/tickets/3/quote" and kw["json"]["estimated_days"] == "3"
    assert kw["json"]["lines"] == [
        {
            "kind": "labor",
            "title": "اجرت تعمیر",
            "part_id": "",
            "quantity": "1",
            "unit_price_toman": "3500000",
            "covered": False,
        },
        {
            "kind": "part",
            "title": "",
            "part_id": "9",
            "quantity": "2",
            "unit_price_toman": "",
            "covered": True,
        },
    ]  # the empty third row is dropped
    signed_in.post(
        "/repairs/3", {"action": "intake", "accessories": ["هندپیس", "پدال"], "extra": "کیف، دفترچه"}
    )
    assert rep[-1][2]["json"]["accessories"] == ["هندپیس", "پدال", "کیف", "دفترچه"]
    signed_in.post("/repairs/3", {"action": "use-part", "part_id": "9", "quantity": "۱", "warehouse_id": "3"})
    assert rep[-1][1:] == (
        "/repairs/tickets/3/use-part",
        {"json": {"part_id": "9", "quantity": "1", "warehouse_id": "3", "note": ""}},
    )
    signed_in.post("/repairs/3", {"action": "move", "to": "testing"})
    assert rep[-1][1] == "/repairs/tickets/3/move" and rep[-1][2]["json"]["to"] == "testing"
    signed_in.post("/repairs/3", {"action": "deliver", "return_method": "pickup", "settlement": "cash"})
    assert rep[-1][1] == "/repairs/tickets/3/deliver" and rep[-1][2]["json"]["settlement"] == "cash"
    signed_in.post("/repairs/3", {"action": "hide-file", "file": "5"})
    assert rep[-1][1] == "/repairs/files/5/hide"
    assert signed_in.post("/repairs/3", {"action": "bogus"}).status_code == 404


def test_staff_intake_and_repair_review_moderation(signed_in, rep):
    r = signed_in.post(
        "/repairs/new",
        {
            "phone": "09121000303",
            "customer_id": "2",
            "device_id": "4",
            "service_type": "repair",
            "problem": "water_leak",
            "q_location": "هندپیس",
            "q_other": "",
            "channel": "dropoff",
            "express": "1",
        },
    )
    assert r.status_code == 302 and r["Location"] == "/repairs/3"
    body = next(kw["json"] for m, p, kw in rep if m == "POST" and p == "/repairs/tickets")
    assert body["answers"] == {"location": "هندپیس"} and body["express"] is True and body["device_id"] == "4"
    signed_in.post("/reviews?kind=repairs", {"kind": "repairs", "action": "publish", "review": "8"})
    assert rep[-1][1] == "/repairs/reviews/8/publish"
