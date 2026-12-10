"""Back office «سفارش‌ها» (core proposal 007) against a fake core: every page renders (with and without
amounts), and forms send the right calls (prepare, allocate, ship, deliver with pickup code, cancel, returns,
refunds, abandoned-cart follow-up, pricing, coupons, customer tier)."""

import pytest

from apps.core_api import client

CAN = {
    k: True
    for k in (
        "view",
        "money",
        "update",
        "fulfill",
        "ship",
        "returns",
        "payments",
        "refund",
        "carts",
        "pricing_view",
        "pricing",
        "coupons",
        "customer_tier",
    )
}
ROW = {
    "id": 5,
    "code": "SA-O-ABC123",
    "status": "preparing",
    "status_label": "در حال آماده‌سازی",
    "customer": {"id": 2, "full_name": "کلینیک رز", "phone": "+989121000303"},
    "recipient_name": "کلینیک رز",
    "method": "tipax",
    "method_label": "تیپاکس",
    "city": "اصفهان",
    "units": 3,
    "lines": 2,
    "created_at": "2026-10-19T10:00:00+03:30",
    "paid_at": "2026-10-19T10:05:00+03:30",
    "shipped_at": None,
    "official_invoice": True,
    "list_subtotal_toman": 10_000_000,
    "subtotal_toman": 9_300_000,
    "coupon_discount_toman": 0,
    "shipping_fee_toman": 480_000,
    "total_toman": 9_780_000,
    "due_now_toman": 9_780_000,
    "paid_toman": 9_780_000,
    "balance_toman": 0,
    "coupon_code": "",
    "tier": "wholesale",
    "tier_percent": "10.0",
}
LINE = {
    "id": 11,
    "sku": "PT-EYE",
    "name": "عینک محافظ",
    "part_id": 9,
    "supply_type": "stock",
    "quantity": 2,
    "returned_qty": 0,
    "ready": True,
    "shipped": False,
    "shippable": True,
    "held": 2,
    "reservations": [{"warehouse": "انبار مرکزی", "quantity": 2, "status": "active"}],
    "print_jobs": [],
    "deposit_percent": 0,
    "list_price_toman": 5_000_000,
    "unit_price_toman": 4_650_000,
    "line_total_toman": 9_300_000,
    "coupon_share_toman": 0,
    "due_now_toman": 9_300_000,
    "tier_percent": "10.0",
    "qty_percent": "0",
}
WAITING = LINE | {
    "id": 12,
    "supply_type": "custom",
    "ready": False,
    "shippable": False,
    "held": 0,
    "reservations": [],
}
RETURN = {
    "id": 4,
    "code": "SA-RT-XYZ789",
    "status": "requested",
    "status_label": "درخواست شد",
    "reason": "defective",
    "reason_label": "معیوب",
    "note": "شکسته",
    "reject_reason": "",
    "created_at": "2026-10-19T11:00:00+03:30",
    "order": {"id": 5, "code": "SA-O-ABC123", "customer": "کلینیک رز"},
    "lines": [{"name": "عینک محافظ", "sku": "PT-EYE", "quantity": 1, "restock": False}],
    "refund_toman": 4_650_000,
}
PAYMENT = {
    "id": 1,
    "purpose": "order",
    "purpose_label": "پرداخت سفارش",
    "status": "verified",
    "status_label": "موفق",
    "amount_toman": 9_780_000,
    "gateway": "fake",
    "ref_id": "1234567890",
    "card_mask": "6037-99**-****-4821",
    "failure": "",
    "created_at": "2026-10-19T10:04:00+03:30",
    "verified_at": "2026-10-19T10:05:00+03:30",
    "order": {"id": 5, "code": "SA-O-ABC123"},
    "repair": None,
    "customer": {"id": 2, "full_name": "کلینیک رز"},
}
REFUND = {
    "id": 3,
    "amount_toman": 4_650_000,
    "status": "pending",
    "status_label": "در انتظار واریز",
    "method_label": "",
    "reference": "",
    "reason": "مرجوعی SA-RT-XYZ789",
    "created_at": "2026-10-19T12:00:00+03:30",
    "done_at": None,
    "order": {"id": 5, "code": "SA-O-ABC123", "customer": "کلینیک رز"},
    "return_code": "SA-RT-XYZ789",
}
META = {
    "can": CAN,
    "statuses": [["preparing", "در حال آماده‌سازی"], ["shipped", "ارسال شد"]],
    "methods": [["tipax", "تیپاکس"], ["pickup", "تحویل حضوری از شوروم"]],
    "windows": [["morning", "صبح"]],
    "return_reasons": [["defective", "معیوب"]],
    "return_statuses": [["requested", "درخواست شد"]],
    "refund_methods": [["transfer", "واریز به حساب / شبا"], ["card", "کارت‌به‌کارت"]],
    "payment_statuses": [["verified", "موفق"]],
    "payment_purposes": [["order", "پرداخت سفارش"]],
    "warehouses": [{"id": 1, "name": "انبار مرکزی", "kind": "main"}],
}
ORDER = ROW | {
    "can": CAN,
    "delivery_window_label": "",
    "recipient_phone": "+989121000303",
    "province": "اصفهان",
    "address_line": "چهارباغ بالا، پلاک ۳",
    "postal_code": "8173612345",
    "customer_note": "",
    "invoice": {"name": "کلینیک رز", "tax_id": "10101234567", "postal_code": ""},
    "pickup": False,
    "expires_at": None,
    "cancel_reason": "",
    "lines_detail": [LINE, WAITING],
    "shipments": [],
    "events": [
        {
            "kind": "status",
            "kind_label": "تغییر وضعیت",
            "to_status_label": "پرداخت شد",
            "body": "سفارش پرداخت شد.",
            "internal": False,
            "actor": "",
            "created_at": "2026-10-19T10:05:00+03:30",
        }
    ],
    "returns": [RETURN],
    "payments": [PAYMENT],
    "refunds": [REFUND],
}
GETS = {
    "/shop/meta": META,
    "/shop/overview": {
        "can": CAN,
        "counts": {"to_prepare": 2, "preparing": 1, "waiting_supply": 1, "awaiting_balance": 0},
        "shipped_today": 1,
        "returns_open": 1,
        "abandoned": 3,
        "queue": [ROW],
        "waiting": [ROW],
        "returns": [RETURN],
        "money": {
            "revenue_30": 50_000_000,
            "orders_30": 4,
            "average_30": 12_500_000,
            "refunds_pending": 1,
            "refunds_pending_toman": 4_650_000,
        },
    },
    "/shop/orders": {"items": [ROW], "can": CAN},
    "/shop/orders/5": ORDER,
    "/shop/returns": {"items": [RETURN], "can": CAN},
    "/shop/payments": {"items": [PAYMENT], "can": CAN},
    "/shop/refunds": {"items": [REFUND], "can": CAN},
    "/shop/carts": {
        "items": [
            {
                "id": 7,
                "customer": {"id": 2, "full_name": "کلینیک رز", "phone": "+989121000303"},
                "lines": [{"name": "عینک محافظ", "quantity": 2}],
                "units": 2,
                "value_toman": 9_600_000,
                "updated_at": "2026-10-19T08:00:00+03:30",
                "followed_up_at": None,
            }
        ],
        "can": CAN,
    },
    "/shop/pricing": {
        "can": CAN,
        "cap": 35,
        "sample_toman": 10_000_000,
        "steps": [1, 5],
        "tiers": [
            {"key": "retail", "label": "خرده‌فروشی", "percent": "0.0", "description": ""},
            {"key": "wholesale", "label": "عمده", "percent": "10.0", "description": "کلینیک‌ها"},
        ],
        "ladder": [{"min_qty": 5, "percent": "4.0"}],
        "matrix": [
            {
                "tier": "wholesale",
                "label": "عمده",
                "customers": 3,
                "cells": [
                    {"qty": 1, "percent": "10.0", "unit": 9_000_000},
                    {"qty": 5, "percent": "13.6", "unit": 8_640_000},
                ],
            }
        ],
        "own_ladders": 1,
    },
    "/shop/coupons": {
        "items": [
            {
                "id": 2,
                "code": "SADRA10",
                "kind": "percent",
                "percent": "10.0",
                "amount_toman": None,
                "min_subtotal_toman": 0,
                "category": None,
                "valid_from": None,
                "valid_until": None,
                "max_uses": None,
                "max_uses_per_customer": 1,
                "uses": 4,
                "expired": False,
                "is_active": True,
                "note": "",
                "created_at": None,
            }
        ],
        "categories": [{"id": 1, "name": "مصرفی"}],
        "kinds": [["percent", "درصدی"], ["amount", "مبلغ ثابت"]],
    },
}


@pytest.fixture
def shop(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith("/shop"):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return GETS[path]
        if path.endswith("/follow-up"):
            return {"lead_id": 12}
        return {"ok": True, "id": 2}

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize(
    "path",
    [
        "/orders",
        "/orders/list",
        "/orders/list?queue=to_prepare",
        "/orders/5",
        "/orders/returns",
        "/orders/payments",
        "/orders/carts",
        "/inventory/pricing",
        "/marketing/coupons",
    ],
)
def test_order_pages_render(signed_in, shop, path):
    assert signed_in.get(path).status_code == 200, path


def test_order_page_shows_readiness_money_and_actions(signed_in, shop):
    html = signed_in.get("/orders/5").content.decode()
    assert "رزرو کامل" in html and "رزرو ۰ از ۲" in html and "کالا رسید؛ رزرو کن" in html
    assert "۹,۷۸۰,۰۰۰ تومان" in html and "drawer-ship" in html and "ثبت لغو" in html
    assert "SA-RT-XYZ789" in html
    csv = signed_in.get("/orders/list?format=csv").content.decode()
    assert "SA-O-ABC123" in csv and "9780000" in csv


def test_order_actions_send_the_right_calls(signed_in, shop):
    signed_in.post("/orders/5", {"action": "prepare"})
    assert shop[-1][1] == "/shop/orders/5/prepare"
    signed_in.post("/orders/5", {"action": "allocate", "line_id": "12"})
    assert shop[-1][1:] == ("/shop/orders/5/allocate", {"json": {"line_id": "12"}})
    signed_in.post(
        "/orders/5", {"action": "ship", "line_ids": ["11"], "tracking_code": "TPX-1", "carrier": ""}
    )
    assert shop[-1][2]["json"] == {"line_ids": ["11"], "tracking_code": "TPX-1", "carrier": ""}
    signed_in.post("/orders/5", {"action": "deliver", "pickup_code": "۱۲۳۴۵۶"})
    assert shop[-1][2]["json"]["pickup_code"] == "123456"
    signed_in.post("/orders/5", {"action": "cancel", "reason": "درخواست مشتری"})
    assert shop[-1][1] == "/shop/orders/5/cancel"
    assert signed_in.post("/orders/5", {"action": "bogus"}).status_code == 404
    signed_in.post("/orders/returns", {"action": "receive", "return": "4", "warehouse_id": "1"})
    assert shop[-1][1:] == ("/shop/returns/4/receive", {"json": {"reason": "", "warehouse_id": "1"}})
    signed_in.post("/orders/payments", {"refund": "3", "method": "transfer", "reference": "IR-123"})
    assert shop[-1][1] == "/shop/refunds/3/done"
    r = signed_in.post("/orders/carts", {"cart": "7"})
    assert r["Location"] == "/crm/leads/12"


def test_pricing_and_coupons(signed_in, shop):
    signed_in.post("/inventory/pricing", {"action": "tiers", "tier_wholesale": "12", "tier_partner": "20"})
    assert shop[-1][2]["json"] == {"tier_wholesale": "12", "tier_partner": "20"}
    signed_in.post("/inventory/pricing", {"action": "ladder", "min_qty": ["5", "10"], "percent": ["4", "7"]})
    assert shop[-1][2]["json"] == {"min_qty": ["5", "10"], "percent": ["4", "7"]}
    r = signed_in.post(
        "/marketing/coupons",
        {"code": "norooz", "kind": "amount", "amount_toman": "۵۰۰,۰۰۰", "valid_until": "2026-11-20"},
    )
    body = shop[-1][2]["json"]
    assert r.status_code == 302 and body["amount_toman"] == "500000"
    assert body["valid_until"] == "2026-11-20T23:59:59+03:30"
    signed_in.post("/marketing/coupons", {"action": "active", "coupon": "2", "active": "0"})
    assert shop[-1][1:] == ("/shop/coupons/2/active", {"json": {"active": "0"}})
