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
