"""Back office «انبار» and «نظرات مشتریان» (core proposal 006 + 006-A) against a fake core: every page
renders, and forms send the right calls (stock movements, specs, featured, print queue, review moderation)."""

import pytest

from apps.core_api import client

CAN = {
    k: True
    for k in (
        "parts",
        "publish",
        "pricing",
        "cost",
        "compat",
        "stock",
        "adjust",
        "reorder",
        "print",
        "print_view",
        "reviews",
    )
}
WAREHOUSES = [
    {
        "id": 1,
        "code": "MAIN",
        "name": "انبار مرکزی",
        "kind": "main",
        "kind_label": "انبار مرکزی",
        "address": "",
        "is_active": True,
        "items": 3,
        "units": 40,
    },
    {
        "id": 2,
        "code": "SHOW",
        "name": "شوروم تهران",
        "kind": "showroom",
        "kind_label": "شوروم",
        "address": "",
        "is_active": True,
        "items": 1,
        "units": 2,
    },
]
META = {
    "categories": [
        {"id": 1, "slug": "safety", "name_fa": "عینک و لوازم ایمنی", "icon": "shield", "sort_order": 1}
    ],
    "warehouses": WAREHOUSES,
    "models": [
        {"id": 7, "slug": "picosure-pro", "name": "PicoSure Pro", "name_fa": "", "brand__name": "Cynosure"}
    ],
    "supply_types": [["stock", "انباری"], ["printed", "پرینت سه‌بعدی"], ["custom", "سفارشی / وارداتی"]],
    "units": [["piece", "عدد"], ["box", "جعبه"]],
    "lifetime_units": [["shots", "شات"], ["months", "ماه"]],
    "movement_kinds": [["receipt", "ورود کالا"]],
    "warehouse_kinds": [["main", "انبار مرکزی"]],
    "print_statuses": [["queued", "در صف"]],
    "can": CAN,
}
LEVEL = {"on_hand": 2, "bin": "A-03", "reorder_level": 3, "reorder_qty": 6, "low": True}
MOVE = {
    "id": 5,
    "part": {"id": 9, "sku": "PT-EYE", "name_fa": "عینک محافظ"},
    "warehouse": {"id": 1, "name": "انبار مرکزی"},
    "kind": "receipt",
    "kind_label": "ورود کالا",
    "quantity": 6,
    "balance_after": 6,
    "unit_cost_toman": 3_000_000,
    "supplier": "واردات",
    "reference": "INV-1",
    "reason": "",
    "print_job": None,
    "by": "انبار",
    "created_at": "2026-10-18T10:00:00+03:30",
}
PART_ROW = {
    "id": 9,
    "sku": "PT-EYE",
    "name_fa": "عینک محافظ",
    "name_en": "Goggles",
    "category": {"id": 1, "name_fa": "عینک و لوازم ایمنی", "slug": "safety"},
    "supply_type": "stock",
    "supply_label": "انباری",
    "unit": "piece",
    "unit_label": "عدد",
    "price_toman": 4_800_000,
    "is_published": True,
    "archived": False,
    "image": "/media/a.jpg",
    "models": ["PicoSure Pro"],
    "total": 2,
    "levels": {"1": LEVEL},
    "badge": {"key": "low", "label": "تعداد محدود", "tone": "warning"},
    "updated_at": "2026-10-18T10:00:00+03:30",
    "low": True,
}
PART = (
    PART_ROW
    | {
        "description": "",
        "deposit_percent": 0,
        "lead_time_days": None,
        "lifetime_value": None,
        "lifetime_unit": "",
        "material": "",
        "warranty_months": 6,
        "price_updated_at": None,
        "is_featured": False,
        "specs": [{"label": "OD", "value": "7+"}],
        "rating": {"avg": 4.5, "count": 2, "pending": 1},
        "images": [{"id": 3, "url": "/media/a.jpg", "alt": "روبه‌رو"}],
        "fits": [{"id": 7, "name": "PicoSure Pro", "note": ""}],
        "stock": [
            w | {"on_hand": 2, "bin": "A-03", "reorder_level": 3, "reorder_qty": 6, "low": True}
            for w in WAREHOUSES
        ],
        "movements": [MOVE],
        "print_jobs": [],
        "has_history": True,
        "activity": [],
    }
    | META
)
JOB = {
    "id": 4,
    "code": "SA-P-ABC123",
    "title": "فلپ بدنه",
    "description": "شکسته",
    "status": "requested",
    "status_label": "درخواست مشتری",
    "quantity": 1,
    "material": "",
    "part": None,
    "customer": {"id": 2, "full_name": "مشتری", "phone": "+989121000201"},
    "device_model": "PicoSure Pro",
    "photo": None,
    "quote_price_toman": None,
    "eta_days": None,
    "warehouse": None,
    "staff_note": "",
    "cancel_reason": "",
    "created_at": "2026-10-18T10:00:00+03:30",
    "quoted_at": None,
    "done_at": None,
    "next": ["queued"],
}
REVIEW = {
    "id": 8,
    "part": {"id": 9, "sku": "PT-EYE", "name_fa": "عینک محافظ"},
    "customer": {"id": 2, "full_name": "مشتری", "phone": "+989121000201"},
    "rating": 4,
    "title": "خوب",
    "body": "کیفیت خوب",
    "status": "pending",
    "status_label": "در انتظار بررسی",
    "reject_reason": "",
    "reply": "",
    "replied_at": None,
    "moderated_by": None,
    "moderated_at": None,
    "created_at": "2026-10-18T10:00:00+03:30",
    "updated_at": "2026-10-18T10:00:00+03:30",
}
GETS = {
    "/inventory/dashboard": {
        "kpis": {
            "parts": 29,
            "published": 28,
            "low": 1,
            "value": 90_000_000,
            "print_open": 2,
            "print_requests": 1,
            "moves_today": 4,
            "moves_week": 9,
        },
        "low": [
            {
                "part": {"id": 9, "sku": "PT-EYE", "name_fa": "عینک محافظ"},
                "warehouse": {"id": 1, "name": "انبار مرکزی"},
            }
            | LEVEL
        ],
        "recent": [MOVE],
        "requests": [JOB],
        "can": CAN,
    },
    "/inventory/meta": META,
    "/inventory/parts": {"items": [PART_ROW]} | META,
    "/inventory/parts/9": PART,
    "/inventory/stock": {
        "warehouses": WAREHOUSES,
        "rows": [
            {
                "part": {
                    "id": 9,
                    "sku": "PT-EYE",
                    "name_fa": "عینک محافظ",
                    "category": "ایمنی",
                    "supply_type": "stock",
                    "supply_label": "انباری",
                    "unit_label": "عدد",
                },
                "levels": {"1": LEVEL},
                "total": 2,
                "low": True,
                "badge": {"key": "low", "label": "تعداد محدود", "tone": "warning"},
            }
        ],
        "categories": META["categories"],
        "can": CAN,
    },
    "/inventory/ledger": {
        "items": [MOVE],
        "next": None,
        "parts": [{"id": 9, "sku": "PT-EYE", "name_fa": "عینک"}],
        "warehouses": WAREHOUSES,
        "kinds": [["receipt", "ورود کالا"]],
        "can": CAN,
    },
    "/inventory/print-jobs": {
        "items": [JOB],
        "parts": [],
        "warehouses": WAREHOUSES,
        "statuses": [],
        "can": CAN,
    },
    "/inventory/warehouses": {"items": WAREHOUSES, "kinds": [["main", "انبار مرکزی"]], "can": CAN},
    "/inventory/reviews": {
        "items": [REVIEW],
        "counts": {"pending": 1, "published": 2, "rejected": 0},
        "can": CAN,
    },
}


@pytest.fixture
def inv(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith("/inventory"):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return GETS[path]
        if path.startswith("/inventory/stock/"):
            return {
                "changed": True,
                "kind_label": "ورود کالا",
                "quantity": 6,
                "balance_after": 8,
                "warehouse": "انبار مرکزی",
            }
        if path.endswith("/finish"):
            return JOB | {"warehouse": {"id": 1, "name": "انبار مرکزی"}, "customer": None}
        return {"id": 9}

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize(
    "path",
    [
        "/inventory",
        "/inventory/parts",
        "/inventory/parts/new",
        "/inventory/parts/9",
        "/inventory/stock",
        "/inventory/ledger",
        "/inventory/print",
        "/inventory/warehouses",
        "/reviews",
    ],
)
def test_inventory_pages_render(signed_in, inv, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path


def test_part_editor_shows_specs_rating_and_drawers(signed_in, inv):
    html = signed_in.get("/inventory/parts/9").content.decode()
    assert 'name="spec_label"' in html and 'value="OD"' in html and "۱ نظر در انتظار بررسی" in html
    assert 'id="drawer-receive"' in html and 'id="drawer-count"' in html and '"9": {"1": 2, "2": 2}' in html


def test_stock_movement_and_ledger_csv(signed_in, inv):
    r = signed_in.post(
        "/inventory/stock",
        {
            "action": "receive",
            "part_id": "9",
            "warehouse_id": "1",
            "quantity": "۶",
            "unit_cost_toman": "۳,۰۰۰,۰۰۰",
            "supplier": "واردات",
        },
    )
    assert r.status_code == 302
    _method, path, kw = inv[-1]
    assert path == "/inventory/stock/receive" and kw["json"]["quantity"] == "6"
    assert kw["json"]["unit_cost_toman"] == "3000000"
    csv = signed_in.get("/inventory/ledger?format=csv")
    assert csv["Content-Type"].startswith("text/csv") and "PT-EYE" in csv.content.decode()


def test_specs_featured_print_and_reviews_post(signed_in, inv):
    signed_in.post(
        "/inventory/parts/9",
        {"section": "specs", "spec_label": ["OD", "طول‌موج"], "spec_value": ["7+", "1064 nm"]},
    )
    assert inv[-1][1:] == (
        "/inventory/parts/9/specs",
        {"json": {"specs": [{"label": "OD", "value": "7+"}, {"label": "طول‌موج", "value": "1064 nm"}]}},
    )
    signed_in.post("/inventory/parts/9", {"section": "feature"})
    assert inv[-1][1] == "/inventory/parts/9/feature"
    signed_in.post(
        "/inventory/print", {"action": "quote", "job": "4", "price_toman": "1,600,000", "eta_days": "3"}
    )
    assert inv[-1][1:] == (
        "/inventory/print-jobs/4/quote",
        {"json": {"price_toman": "1600000", "eta_days": "3"}},
    )
    signed_in.post("/reviews", {"action": "reject", "review": "8", "reason": "نامرتبط با این قطعه"})
    assert (
        inv[-1][1] == "/inventory/reviews/8/reject" and inv[-1][2]["json"]["reason"] == "نامرتبط با این قطعه"
    )
