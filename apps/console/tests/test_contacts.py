import pytest

from apps.console.tests.test_console import client_django, core, signed_in, staff  # noqa: F401
from apps.core_api import client as core_client


@pytest.mark.usefixtures("core", "signed_in")
def test_sales_directory(client, monkeypatch):
    grants = {}
    rows = [
        {"phone": "09000000000", "status": "خوانا", "note": "hidden-note", "device": "hidden-device"},
        {"phone": "09000000001", "status": "بازبینی"},
        {"phone": "0900000000", "status": "ناقص"},
        {"phone": "", "status": "درج نشده"},
    ]
    calls = []

    def get(request, path):
        calls.append(path)
        return staff(grants=grants) if path == "/me" else {"rows": rows}

    monkeypatch.setattr(core_client, "get", get)
    assert client.get("/sales-contacts").status_code == 403
    assert "/crm/contacts" not in calls
    grants["crm.contacts.view"] = "all"
    assert client.get("/dashboard")["Location"] == "/sales-contacts"
    response = client.get("/sales-contacts")
    assert response.status_code == 200 and b"tel:09000000000" in response.content
    assert response.content.count(b'href="tel:') == 3
    assert b'href="tel:09000000001"' in response.content
    assert b'href="tel:0900000000"' in response.content
    assert response.content.count(b"data-check-phone") == 2
    assert b"hidden-note" not in response.content and b"hidden-device" not in response.content
    assert "no-store" in response["Cache-Control"]
    assert b"assignment-form" not in response.content
    rows[0].update(index=1, assignee="مریم")

    def owner_get(request, path):
        if path == "/me":
            return staff(grants=grants)
        return {"rows": rows[:1], "can_assign": True, "members": ["مریم", "سارا"]}

    monkeypatch.setattr(core_client, "get", owner_get)
    html = client.get("/sales-contacts").content.decode()
    assert 'value="مریم" selected' in html and "/sales-contacts/1/assignment" in html
    assert "/sales-contacts/members" in html

    def send(request, method, path, json):
        assert method == "POST" and path == "/crm/contacts/1/assignment"
        assert json == {"previous": "مریم", "assignee": "سارا"}
        return {"assignee": "سارا"}

    monkeypatch.setattr(core_client, "call", send)
    result = client.post("/sales-contacts/1/assignment", {"previous": "مریم", "assignee": "سارا"})
    assert result.json() == {"assignee": "سارا"}


SUMMARY_026 = {
    "days": 7,
    "from": "2026-12-23",
    "to": "2026-12-29",
    "totals": {
        "visitors": 1240,
        "visits": 1500,
        "views": 4200,
        "avg_seconds": 95,
        "bounce_percent": 41,
        "pages_per_visit": 2.8,
    },
    "change": {
        "visitors": 12,
        "visits": -8,
        "views": None,
        "avg_seconds": 0,
        "bounce_percent": 1,
        "pages_per_visit": 0,
    },
    "series": [
        {
            "day": f"2026-12-{23 + i}",
            "visitors": 100 + i,
            "visits": 120 + i,
            "views": 300,
            "avg_seconds": 60 + i,
        }
        for i in range(7)
    ],
    "pages": [{"value": "/", "visitors": 800, "visits": 900, "views": 1000, "avg_seconds": 40}],
    "sources": [
        {
            "key": "search",
            "label": "جست‌وجو",
            "visits": 700,
            "percent": 47,
            "names": [{"name": "google", "visits": 650}],
        }
    ],
    "devices": [{"key": "mobile", "label": "موبایل", "visits": 1100, "percent": 73}],
    "outcomes": {"leads": 9, "bookings": 4, "repairs": 2},
    "events": [
        {
            "key": "price_inquiry",
            "label": "کلیک روی استعلام قیمت",
            "clicks": 37,
            "pages": [{"path": "/devices/x", "clicks": 20}],
        },
        {"key": "call", "label": "کلیک روی شماره‌ی تماس", "clicks": 5, "pages": []},
    ],
    "has_data": True,
}


@pytest.mark.usefixtures("core", "signed_in")
def test_site_stats(client, monkeypatch):
    grants = {}
    calls = []

    def get(request, path, **params):
        calls.append((path, params))
        return staff(grants=grants) if path == "/me" else SUMMARY_026

    monkeypatch.setattr(core_client, "get", get)
    assert client.get("/site-stats").status_code == 403
    assert not [c for c in calls if c[0] == "/analytics/summary"]
    grants["analytics.site.view"] = "all"
    grants["crm.contacts.view"] = "all"
    assert client.get("/dashboard")["Location"] == "/site-stats"
    response = client.get("/site-stats?days=90")
    html = response.content.decode()
    assert response.status_code == 200 and calls[-1] == ("/analytics/summary", {"days": 90})
    assert "۱,۲۴۰" in html and "۱ دقیقه و ۳۵ ثانیه" in html and "▲ ۱۲٪" in html and "▼ ۸٪" in html
    assert "کلیک روی استعلام قیمت" in html and "۳۷" in html and "<polyline" in html and "google" in html
    assert 'href="/site-stats"' in html
    client.get("/site-stats?days=abc")
    assert calls[-1] == ("/analytics/summary", {"days": 30})
    grants["dashboard.view"] = "all"
    board = client.get("/dashboard")
    assert board.status_code == 200 and "بازدید سایت در ۷ روز گذشته" in board.content.decode()
