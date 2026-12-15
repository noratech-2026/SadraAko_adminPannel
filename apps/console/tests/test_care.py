"""Back office «طرح‌های مراقبت» (core proposal 011) against a fake core that answers with payloads recorded
from the real one (`care_payloads.json`): every page renders, buttons follow `can`, and the forms send the
right calls (counter sale, receipt, cancel, waive, note, visit, plan with its price grid)."""

import json
from pathlib import Path

import pytest

from apps.core_api import client

GETS = json.loads((Path(__file__).parent / "care_payloads.json").read_text(encoding="utf-8"))
PAGES = ["/care", "/care/list", "/care/list?status=running", "/care/s/5", "/care/s/4", "/care/visits"]
PAGES += [
    "/care/plans",
    "/care/plans?edit=new",
    "/care/plans?edit=1",
    "/care/sell",
    "/care/sell?device=DEMO-A0005",
]


@pytest.fixture
def care(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith(("/care", "/finance/receipts")):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        return GETS[path] if method == "GET" else {"ok": True, "id": 5, "code": "SA-CR-TEST01"}

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize("path", PAGES)
def test_care_pages_render(signed_in, care, path):
    assert signed_in.get(path).status_code == 200, path


def test_detail_buttons_follow_state(signed_in, care, monkeypatch):
    active = signed_in.get("/care/s/5").content.decode()
    assert 'data-open-drawer="drawer-cancel"' in active and 'data-open-drawer="drawer-receipt"' not in active
    unpaid = GETS["/care/subscriptions/4"] | {"status": "awaiting_payment"}
    monkeypatch.setitem(GETS, "/care/subscriptions/4", unpaid)
    assert 'data-open-drawer="drawer-receipt"' in signed_in.get("/care/s/4").content.decode()
    monkeypatch.setitem(
        GETS, "/care/subscriptions/4", unpaid | {"can": {"view": True, "sell": False, "plans": False}}
    )
    assert "data-open-drawer" not in signed_in.get("/care/s/4").content.decode()
    plans = signed_in.get("/care/plans").content.decode()
    assert "پایه" in plans and "پلاس" in plans and "کامل" in plans and "['" not in plans


def test_sale_and_file_actions_send_calls(signed_in, care):
    signed_in.post(
        "/care/sell", {"device": "DEMO-A0005", "device_id": "15", "pick": "2:12", "discount_toman": "۵۰۰,۰۰۰"}
    )
    assert care[-1][:2] == ("POST", "/care/subscriptions")
    assert care[-1][2]["json"] == {
        "device_id": "15",
        "plan_id": "2",
        "months": "12",
        "discount_toman": "500000",
    }
    signed_in.post("/care/s/4/receipt", {"method": "pos", "amount": "۱۸,۲۷۵,۰۰۰", "reference": "447100"})
    assert care[-1][1] == "/finance/receipts"
    assert care[-1][2]["json"] | {"note": ""} == {
        "subscription_id": 4,
        "method": "pos",
        "amount": "18275000",
        "reference": "447100",
        "note": "",
    }
    signed_in.post("/care/s/5/cancel", {"reason": "درخواست مشتری", "refund": "1"})
    assert care[-1][1:] == (
        "/care/subscriptions/5/cancel",
        {"json": {"reason": "درخواست مشتری", "refund": True}},
    )
    signed_in.post("/care/s/5/waive", {"note": "کارشناسی شد"})
    assert care[-1][1] == "/care/subscriptions/5/waive"
    signed_in.post("/care/s/5/note", {"body": "تماس"})
    assert care[-1][1:] == ("/care/subscriptions/5/note", {"json": {"body": "تماس"}})
    signed_in.post("/care/visits", {"id": "7", "status": "done"})
    assert care[-1][1:] == ("/care/visits/7", {"json": {"status": "done", "note": ""}})


def test_plan_form_sends_plan_then_prices(signed_in, care):
    form = {
        "id": "",
        "groups": "2",
        "name": "ویژه",
        "code": "vip",
        "rank": "۴",
        "accent": "gold",
        "parts_discount_pct": "۲۵",
        "tax_category": "technical",
        "labor_covered": "1",
        "is_active": "1",
        "highlights": "خط یک\n\nخط دو",
        "g0-category": "",
        "g0-3-price": "۵,۰۰۰,۰۰۰",
        "g0-3-value": "",
        "g0-3-visits": "1",
        "g1-category": "8",
        "g1-12-price": "30000000",
        "g1-12-value": "45000000",
        "g1-12-visits": "4",
    }
    assert signed_in.post("/care/plans", form).status_code == 302
    plan, prices = care[-2], care[-1]
    assert (
        plan[1] == "/care/plans"
        and plan[2]["json"]["rank"] == "4"
        and plan[2]["json"]["labor_covered"] is True
    )
    assert plan[2]["json"]["highlights"] == ["خط یک", "خط دو"] and plan[2]["json"]["priority"] is False
    assert prices[1] == "/care/plans/5/prices"
    assert prices[2]["json"]["rows"] == [
        {"months": 3, "category_id": None, "price_toman": "5000000", "value_toman": None, "visits": "1"},
        {
            "months": 12,
            "category_id": "8",
            "price_toman": "30000000",
            "value_toman": "45000000",
            "visits": "4",
        },
    ]
