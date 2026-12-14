"""Back office «شبکه‌ی نمایندگی» (core proposal 020, phase 2) against a fake core: every tab and detail page
renders, and the forms send the right calls."""

import pytest

from apps.core_api import client

CAN = {
    "manage": True,
    "contracts": True,
    "approve": True,
    "ship": True,
    "sales": True,
    "correct": True,
    "deliver": True,
    "register": True,
    "resolve": True,
}
PAGE = {"page": 1, "page_size": 25, "total": 1, "can": CAN}
CHOICES = {
    "kinds": [["natural", "حقیقی"], ["legal", "حقوقی"]],
    "roles": [["manager", "مدیر نمایندگی"], ["seller", "کارشناس فروش"], ["technician", "کارشناس فنی"]],
    "contract_statuses": [["draft", "پیش‌نویس"], ["active", "فعال"]],
    "note_statuses": [["held", "نزد ستاد"], ["returned", "برگشت داده شد"]],
    "province_choices": ["گیلان", "تهران"],
}
CONTRACT = {
    "number": "1405-NET-001",
    "dealer": "SA-D-0001",
    "dealer_name": "شرکت آزمایشی شمال",
    "province": "گیلان",
    "covers_sales": True,
    "covers_service": True,
    "starts_on": "2026-03-21",
    "ends_on": "2027-03-21",
    "days_left": 98,
    "membership_fee_toman": 500000000,
    "arbiter": "",
    "required_sellers": 1,
    "required_technicians": 1,
    "staff_short_since": "2026-12-01",
    "status": "draft",
    "status_label": "پیش‌نویس",
    "status_reason": "",
    "signed_file_url": "",
    "notes": [
        {"id": 3, "number": "N-77", "amount_toman": 1000, "status": "held", "status_label": "نزد ستاد"}
    ],
}
MEMBER = {
    "id": 5,
    "dealer": "SA-D-0001",
    "dealer_name": "شرکت آزمایشی شمال",
    "full_name": "فروشنده‌ی آزمایشی",
    "phone": "09120000001",
    "role": "seller",
    "role_label": "کارشناس فروش",
    "national_code": "0012345679",
    "approved": False,
    "approved_at": None,
    "started_on": "2026-12-01",
    "ended_on": None,
    "end_reason": "",
}
SALE = {
    "code": "SA-S-7K4M2Q",
    "label": "SA-L-7K4M-2QXP",
    "model": "Soprano Titanium",
    "serial": "STI-1",
    "dealer": "SA-D-0001",
    "dealer_name": "شرکت آزمایشی شمال",
    "seller": "فروشنده‌ی آزمایشی",
    "buyer_name": "خریدار آزمایشی",
    "buyer_phone": "09120000002",
    "buyer_province": "تهران",
    "sold_on": "2026-12-10",
    "out_of_province": True,
    "is_current": True,
    "delivered_at": None,
    "delivery_late": None,
    "delivery_due": "2026-12-12T10:00:00+03:30",
    "created_at": "2026-12-10T10:00:00+03:30",
    "buyer_first_name": "خریدار",
    "buyer_last_name": "آزمایشی",
    "unit_id": 41,
    "unit_status": "ready",
    "unit_status_label": "ثبت‌شده، آماده‌ی ارسال",
    "step_due_at": None,
    "overdue": False,
}
CORRECTION = {
    "id": 9,
    "sale": "SA-S-7K4M2Q",
    "requested_by": "فروشنده‌ی آزمایشی",
    "requested_at": "2026-12-11T10:00:00+03:30",
    "reason": "استان اشتباه",
    "proposed": {"buyer_province": "گیلان"},
    "status": "pending",
    "status_label": "در انتظار بررسی",
    "decided_by": "",
    "decision_note": "",
    "new_sale": None,
}
SHIPMENT = {
    "code": "SA-SH-AB12CD",
    "dealer": "SA-D-0001",
    "dealer_name": "شرکت آزمایشی شمال",
    "direction": "to_dealer",
    "direction_label": "ارسال به نمایندگی",
    "status": "sent",
    "status_label": "ارسال‌شده",
    "sent_at": "2026-12-09T10:00:00+03:30",
    "sent_by": "انبار",
    "completed_at": None,
    "note": "",
    "units": 2,
    "received": 1,
}
DEALERS = [{"code": "SA-D-0001", "name": "شرکت آزمایشی شمال"}]
HANDOVER = {  # core 021
    "stage": "dealer",
    "stage_label": "تحویل به نمایندگی",
    "outcome": "mismatch",
    "outcome_label": "مغایرت دارد",
    "items": ["سریال"],
    "note": "سریال روی بدنه فرق دارد",
    "photo_url": "",
    "phone": "0912***0001",
    "by": "فروشنده‌ی آزمایشی",
    "late": False,
    "created_at": "2026-12-11T10:00:00+03:30",
}
ISSUE = {
    "code": "SA-M-4KQ7PX",
    "status": "open",
    "status_label": "باز",
    "resolution": "",
    "resolution_label": "",
    "resolution_note": "",
    "resolved_by": "",
    "resolved_at": None,
    "created_at": "2026-12-11T10:00:00+03:30",
    "label": "SA-L-7K4M-2QXP",
    "model": "Soprano Titanium",
    "serial": "STI-1",
    "imed_uid": "12345678901234567890",
    "dealer_name": "شرکت آزمایشی شمال",
    "sale": "SA-S-7K4M2Q",
    "buyer_name": "خریدار آزمایشی",
    "handover": HANDOVER,
}
GETS = {
    "/network/dealers": {
        **PAGE,
        **CHOICES,
        "agencies": [{"id": 1, "name": "شوروم رشت"}],
        "items": [
            {
                "code": "SA-D-0001",
                "kind": "legal",
                "kind_label": "حقوقی",
                "name": "شرکت آزمایشی شمال",
                "mobile": "09120000000",
                "provinces": ["گیلان"],
                "members": 2,
                "stock": 3,
            }
        ],
    },
    "/network/dealers/SA-D-0001": {
        "code": "SA-D-0001",
        "kind": "legal",
        "kind_label": "حقوقی",
        "name": "شرکت آزمایشی شمال",
        "mobile": "09120000000",
        "national_id": "10100000001",
        "registration_no": "",
        "father_name": "",
        "ceo_name": "مدیر آزمایشی",
        "ceo_title": "مدیرعامل",
        "office_address": "رشت",
        "workshop_address": "",
        "postal_code": "4133000000",
        "email": "",
        "phone": "",
        "agency_id": None,
        "agency": "",
        "stock": 3,
        "staff": {"sellers": 1, "technicians": 0},
        "contracts": [CONTRACT],
        "members": [MEMBER],
        "can": CAN,
        "agencies": [],
        **CHOICES,
    },
    "/network/contracts": {
        **PAGE,
        **CHOICES,
        "items": [CONTRACT],
        "board": [{"province": "گیلان", "sales": "شرکت آزمایشی شمال", "service": None}],
    },
    "/network/members": {**PAGE, "items": [MEMBER]},
    "/devices/shipments": {**PAGE, "items": [SHIPMENT], "dealers": DEALERS},
    "/devices/shipments/SA-SH-AB12CD": {
        **SHIPMENT,
        "can": CAN,
        "lines": [
            {
                "label": "SA-L-7K4M-2QXP",
                "model": "Soprano",
                "serial": "STI-1",
                "received_at": None,
                "received_by": "",
            }
        ],
    },
    "/devices/sales": {
        **PAGE,
        "items": [SALE],
        "dealers": DEALERS,
        "provinces": ["گیلان"],
        "pending_corrections": 1,
        "stages": {
            "ready": 1,
            "dealer": 0,
            "at_dealer": 0,
            "customer": 0,
            "disputed": 1,
            "active": 0,
            "overdue": 0,
        },
        "open_issues": 1,
    },
    "/devices/sales/SA-S-7K4M2Q": {
        **SALE,
        "buyer_national_code": "0012345679",
        "buyer_clinic": "",
        "contract": "1405-NET-001",
        "invoice_url": "https://core/files/020/invoice/1?s=x",
        "delivery": None,
        "replaced_by": None,
        "history": [],
        "corrections": [CORRECTION],
        "handovers": [HANDOVER],
        "can": CAN,
    },
    "/devices/sales/options": {
        "models": [{"id": 3, "name": "Soprano Titanium", "name_fa": "", "brand__name": "Alma"}],
        "dealers": [
            {
                "code": "SA-D-0001",
                "name": "شرکت آزمایشی شمال",
                "province": "گیلان",
                "sellers": [
                    {"id": 77, "name": "فروشنده‌ی آزمایشی", "role": "کارشناس فروش", "phone": "09120000001"}
                ],
            }
        ],
        "provinces": ["گیلان", "تهران"],
        "can": CAN,
    },
    "/devices/issues": {**PAGE, "items": [ISSUE], "can": CAN},
    "/devices/issues/SA-M-4KQ7PX": {
        **ISSUE,
        "current_sale": {**SALE, "buyer_national_code": "0012345679", "buyer_clinic": "", "seller_id": 77},
        "resolutions": [["corrected", "اصلاح"], ["relabelled", "برچسب تازه"], ["rejected", "رد ادعا"]],
        "provinces": ["گیلان", "تهران"],
        "can": CAN,
    },
    "/devices/sale-corrections": {
        **PAGE,
        "items": [CORRECTION],
        "statuses": [["pending", "در انتظار بررسی"], ["approved", "تأییدشده"]],
    },
}

# phase 3: activations, reports, scan alerts
REPORT = {
    "code": "SA-R-9WXT2M",
    "kind": "counterfeit",
    "kind_label": "برچسب یا دستگاه مشکوک به جعل",
    "status": "new",
    "status_label": "تازه",
    "label": "SA-L-0000-0000",
    "label_known": False,
    "model": "",
    "passport": "",
    "dealer": None,
    "dealer_name": "",
    "reporter_name": "گزارش‌دهنده‌ی آزمایشی",
    "reporter_phone": "09140000001",
    "signed_in": False,
    "city": "رشت",
    "created_at": "2026-12-12T10:00:00+03:30",
    "decided_at": None,
}
GETS |= {
    "/devices/activations": {
        **PAGE,
        "dealers": DEALERS,
        "items": [
            {
                "label": "SA-L-7K4M-2QXP",
                "model": "Soprano Titanium",
                "serial": "STI-1",
                "passport": "SA-AAAA-BBBB-CCCC",
                "sale": "SA-S-7K4M2Q",
                "dealer": "SA-D-0001",
                "dealer_name": "شرکت آزمایشی شمال",
                "customer": "مالک آزمایشی",
                "customer_phone": "09120000002",
                "warranty_from": "2026-12-10",
                "warranty_until": "2027-12-10",
                "warranty_months": 12,
                "activated_at": "2026-12-11T10:00:00+03:30",
            }
        ],
    },
    "/devices/reports": {
        **PAGE,
        "items": [REPORT],
        "open": 1,
        "kinds": [{"key": "counterfeit", "label": "جعل"}],
        "statuses": [{"key": "new", "label": "تازه"}, {"key": "confirmed", "label": "تأیید شد"}],
    },
    "/devices/reports/SA-R-9WXT2M": {
        **REPORT,
        "description": "سریال بدنه با صفحه فرق داشت",
        "decision_note": "",
        "decided_by": "",
        "photo_url": None,
        "ip_prefix": "5.6.7.x",
        "scans": [],
        "can": {"decide": True, "unlock": True, "void": True},
    },
    "/devices/alerts": {
        "items": [
            {
                "kind": "pin",
                "title": "کد پیامکی اشتباه پیاپی",
                "detail": "۳ کد اشتباه در ۲۴ ساعت",
                "count": 5,
                "last": "2026-12-12T10:00:00+03:30",
                "label": "SA-L-7K4M-2QXP",
                "label_status": "bound",
                "locked_until": None,
                "model": "Soprano Titanium",
                "serial": "STI-1",
                "unit_status": "sold",
            }
        ],
        "total": 1,
        "page": 1,
        "page_size": 1,
        "can": {"unlock": True, "void": True},
    },
}
PHASE_PATHS = (
    "/network",
    "/devices/shipments",
    "/devices/sale",
    "/devices/activations",
    "/devices/reports",
    "/devices/alerts",
    "/devices/labels/",
    "/devices/units/",
    "/devices/issues",
)


LABEL = {"number": "SA-L-9QWE-RTY1", "url": "https://x/q/" + "T" * 26, "qr_svg": "<svg></svg>"}


@pytest.fixture
def net(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith(PHASE_PATHS):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return GETS[path]
        if path == "/network/dealers":
            return {"code": "SA-D-0002"}
        if path == "/devices/sales":
            return {"sale": SALE, "label": {**LABEL}, "once": True}
        if path.endswith("/resolve") and kwargs["json"]["resolution"] == "relabelled":
            return {"issue": {**ISSUE, "status": "resolved"}, "label": {**LABEL}, "once": True}
        return {}

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("/dealers", "شرکت آزمایشی شمال"),
        ("/dealers?tab=contracts", "1405-NET-001"),
        ("/dealers?tab=members", "فروشنده‌ی آزمایشی"),
        ("/dealers?tab=shipments", "SA-SH-AB12CD"),
        ("/dealers?tab=sales", "بیرون از استان"),
        ("/dealers?tab=corrections", "استان خریدار"),
        ("/dealers/SA-D-0001", "کمبود نیرو"),
        ("/dealers/shipments/SA-SH-AB12CD", "منتظر اسکن"),
        ("/dealers/sales/SA-S-7K4M2Q", "0012345679"),
        ("/dealers?tab=activations", "مالک آزمایشی"),
        ("/dealers?tab=reports", "SA-R-9WXT2M"),
        ("/dealers?tab=alerts", "کد پیامکی اشتباه پیاپی"),
        ("/dealers?tab=sales&stage=ready", "ارسال شد"),
        ("/dealers?tab=issues", "SA-M-4KQ7PX"),
        ("/dealers/issues/SA-M-4KQ7PX", "سریال روی بدنه فرق دارد"),
        ("/dealers/sales/new", "فروشنده‌ی آزمایشی"),
        ("/dealers/reports/SA-R-9WXT2M", "سریال بدنه با صفحه فرق داشت"),
    ],
)
def test_pages_render(signed_in, net, path, text):
    r = signed_in.get(path)
    assert r.status_code == 200, path
    assert text in r.content.decode(), path


@pytest.mark.parametrize(
    ("tab", "path"),
    [
        ("members", "/network/members"),
        ("corrections", "/devices/sale-corrections"),
        ("reports", "/devices/reports"),
        ("alerts", "/devices/alerts"),
    ],
)
def test_empty_tabs_render(signed_in, net, monkeypatch, tab, path):
    """Each empty list shows its empty state (the art file must exist; «check» did not)."""
    key = next(k for k in GETS if k.startswith(path))
    monkeypatch.setitem(GETS, key, GETS[key] | {"items": [], "total": 0})
    r = signed_in.get(f"/dealers?tab={tab}")
    assert r.status_code == 200, tab


def test_unknown_tab_is_404(signed_in, net):
    assert signed_in.get("/dealers?tab=nope").status_code == 404


def test_forms_send_the_right_calls(signed_in, net):
    r = signed_in.post(
        "/dealers", {"action": "create_dealer", "kind": "legal", "name": "x", "mobile": "0912"}
    )
    assert r.status_code == 302 and r["Location"] == "/dealers/SA-D-0002"
    assert net[-1][:2] == ("POST", "/network/dealers") and net[-1][2]["json"]["kind"] == "legal"
    signed_in.post(
        "/dealers?tab=shipments",
        {
            "action": "ship",
            "dealer": "SA-D-0001",
            "label_numbers": "SA-L-AAAA-BBBB\nSA-L-CCCC-DDDD",
            "direction": "to_dealer",
        },
    )
    assert net[-1][2]["json"]["label_numbers"] == ["SA-L-AAAA-BBBB", "SA-L-CCCC-DDDD"]
    signed_in.post("/dealers?tab=members", {"action": "approve_member", "id": "5"})
    assert net[-1][:2] == ("POST", "/network/members/5/approve")
    signed_in.post("/dealers?tab=corrections", {"action": "decide", "id": "9", "approve": "1", "note": ""})
    assert net[-1] == ("POST", "/devices/sale-corrections/9/decide", {"json": {"approve": True, "note": ""}})
    signed_in.post(
        "/dealers/SA-D-0001", {"action": "contract_status", "number": "1405-NET-001", "status": "active"}
    )
    assert net[-1] == (
        "POST",
        "/network/contracts/1405-NET-001/status",
        {"json": {"status": "active", "reason": ""}},
    )
    signed_in.post(
        "/dealers/SA-D-0001",
        {"action": "create_contract", "number": "N-2", "province": "گیلان", "covers_sales": "1"},
    )
    _, path, kwargs = net[-1]
    assert path == "/network/contracts" and kwargs["data"]["covers_sales"] == "true"
    assert kwargs["data"]["covers_service"] == "false" and kwargs["data"]["dealer"] == "SA-D-0001"
    signed_in.post(
        "/dealers/SA-D-0001",
        {
            "action": "add_member",
            "phone": "09120000003",
            "full_name": "x",
            "role": "technician",
            "national_code": "1",
        },
    )
    assert net[-1][2]["json"]["dealer"] == "SA-D-0001"


def test_phase3_forms_send_the_right_calls(signed_in, net):
    r = signed_in.post(
        "/dealers/reports/SA-R-9WXT2M",
        {"action": "decide_report", "code": "SA-R-9WXT2M", "decision": "reject", "note": "نادرست"},
    )
    assert r["Location"] == "/dealers/reports/SA-R-9WXT2M"
    assert net[-1] == (
        "POST",
        "/devices/reports/SA-R-9WXT2M/decide",
        {"json": {"decision": "reject", "note": "نادرست"}},
    )


# core 021: HQ pre-registers the sale, ships it, and resolves handover mismatches


def test_preregister_prints_the_label_once(signed_in, net):
    r = signed_in.post(
        "/dealers/sales/new",
        {
            "buyer_first_name": "مریم",
            "buyer_last_name": "آزمایشی",
            "buyer_national_code": "0012345679",
            "buyer_phone": "09120000002",
            "buyer_province": "گیلان",
            "model_id": "3",
            "serial": "STI-9",
            "imed_uid": "12345678901234567890",
            "sold_on": "2026-12-14",
            "seller": "SA-D-0001|77",
        },
    )
    method, path, kwargs = net[-1]
    assert (method, path) == ("POST", "/devices/sales") and kwargs["files"] is None
    assert kwargs["data"]["dealer"] == "SA-D-0001" and kwargs["data"]["seller_id"] == "77"
    assert "buyer_clinic" not in kwargs["data"] and "seller" not in kwargs["data"]
    body = r.content.decode()
    assert r["Cache-Control"] == "no-store" and "SA-L-9QWE-RTY1" in body and "SA-S-7K4M2Q" in body
    assert "کارت فعال‌سازی" not in body


def test_ship_and_resolve_send_the_right_calls(signed_in, net):
    signed_in.post("/dealers?tab=sales&stage=ready", {"action": "ship_unit", "unit_id": "41"})
    assert net[-1][:2] == ("POST", "/devices/units/41/ship")
    r = signed_in.post(
        "/dealers/issues/SA-M-4KQ7PX",
        {"resolution": "corrected", "note": "سریال اصلاح شد", "c_serial": "STI-2", "c_buyer_phone": ""},
    )
    assert r["Location"] == "/dealers/issues/SA-M-4KQ7PX"
    assert net[-1] == (
        "POST",
        "/devices/issues/SA-M-4KQ7PX/resolve",
        {"json": {"resolution": "corrected", "note": "سریال اصلاح شد", "changes": {"serial": "STI-2"}}},
    )
    r = signed_in.post("/dealers/issues/SA-M-4KQ7PX", {"resolution": "relabelled", "note": "برچسب خراب"})
    assert r.status_code == 200 and "SA-L-9QWE-RTY1" in r.content.decode()
