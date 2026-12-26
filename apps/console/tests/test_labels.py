"""Back office «برچسب اصالت» (core proposal 020) against a fake core: pages render, issuing shows the one-time
print sheet without caching, and the forms send the right calls."""

import pytest

from apps.core_api import client

CAN = {"issue": True, "void": True, "units": True}
UNIT = {
    "id": 7,
    "label": "SA-L-7K4M-2QXP",
    "model": {"id": 2, "name": "Soprano Titanium", "name_fa": "سوپرانو", "brand": "Alma Lasers"},
    "serial": "STI-1",
    "imed_uid": "12345678901234567890",
    "status": "in_stock",
    "status_label": "در انبار صدرا آکو",
    "created_at": "2026-12-13T10:00:00+03:30",
}
GETS = {
    "/devices/units": {
        "items": [UNIT],
        "page": 1,
        "page_size": 25,
        "total": 1,
        "can": CAN,
        "statuses": [["in_stock", "در انبار صدرا آکو"]],
        "models": [{"id": 2, "name": "Soprano Titanium", "name_fa": "", "brand__name": "Alma Lasers"}],
    },
    "/devices/label-batches": {
        "stock": {"total": 20, "available": 19, "bound": 1, "void": 0, "printed": 2},
        "items": [
            {
                "code": "B-20261213-AB1",
                "quantity": 20,
                "numbers": ["SA-L-TEST-1234"],
                "note": "",
                "issued_by": "انبار",
                "bound": 1,
                "void": 0,
            }
        ],
        "page": 1,
        "page_size": 10,
        "total": 1,
        "can": CAN,
    },
    "/devices/units/7": {
        **UNIT,
        "scans": [{"at": "2026-12-13T11:00:00+03:30", "ip_prefix": "5.1.2.x", "outcome": "ok"}],
    },
}


@pytest.fixture
def lab(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith("/devices/label") and not path.startswith("/devices/unit"):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return GETS[path]
        if path == "/devices/labels/print":
            return {"item": {"number": "SA-L-AAAA-BBBB", "qr_svg": "<svg></svg>"}}
        if path == "/devices/label-batches":
            return {
                "batch": {"code": "B-20261213-XYZ", "quantity": 1},
                "items": [
                    {
                        "number": "SA-L-AAAA-BBBB",
                        "url": "https://sadraako.com/q/T",
                        "pin": "12345678",
                        "qr_svg": "<svg></svg>",
                    }
                ],
                "once": True,
            }
        if path == "/devices/units":
            return UNIT
        return {}

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize("path", ["/labels", "/labels?q=STI&status=in_stock", "/labels/units/7"])
def test_pages_render(signed_in, lab, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path
    assert "12345678901234567890" in r.content.decode()


def test_issue_shows_print_sheet_once_without_cache(signed_in, lab):
    r = signed_in.post("/labels", {"action": "issue", "quantity": "1", "note": "آزمایشی"})
    html = r.content.decode()
    assert r.status_code == 200 and r["Cache-Control"] == "no-store"
    assert "SA-L-AAAA-BBBB" in html and "فقط یک بار" in html
    assert "1234 5678" not in html and "کارت فعال‌سازی" not in html  # core 021: no activation card
    assert lab[-1] == ("POST", "/devices/label-batches", {"json": {"quantity": "1", "note": "آزمایشی"}})


def test_register_void_and_replace_send_the_right_calls(signed_in, lab):
    body = {
        "label_number": "SA-L-7K4M-2QXP",
        "model_id": "2",
        "serial": "STI-1",
        "imed_uid": "12345678901234567890",
    }
    r = signed_in.post("/labels", {"action": "register", **body})
    assert r.status_code == 302 and r["Location"] == "/labels/units/7"
    assert lab[-1] == ("POST", "/devices/units", {"json": body})
    signed_in.post("/labels", {"action": "void", "number": "SA-L-CCCC-DDDD", "reason": "چاپ خراب"})
    assert lab[-1] == ("POST", "/devices/labels/SA-L-CCCC-DDDD/void", {"json": {"reason": "چاپ خراب"}})
    signed_in.post("/labels/units/7", {"new_label_number": "SA-L-EEEE-FFFF", "reason": "کنده شد"})
    assert lab[-1] == (
        "POST",
        "/devices/units/7/replace-label",
        {"json": {"new_label_number": "SA-L-EEEE-FFFF", "reason": "کنده شد"}},
    )


def test_unknown_action_is_404(signed_in, lab):
    assert signed_in.post("/labels", {"action": "drop"}).status_code == 404


def test_print_recovery_and_confirmation(signed_in, lab):
    page = signed_in.get("/labels").content.decode()
    assert "SA-L-TEST-1234" in page and "موجودی برچسب‌ها" in page
    data = {"action": "reprint", "number": "SA-L-AAAA-BBBB", "reason": "گیر کردن کاغذ"}
    response = signed_in.post("/labels", data)
    assert response["Cache-Control"] == "no-store"
    assert "sadraako.ir/verify" in response.content.decode()
    assert lab[-1][2]["json"]["numbers"] == [data["number"]]
    assert (
        signed_in.post(
            "/labels", {"action": "printed", "number": [data["number"], "SA-L-CCCC-DDDD"]}
        ).status_code
        == 302
    )
    assert len(lab[-1][2]["json"]["numbers"]) == 2
