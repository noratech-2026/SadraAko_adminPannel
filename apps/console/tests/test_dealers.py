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
        "can": CAN,
    },
    "/devices/sale-corrections": {
        **PAGE,
        "items": [CORRECTION],
        "statuses": [["pending", "در انتظار بررسی"], ["approved", "تأییدشده"]],
    },
}


@pytest.fixture
def net(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith(("/network", "/devices/shipments", "/devices/sale")):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return GETS[path]
        if path == "/network/dealers":
            return {"code": "SA-D-0002"}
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
    ],
)
def test_pages_render(signed_in, net, path, text):
    r = signed_in.get(path)
    assert r.status_code == 200, path
    assert text in r.content.decode(), path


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
