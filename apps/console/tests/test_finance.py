"""Back office «مالی و حسابداری» (core proposal 009) against a fake core: every page renders, the editor posts
lines and the buyer identity, invoice actions and receipts send the right calls, exports stream the file,
and the finance card on the customer page."""

import pytest

from apps.core_api import client

CAN = dict.fromkeys(
    [
        "view",
        "create",
        "update",
        "payments",
        "reconcile",
        "cheques",
        "cheques_manage",
        "moadian",
        "moadian_submit",
        "export",
        "reports",
        "credit",
        "settings",
    ],
    True,
)
SUB = {
    "attempt": 1,
    "state": "rejected",
    "state_label": "رد شد",
    "tax_id": "A1TEST0532200000000075",
    "reference": "",
    "errors": [{"code": "goods_id", "message": "ردیف ۱: شناسه‌ی کالا ندارد.", "fix": "در تنظیمات ثبت کنید."}],
    "buyer_reaction": "",
    "backend": "fake",
    "created_at": "2026-10-19T10:00:00+03:30",
    "sent_at": None,
    "answered_at": "2026-10-19T10:01:00+03:30",
}
ROW = {
    "id": 7,
    "number": "SA-1405-00007",
    "status": "issued",
    "subject": "original",
    "subject_label": "اصلی",
    "type": 2,
    "customer": {"id": 2, "name": "کلینیک رز", "phone": "+989121000303"},
    "buyer_name": "کلینیک رز",
    "order": "SA-O-ABC123",
    "ticket": None,
    "issued_at": "2026-10-19T10:00:00+03:30",
    "created_at": "2026-10-19T10:00:00+03:30",
    "total": 2_200_000,
    "vat": 200_000,
    "paid": True,
    "due": 0,
    "requested": False,
    "moadian": SUB,
}
LINE = {
    "row": 1,
    "kind": "part",
    "kind_label": "قطعه و مصرفی",
    "description": "عینک محافظ",
    "part_id": 9,
    "device_model_id": None,
    "tax_category": "parts",
    "tax_category_name": "قطعات و لوازم مصرفی",
    "goods_id": "",
    "unit_label": "عدد",
    "quantity": "2",
    "unit_price": 1_100_000,
    "gross": 2_200_000,
    "discount": 0,
    "net": 2_000_000,
    "vat_percent": "10",
    "vat": 200_000,
    "total": 2_200_000,
}
RECEIPT = {
    "id": 1,
    "code": "SA-RC-AB12CD34",
    "method": "cheque",
    "method_label": "چک",
    "amount": 2_200_000,
    "reference": "",
    "received_on": "2026-10-19",
    "status": "valid",
    "status_label": "معتبر",
    "cancel_reason": "",
    "note": "",
    "by": "حسابدار",
    "customer": {"id": 2, "name": "کلینیک رز"},
    "invoice": {"id": 7, "number": "SA-1405-00007"},
    "order": None,
    "ticket": None,
    "cheque": {
        "id": 3,
        "sayad_id": "1234567890123456",
        "bank": "ملت",
        "branch": "",
        "holder_name": "کلینیک رز",
        "due_on": "2026-11-01",
        "status": "received",
        "status_label": "دریافت شد",
        "next": [{"key": "deposited", "label": "به بانک سپرده شد"}, {"key": "returned", "label": "عودت شد"}],
        "note": "",
    },
}
DETAIL = ROW | {
    "buyer": {
        "kind": "consumer",
        "kind_label": "مصرف‌کننده‌ی نهایی",
        "name": "کلینیک رز",
        "national_id": "",
        "economic_no": "",
        "postal_code": "",
        "address": "",
        "phone": "+989121000303",
    },
    "seller": {
        "name": "صدرا آکو",
        "national_id": "",
        "economic_no": "",
        "postal_code": "",
        "address": "",
        "phone": "",
        "branch_code": "",
    },
    "note": "",
    "reason": "",
    "corrects": None,
    "corrections": [],
    "standing": True,
    "list_total": 2_200_000,
    "discount": 0,
    "net": 2_000_000,
    "words": "دو میلیون و دویست هزار",
    "lines": [LINE],
    "receipts": [RECEIPT],
    "received": 2_200_000,
    "submissions": [SUB],
    "deadline": {"days": 8, "warn": True, "late": False},
    "buyer_request": {
        "kind": "person",
        "name": "سارا",
        "national_id": "0499370899",
        "postal_code": "1234567890",
    },
    "buyer_requested_at": "2026-10-19T11:00:00+03:30",
    "device": None,
    "can": CAN,
}
DRAFT = DETAIL | {
    "id": 8,
    "number": None,
    "status": "draft",
    "issued_at": None,
    "submissions": [],
    "receipts": [],
    "received": 0,
}
CATS = [
    {
        "key": "parts",
        "name": "قطعات و لوازم مصرفی",
        "kind": "goods",
        "goods_id": "",
        "unit_label": "عدد",
        "is_active": True,
        "rate": "10",
        "rates": [{"percent": "10", "valid_from": "2025-03-21", "note": ""}],
    }
]
SETTINGS = {
    "categories": CATS,
    "accounts": [{"key": "vat_payable", "name": "مالیات و عوارض ارزش افزوده‌ی فروش", "code": ""}],
    "part_categories": [{"id": 1, "name": "مصرفی", "tax_category": ""}],
    "device_categories": [{"id": 1, "name": "لیزر", "tax_category": "devices"}],
    "missing_parts": [],
    "models": [{"id": 1, "name": "Soprano Titanium", "goods_id": ""}],
    "seller": DETAIL["seller"],
    "locked_until": "",
    "line_kinds": [
        {"key": "device", "label": "دستگاه"},
        {"key": "part", "label": "قطعه و مصرفی"},
        {"key": "service", "label": "خدمت"},
    ],
    "can": CAN,
}
TOTALS = {"list_total": 0, "discount": 0, "net": 2_000_000, "vat": 200_000, "total": 2_200_000, "returns": 0}
GETS = {
    "/finance/dashboard": {
        "today": TOTALS,
        "month": TOTALS,
        "quarter": TOTALS | {"label": "پاییز 1405"},
        "receivable": 5_000_000,
        "overdue": 1_000_000,
        "queue": 2,
        "rejected": [ROW],
        "near_deadline": [ROW | {"days": 8}],
        "cheques_soon": [RECEIPT["cheque"] | {"amount": 2_200_000, "customer": "کلینیک رز"}],
        "bounced": [],
        "unreconciled": 3,
        "uninvoiced": 1,
        "requests": 1,
        "day_closed": False,
        "can": CAN,
    },
    "/finance/invoices": {"items": [ROW], "count": 1, "page": 1, "pages": 1, "requests": [ROW], "can": CAN},
    "/finance/invoices/7": DETAIL,
    "/finance/invoices/8": DRAFT,
    "/finance/uninvoiced": {
        "orders": [
            {
                "id": 5,
                "code": "SA-O-OLD",
                "customer": "کلینیک رز",
                "total": 900_000,
                "paid_at": "2026-10-01T10:00:00+03:30",
                "status": "تحویل شد",
            }
        ],
        "tickets": [],
        "can": CAN,
    },
    "/finance/receipts": {
        "items": [RECEIPT],
        "methods": [{"key": "cash", "label": "نقدی"}, {"key": "cheque", "label": "چک"}],
        "can": CAN,
    },
    "/finance/cheques": {
        "items": [
            RECEIPT["cheque"]
            | {
                "amount": 2_200_000,
                "customer": {"id": 2, "name": "کلینیک رز"},
                "invoice": "SA-1405-00007",
                "invoice_id": 7,
            }
        ],
        "statuses": [
            {"key": "received", "label": "دریافت شد"},
            {"key": "deposited", "label": "به بانک سپرده شد"},
            {"key": "cleared", "label": "وصول شد"},
            {"key": "bounced", "label": "برگشت خورد"},
            {"key": "returned", "label": "عودت شد"},
        ],
        "can": CAN,
    },
    "/finance/moadian": {
        "items": [ROW | {"days": 8, "warn": True, "late": False}],
        "backend": "fake",
        "deadline_days": 12,
        "last_accepted": None,
        "states": [{"key": "queued", "label": "در صف ارسال"}, {"key": "rejected", "label": "رد شد"}],
        "can": CAN,
    },
    "/finance/reconcile": {
        "unmatched": [
            {
                "id": 4,
                "batch": "zarinpal.csv",
                "row": 2,
                "reference": "999",
                "amount": 50_000,
                "fee": 0,
                "settled_on": "2026-10-19",
            }
        ],
        "unsettled": [],
        "batches": [{"batch": "zarinpal.csv", "rows": 2, "matched": 1, "unmatched": 1}],
        "can": CAN,
    },
    "/finance/days": {
        "days": [
            {
                "day": "2026-10-19",
                "totals": {"cash": 190_000},
                "sum": 190_000,
                "closed": False,
                "closed_by": "",
                "closed_at": None,
                "counted": None,
                "note": "",
            }
        ],
        "methods": [{"key": "cash", "label": "نقدی"}, {"key": "pos", "label": "کارت‌خوان"}],
        "can": CAN,
    },
    "/finance/reports": {
        "vat": {
            "year": 1405,
            "quarter": 3,
            "label": "پاییز 1405",
            "start": "2026-09-23",
            "end": "2026-12-21",
            "rows": [{"type": 2, "kind": "taxable", "net": 2_000_000, "vat": 200_000, "total": 2_200_000}],
            "returns": {"net": 0, "vat": 0, "total": 0},
            "totals": TOTALS,
            "accepted": {"vat": 0, "total": 0},
            "unaccepted_vat": 200_000,
        },
        "receivables": {
            "buckets": [1, 2, 3, 4],
            "total": 10,
            "items": [
                {
                    "id": 7,
                    "number": "SA-1405-00007",
                    "customer": "کلینیک رز",
                    "total": 2_200_000,
                    "due": 10,
                    "age": 40,
                }
            ],
        },
        "quarters": [{"year": 1405, "q": 3, "label": "پاییز 1405"}],
        "can": CAN,
    },
    "/finance/settings": SETTINGS,
}


@pytest.fixture
def finance(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith("/finance"):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return GETS[path]
        return {"ok": True, "id": 8, "number": "SA-1405-00008", "rows": 2, "matched": 1, "unmatched": 1}

    monkeypatch.setattr(client, "call", fake)
    monkeypatch.setattr(
        client,
        "download",
        lambda request, path, **p: (
            b"PK\x03\x04",
            "application/vnd.ms-excel",
            'attachment; filename="x.xlsx"',
        ),
    )
    return calls


@pytest.mark.parametrize(
    "path",
    [
        "/finance",
        "/finance/invoices",
        "/finance/invoices?tab=uninvoiced",
        "/finance/invoices?tab=requests",
        "/finance/invoices/7",
        "/finance/invoices/7/print",
        "/finance/invoices/new",
        "/finance/invoices/8/edit",
        "/finance/receipts",
        "/finance/cheques",
        "/finance/moadian",
        "/finance/reconcile",
        "/finance/days",
        "/finance/reports",
        "/finance/settings",
    ],
)
def test_finance_pages_render(signed_in, finance, path):
    assert signed_in.get(path).status_code == 200, path


def test_invoice_page_shows_the_document_and_moadian_fix(signed_in, finance):
    html = signed_in.get("/finance/invoices/7").content.decode()
    assert "صورتحساب فروش کالا و خدمات" in html and "دو میلیون و دویست هزار" in html
    assert "در تنظیمات ثبت کنید." in html and "drawer-receipt" not in html  # fully paid: no receipt button
    assert "مشتری فاکتور رسمی خواسته است" in html and "1234567890123456" in html


def test_editor_posts_lines_and_identity_then_issues(signed_in, finance):
    signed_in.post(
        "/finance/invoices/new",
        {
            "customer_id": "2",
            "official": "1",
            "buyer_kind": "legal",
            "buyer_name": "کلینیک رز",
            "buyer_national_id": "۱۰۳۸۰۲۸۴۷۹۰",
            "buyer_postal_code": "1234567890",
            "line_kind": ["device", "service"],
            "line_description": ["دستگاه دایود", ""],
            "line_quantity": ["۱", "1"],
            "line_unit_price": ["۱,۱۰۰,۰۰۰,۰۰۰", ""],
            "line_discount": ["", ""],
            "line_tax_category": ["", ""],
            "line_part_id": ["", ""],
            "line_device_model_id": ["1", ""],
            "then": "issue",
        },
    )
    method, path, kw = finance[-2]
    assert (method, path) == ("POST", "/finance/invoices")
    body = kw["json"]
    assert (
        len(body["lines"]) == 1
        and body["lines"][0]["unit_price"] == "1100000000"
        and body["lines"][0]["quantity"] == "1"
    )
    assert body["identity"]["kind"] == "legal" and body["customer_id"] == "2"
    assert finance[-1][1] == "/finance/invoices/8/issue"


def test_actions_receipts_cheques_and_export(signed_in, finance):
    signed_in.post("/finance/invoices/7", {"action": "correct", "reason": "درخواست فاکتور رسمی مشتری"})
    assert finance[-1][1:] == (
        "/finance/invoices/7/correct",
        {"json": {"reason": "درخواست فاکتور رسمی مشتری"}},
    )
    signed_in.post(
        "/finance/invoices/8",
        {
            "action": "receipt",
            "method": "cheque",
            "amount": "۲,۲۰۰,۰۰۰",
            "cheque_sayad_id": "1234567890123456",
            "cheque_bank": "ملت",
            "cheque_holder_name": "رز",
            "cheque_due_on": "2026-11-01",
        },
    )
    body = finance[-1][2]["json"]
    assert (
        finance[-1][1] == "/finance/receipts"
        and body["amount"] == "2200000"
        and body["cheque"]["bank"] == "ملت"
    )
    signed_in.post("/finance/cheques", {"cheque": "3", "status": "deposited"})
    assert finance[-1][1] == "/finance/cheques/3/status"
    signed_in.post("/finance/days", {"day": "2026-10-19", "counted_cash": "۱۹۰,۰۰۰", "note": ""})
    assert finance[-1][2]["json"]["counted"] == {"cash": "190000"}
    signed_in.post("/finance/settings", {"what": "accounts", "code_vat_payable": "2105-01"})
    assert finance[-1][2]["json"] == {"what": "accounts", "codes": {"vat_payable": "2105-01"}}
    r = signed_in.get("/finance/export?kind=journal")
    assert (
        r.status_code == 200 and r.content.startswith(b"PK") and r["Content-Disposition"].endswith('.xlsx"')
    )
