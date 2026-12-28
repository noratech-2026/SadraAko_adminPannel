from apps.console.tests.test_console import client_django, core, otp_sign_in, signed_in  # noqa: F401
from apps.core_api.client import SESSION_KEY


def test_resume_after_otp_without_resending(client, core):  # noqa: F811
    response = otp_sign_in(client)
    assert 28795 <= response.cookies["sa_admin_session"]["max-age"] <= 28800
    session = client.session
    deadline = session.get_expiry_date()
    session[SESSION_KEY]["access"] = "stale"
    session.save()
    core.calls.clear()
    assert client.get("/login?next=/sales-contacts")["Location"] == "/sales-contacts"
    assert client.get("/login/code")["Location"] == "/dashboard"
    assert client.post("/login", {"phone": "09121000002"})["Location"] == "/dashboard"
    assert client.session.get_expiry_date() == deadline
    assert any(path == "/auth/refresh" for _, path, _ in core.calls)
    assert all("/otp/" not in path for _, path, _ in core.calls)
    client.post("/logout")
    assert client.get("/login").status_code == 200


def test_revoked_session_does_not_skip_login(signed_in, core):  # noqa: F811
    core.revoked = True
    assert signed_in.get("/login").status_code == 200
    assert SESSION_KEY not in signed_in.session
