"""Back office against a fake core API (httpx.MockTransport): login, session, permissions, pages, actions."""

import json

import httpx
import pytest

from apps.core_api import client

REGISTRY = {
    "scopes": [
        {"key": "all", "label": "همه", "rank": 5, "hint": "همه‌ی رکوردها"},
        {"key": "team", "label": "تیم", "rank": 3, "hint": "تیم"},
        {"key": "own", "label": "متعلق به خود", "rank": 1, "hint": "خود"},
    ],
    "columns": [
        {"key": "view", "label": "مشاهده"},
        {"key": "create", "label": "ایجاد"},
        {"key": "update", "label": "ویرایش"},
        {"key": "delete", "label": "حذف"},
        {"key": "manage", "label": "مدیریت / عملیات ویژه"},
    ],
    "domains": [
        {
            "key": "crm",
            "label": "CRM و فروش",
            "icon": "users",
            "permissions": [
                {
                    "code": "crm.leads.view",
                    "resource": "crm.leads",
                    "resource_label": "سرنخ‌ها",
                    "action": "view",
                    "action_label": "مشاهده",
                    "label": "مشاهده سرنخ‌ها",
                    "column": "view",
                    "scope_policy": "lead",
                    "is_sensitive": False,
                },
                {
                    "code": "crm.leads.update",
                    "resource": "crm.leads",
                    "resource_label": "سرنخ‌ها",
                    "action": "update",
                    "action_label": "ویرایش",
                    "label": "ویرایش سرنخ‌ها",
                    "column": "update",
                    "scope_policy": "lead",
                    "is_sensitive": False,
                },
            ],
        }
    ],
}
SUMMARY = {"modules": 1, "permissions": 2, "sensitive": 0, "scope": "همه‌ی رکوردها"}


def staff(uid=1, grants=None, **extra):
    grants = (
        grants
        if grants is not None
        else {
            "dashboard.view": "all",
            "users.view": "all",
            "roles.view": "all",
            "permissions.view": "all",
            "users.disable": "all",
            "roles.update": "all",
        }
    )
    return {
        "id": uid,
        "full_name": "کیوان صدری",
        "phone": "+989121000002",
        "email": None,
        "employee_code": "SA-E-1",
        "title": "مدیر کل",
        "team": {"id": 1, "key": "management", "name": "مدیریت", "department": "management"},
        "department": "management",
        "department_label": "مدیریت",
        "is_active": True,
        "last_login": None,
        "last_activity_at": None,
        "created_at": "2026-10-16T10:00:00+00:00",
        "auth_version": 1,
        "roles": [
            {
                "id": 1,
                "key": "super_admin",
                "name": "مدیر کل (Super Admin)",
                "is_active": True,
                "is_system": True,
            }
        ],
        "summary": SUMMARY,
        "grants": grants,
        "effective": [],
        "no_access": [],
        "activity": [],
        "history": [],
        "is_self": uid == 1,
        "manageable": uid != 1,
        "can": {"update": True, "disable": uid != 1, "reset_sessions": True, "assign": uid != 1},
        **extra,
    }


ROLE = {
    "id": 5,
    "key": "custom-5",
    "name": "سرنخ",
    "description": "",
    "is_system": False,
    "is_active": True,
    "members": 2,
    "permissions": 1,
    "sensitive": 0,
    "scoped": 1,
    "domains": [{"key": "crm", "label": "CRM و فروش"}],
    "risk": "low",
    "grants": {"crm.leads.view": "own"},
    "member_list": [],
    "activity": [],
    "can": {"edit": True, "toggle": True, "delete": True, "duplicate": True},
    "authority": {"crm.leads.view": "team", "crm.leads.update": "team"},
    "registry": REGISTRY,
}


class FakeCore:
    def __init__(self):
        self.calls = []
        self.me = staff()
        self.revoked = False

    def __call__(self, request):
        path, method = request.url.path.removeprefix("/api/internal/v1"), request.method
        body = json.loads(request.content) if request.content else None
        self.calls.append((method, path, body))
        if path == "/auth/token":
            if body["password"] == "right-password":
                return httpx.Response(200, json={"access": "tok-access-one", "refresh": "tok-refresh-one"})
            return httpx.Response(
                403,
                json={"error": {"status": 403, "message": "شماره یا رمز عبور نادرست است.", "details": {}}},
            )
        if path == "/auth/otp/request":
            return httpx.Response(
                200, json={"resend_after": 60, "ttl": 120, "dev_code": "123456"}
            )
        if path == "/auth/otp/verify":
            if body.get("code") == "123456":
                return httpx.Response(200, json={"access": "tok-access-one", "refresh": "tok-refresh-one"})
            return httpx.Response(
                422,
                json={"error": {"status": 422, "message": "کد درست نیست.", "details": {}}},
            )
        if path == "/auth/refresh":
            return (
                httpx.Response(401, json={"error": {"status": 401, "message": "revoked"}})
                if self.revoked
                else httpx.Response(200, json={"access": "tok-access-two", "refresh": "tok-refresh-two"})
            )
        valid = ("Bearer tok-access-one", "Bearer tok-access-two")
        if self.revoked or request.headers.get("Authorization") not in valid:
            return httpx.Response(401, json={"error": {"status": 401, "message": "revoked"}})
        routes = {
            ("GET", "/me"): lambda: self.me,
            ("GET", "/access/users"): lambda: {
                "items": [staff(), staff(2, full_name="الهام موسوی")],
                "roles": [],
                "can": {"create": True, "assign": True, "update": True, "disable": True},
                "departments": [{"key": "sales", "label": "فروش"}],
            },
            ("GET", "/access/users/2"): lambda: staff(2),
            ("POST", "/access/users/2/disable"): lambda: staff(2, is_active=False),
            ("GET", "/access/roles"): lambda: {
                "items": [ROLE],
                "can": {"create": True, "update": True, "delete": True, "system": False},
            },
            ("GET", "/access/roles/5"): lambda: ROLE,
            ("GET", "/access/permissions"): lambda: (
                REGISTRY | {"roles": [{"role": ROLE, "grants": ROLE["grants"]}]}
            ),
            ("PUT", "/access/roles/5/permissions"): lambda: ROLE,
        }
        if (method, path) == ("GET", "/access/roles/9"):
            return httpx.Response(
                403, json={"error": {"status": 403, "message": "شما مجوز این عملیات را ندارید."}}
            )
        handler = routes.get((method, path))
        return (
            httpx.Response(200, json=handler())
            if handler
            else httpx.Response(404, json={"error": {"status": 404}})
        )


@pytest.fixture
def core(monkeypatch):
    fake = FakeCore()
    monkeypatch.setattr(client, "_transport", lambda: httpx.MockTransport(fake))
    return fake


@pytest.fixture
def signed_in(client_django, core):
    r = client_django.post("/login?method=password", {"phone": "09121000002", "password": "right-password"})
    assert r.status_code == 302
    return client_django


def otp_sign_in(client_django):
    r = client_django.post("/login", {"phone": "09121000002"})
    assert r.status_code == 302 and r["Location"] == "/login/code"
    page = client_django.get("/login/code")
    assert page.status_code == 200 and "کد تأیید" in page.content.decode()
    return client_django.post("/login/code", {"code": "123456"})


def test_otp_login_two_pages(client, core):
    r = otp_sign_in(client)
    assert r.status_code == 302 and r["Location"] == "/dashboard"
    assert "tok-" not in client.get("/dashboard").content.decode()


def test_otp_code_page_needs_a_pending_phone(client, core):
    assert client.get("/login/code").status_code == 302  # no session → back to step 1


def test_otp_wrong_code_stays_on_code_page(client, core):
    client.post("/login", {"phone": "09121000002"})
    r = client.post("/login/code", {"code": "999999"})
    assert r.status_code == 400 and "کد درست نیست" in r.content.decode()
    assert client.get("/dashboard").status_code == 302  # not signed in


def test_otp_request_error_shows_core_message(client, core, monkeypatch):
    from apps.core_api import client as core_api_client

    def boom(request, phone):
        raise core_api_client.CoreError(429, "زیاد")

    monkeypatch.setattr(core_api_client, "request_login_code", boom)
    r = client.post("/login", {"phone": "09121000002"})
    assert r.status_code == 400 and "زیاد" in r.content.decode()


@pytest.fixture
def client_django(client):
    return client


def test_anonymous_is_sent_to_login(client, core):
    r = client.get("/users")
    assert r.status_code == 302 and r["Location"] == "/login?next=%2Fusers"


def test_wrong_password_shows_core_message(client, core):
    r = client.post("/login?method=password", {"phone": "09121000002", "password": "nope"})
    assert r.status_code == 400 and "نادرست" in r.content.decode()


def test_login_keeps_tokens_server_side(signed_in, core):
    r = signed_in.get("/dashboard")
    html = r.content.decode()
    assert r.status_code == 200 and "کیوان صدری" in html
    assert "tok-" not in html  # tokens never reach the browser
    assert set(r.cookies) <= {"sa_admin_session", "csrftoken"}


def test_safe_next_redirect_only(client, core):
    r = client.post(
        "/login?next=https://evil.example/x&method=password",
        {"phone": "0912", "password": "right-password"},
    )
    assert r["Location"] == "/dashboard"


def test_revocation_ends_the_session_on_next_click(signed_in, core):
    core.revoked = True
    r = signed_in.get("/users")
    assert r.status_code == 302 and r["Location"].startswith("/login")
    assert signed_in.get("/dashboard").status_code == 302


def test_expired_access_token_is_refreshed_transparently(signed_in, core):
    session = signed_in.session
    session[client.SESSION_KEY] = {"access": "stale", "refresh": "tok-refresh-one"}
    session.save()
    assert signed_in.get("/dashboard").status_code == 200
    assert any(path == "/auth/refresh" for _, path, _ in core.calls)


def test_navigation_follows_grants(signed_in, core):
    core.me = staff(grants={"dashboard.view": "all", "repairs.tickets.view": "assigned"})
    html = signed_in.get("/dashboard").content.decode()
    assert 'href="/repairs"' in html and 'href="/users"' not in html and 'href="/finance"' not in html


def test_section_without_permission_is_403_page(signed_in, core):
    core.me = staff(grants={"dashboard.view": "all"})
    r = signed_in.get("/contracts")  # a section still «در حال آماده‌سازی»
    assert r.status_code == 403 and "۴۰۳ — دسترسی غیرمجاز" in r.content.decode()


def test_core_403_becomes_access_denied_page(signed_in, core):
    r = signed_in.get("/roles/9")
    assert r.status_code == 403 and "شما مجوز این عملیات را ندارید." in r.content.decode()


@pytest.mark.parametrize(
    "path",
    [
        "/dashboard",
        "/profile",
        "/users",
        "/users?view=table",
        "/users/2",
        "/users/2?tab=roles",
        "/users/2?tab=effective",
        "/roles",
        "/roles/5",
        "/roles/5?tab=permissions",
        "/permissions",
        "/permissions?mode=compare",
    ],
)
def test_pages_render(signed_in, core, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path
    assert 'class="app-shell"' in r.content.decode()


def test_disable_posts_to_core(signed_in, core):
    r = signed_in.post("/users/2/disable")
    assert r.status_code == 302 and ("POST", "/access/users/2/disable", None) in core.calls


def test_unknown_action_is_404(signed_in, core):
    assert signed_in.post("/users/2/explode").status_code == 404


def test_grant_preview_and_save(signed_in, core):
    preview = signed_in.post(
        "/roles/5/permissions/preview",
        {
            "perm": ["crm.leads.view", "crm.leads.update"],
            "scope:crm.leads.view": "team",
            "scope:crm.leads.update": "own",
        },
    )
    html = preview.content.decode()
    assert "تأیید تغییر مجوزها" in html and "ویرایش سرنخ‌ها" in html and "متعلق به خود ← تیم" in html
    grants = {"crm.leads.view": "team", "crm.leads.update": "own"}
    r = signed_in.post("/roles/5/permissions", {"grants": json.dumps(grants)})
    assert r.status_code == 302 and ("PUT", "/access/roles/5/permissions", {"grants": grants}) in core.calls


def test_logout_flushes_session(signed_in, core):
    signed_in.post("/logout")
    assert signed_in.get("/dashboard").status_code == 302


def test_login_lists_test_accounts_only_when_configured(client, core, settings):
    settings.TEST_ACCOUNTS_PASSWORD = ""
    assert "حساب‌های آزمایشی" not in client.get("/login").content.decode()
    settings.TEST_ACCOUNTS_PASSWORD = "Dev-Only-Pass-1"
    html = client.get("/login").content.decode()
    assert "حساب‌های آزمایشی" in html and 'data-fill-phone="09121000106"' in html and "Dev-Only-Pass-1" in html


def test_production_refuses_test_accounts(monkeypatch):
    import importlib

    from django.core.exceptions import ImproperlyConfigured

    monkeypatch.setenv("TEST_ACCOUNTS_PASSWORD", "x")
    monkeypatch.setenv("DJANGO_SECRET_KEY", "k" * 60)
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "admin.example")
    import config.settings.base as base

    importlib.reload(base)
    with pytest.raises(ImproperlyConfigured, match="TEST_ACCOUNTS_PASSWORD"):
        importlib.reload(importlib.import_module("config.settings.production"))
    monkeypatch.delenv("TEST_ACCOUNTS_PASSWORD")
    importlib.reload(base)


def test_toman_input_parsing():
    from apps.console.views import _toman

    assert _toman("۲,۴۷۰,۰۰۰,۰۰۰") == 2470000000 and _toman("2470000000") == 2470000000 and _toman("") is None


def test_catalog_price_form_posts_integer_toman(signed_in, core, monkeypatch):
    sent = []
    real = client.call

    def spy(request, method, path, **kwargs):
        if path.startswith("/catalog/"):
            sent.append((method, path, kwargs.get("json")))
            return {}
        return real(request, method, path, **kwargs)

    monkeypatch.setattr(client, "call", spy)
    r = signed_in.post(
        "/catalog/variants/7", {"form": "price", "price_min": "۳,۰۰۰,۰۰۰,۰۰۰", "price_max": "3500000000"}
    )
    assert r.status_code == 302
    assert sent == [
        ("PUT", "/catalog/variants/7/price", {"price_min_toman": 3000000000, "price_max_toman": 3500000000})
    ]


# ── catalog create / edit device ─────────────────────────────────────────────────────────────────────

CATALOG = {
    "items": [],
    "categories": [
        {"id": 1, "slug": "hair-removal", "name_fa": "لیزر موهای زائد", "parent_id": None},
        {"id": 2, "slug": "diode", "name_fa": "لیزر دایود", "parent_id": 1},
    ],
    "brands": [{"id": 3, "slug": "alma", "name": "Alma Lasers", "country_fa": "اسرائیل"}],
    "applications": {"hair": "موهای زائد", "skin": "مراقبت پوست"},
    "can": {
        "model_create": True,
        "model_update": True,
        "variant_create": True,
        "variant_update": True,
        "pricing": False,
        "publish": True,
        "media": True,
        "brand_create": True,
        "brand_update": True,
        "category_update": True,
    },
}
MODEL = {
    "id": 9,
    "slug": "new-laser",
    "name": "New Laser",
    "name_fa": "",
    "technology": "دایود",
    "brand": {"id": 3, "name": "Alma Lasers"},
    "category": {"id": 2, "name_fa": "لیزر دایود"},
    "is_published": False,
    "is_featured": False,
    "sort_order": 100,
    "applications": ["hair"],
    "summary": "",
    "variants": [],
    "brand_id": 3,
    "category_id": 2,
    "skin_types": "",
    "benefits": ["الف"],
    "certifications": [],
    "released_at": None,
    "media": [],
    "faqs": [],
    "category_parent_id": 1,
    "activity": [],
    "can": CATALOG["can"],
}


BRAND = {
    "id": 3,
    "slug": "alma",
    "name": "Alma Lasers",
    "name_fa": "",
    "country": "Israel",
    "country_fa": "اسرائیل",
    "models": [{"id": 9, "name": "New Laser", "is_published": False}],
    "can": CATALOG["can"],
}
CATEGORY = {
    "id": 1,
    "slug": "hair-removal",
    "name_fa": "لیزر موهای زائد",
    "name_en": "Hair removal",
    "description": "",
    "consumables": "",
    "parent": None,
    "can": CATALOG["can"],
}
GETS = {"/catalog/brands/3": BRAND, "/catalog/categories/1": CATEGORY}


@pytest.fixture
def catalog_core(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if path.startswith("/catalog"):
            calls.append((method, path, kwargs))
            if method == "GET":
                return CATALOG if path == "/catalog/models" else GETS.get(path, MODEL)
            return {"id": 9}
        return real(request, method, path, **kwargs)

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize(
    "path",
    [
        "/catalog/models/new",
        "/catalog/models/9",
        "/catalog/models/9/variants/new",
        "/catalog/brands/new",
        "/catalog/brands/3",
        "/catalog/categories/1",
    ],
)
def test_catalog_editor_pages_render(signed_in, catalog_core, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path
    html = r.content.decode()
    if path == "/catalog/models/new":
        assert 'name="applications"' in html and 'name="certifications"' in html and 'name="benefits"' in html
        assert '<optgroup label="لیزر موهای زائد">' in html  # only sub-categories are selectable
    if path.endswith("variants/new"):
        assert 'name="spec_wavelength"' in html and 'name="inspection_status"' in html
        assert 'name="price_min"' not in html  # this user has no pricing permission


def test_model_create_sends_all_fields(signed_in, catalog_core):
    r = signed_in.post(
        "/catalog/models/new",
        {
            "name": "New Laser",
            "slug": "New-Laser",
            "technology": "دایود",
            "brand_id": "3",
            "category_id": "2",
            "applications": ["hair", "skin"],
            "certifications": ["CE"],
            "benefits": "سریع\n\nبی‌درد\n",
            "is_featured": "on",
        },
    )
    assert r.status_code == 302 and r["Location"] == "/catalog/models/9"
    method, path, kwargs = catalog_core[-1]
    body = kwargs["json"]
    assert (method, path) == ("POST", "/catalog/models/new")
    assert (
        body["slug"] == "new-laser"
        and body["benefits"] == ["سریع", "بی‌درد"]
        and body["applications"] == ["hair", "skin"]
    )
    assert body["is_featured"] is True and body["certifications"] == ["CE"]


def test_media_upload_is_forwarded_as_multipart(signed_in, catalog_core):
    from django.core.files.uploadedfile import SimpleUploadedFile

    f = SimpleUploadedFile("a.png", b"\x89PNG\r\n\x1a\nxx", content_type="image/png")
    r = signed_in.post("/catalog/models/9", {"section": "media", "file": f, "kind": "image", "alt": "عکس"})
    assert r.status_code == 302
    method, path, kwargs = catalog_core[-1]
    assert (method, path) == ("POST", "/catalog/models/9/media")
    assert kwargs["files"]["file"][0] == "a.png" and kwargs["data"] == {"kind": "image", "alt": "عکس"}


def test_several_files_upload_with_kind_from_type_and_numbered_alt(signed_in, catalog_core):
    from django.core.files.uploadedfile import SimpleUploadedFile

    files = [
        SimpleUploadedFile("a.png", b"x", content_type="image/png"),
        SimpleUploadedFile("demo.mp4", b"y", content_type="video/mp4"),
    ]
    r = signed_in.post("/catalog/models/9", {"section": "media", "file": files, "alt": "نما"})
    assert r.status_code == 302 and r["Location"].endswith("#media")
    sent = [k["data"] for m, p, k in catalog_core if p == "/catalog/models/9/media"]
    assert sent == [{"kind": "image", "alt": "نما — ۱"}, {"kind": "video", "alt": "نما — ۲"}]


@pytest.mark.parametrize(
    ("item", "to", "order"),
    [(13, "first", [13, 11, 12]), (11, "down", [12, 11, 13]), (12, "up", [12, 11, 13])],
)
def test_media_move_sends_the_new_order(signed_in, catalog_core, monkeypatch, item, to, order):
    media = [{"id": i, "kind": "image", "alt": "a", "url": "/m"} for i in (11, 12, 13)]
    GETS["/catalog/models/9"] = MODEL | {"media": media}
    try:
        signed_in.post("/catalog/models/9", {"section": "media_move", "media": str(item), "to": to})
    finally:
        GETS.pop("/catalog/models/9")
    assert catalog_core[-1][:2] == ("PUT", "/catalog/models/9/media/order")
    assert catalog_core[-1][2]["json"] == {"ids": order}


def test_model_page_marks_main_image_and_edits_faq(signed_in, catalog_core):
    media = [
        {"id": 21, "kind": "video", "alt": "دمو", "url": "/v.mp4"},
        {"id": 22, "kind": "image", "alt": "روبه‌رو", "url": "/a.png"},
    ]
    GETS["/catalog/models/9"] = MODEL | {
        "media": media,
        "faqs": [{"id": 5, "question": "؟", "answer": "بله"}],
    }
    try:
        html = signed_in.get("/catalog/models/9").content.decode()
    finally:
        GETS.pop("/catalog/models/9")
    assert (
        html.count("تصویر اصلی</span>") == 1 and 'value="faq_edit"' in html and 'type="file" multiple' in html
    )
    assert 'href="/catalog/brands/3"' in html and 'href="/catalog/categories/1"' in html
    signed_in.post(
        "/catalog/models/9", {"section": "faq_edit", "faq": "5", "question": "چرا؟", "answer": "چون"}
    )
    assert catalog_core[-1] == ("PATCH", "/catalog/faqs/5", {"json": {"question": "چرا؟", "answer": "چون"}})


def test_brand_and_category_edits_go_to_core(signed_in, catalog_core):
    signed_in.post(
        "/catalog/brands/3", {"name": "Alma", "name_fa": "آلما", "country": "Israel", "country_fa": "اسرائیل"}
    )
    assert catalog_core[-1][:2] == ("PATCH", "/catalog/brands/3")
    assert catalog_core[-1][2]["json"]["name_fa"] == "آلما"
    signed_in.post("/catalog/categories/1", {"name_fa": "لیزر", "name_en": "Laser", "consumables": "تیپ"})
    assert catalog_core[-1][2]["json"] == {
        "name_fa": "لیزر",
        "name_en": "Laser",
        "description": "",
        "consumables": "تیپ",
    }


def test_draft_model_and_empty_brand_can_be_deleted(signed_in, catalog_core, monkeypatch):
    can = CATALOG["can"] | {"model_delete": True, "brand_delete": True}
    GETS["/catalog/models/9"] = MODEL | {"can": can, "is_published": False, "delete_blockers": []}
    GETS["/catalog/brands/3"] = BRAND | {"can": can, "models": []}
    try:
        html = signed_in.get("/catalog/models/9").content.decode()
        assert 'action="/catalog/models/9/delete"' in html
        assert 'value="delete"' in signed_in.get("/catalog/brands/3").content.decode()
        GETS["/catalog/models/9"]["delete_blockers"] = ["سرنخ فروش به این مدل اشاره می‌کند."]
        html = signed_in.get("/catalog/models/9").content.decode()
        assert "سرنخ فروش" in html and 'action="/catalog/models/9/delete"' not in html
    finally:
        GETS.pop("/catalog/models/9")
        GETS["/catalog/brands/3"] = BRAND
    fake = client.call
    monkeypatch.setattr(
        client,
        "call",
        lambda r, m, p, **kw: {"variants": ["A"], "media": 2} if m == "DELETE" else fake(r, m, p, **kw),
    )
    r = signed_in.post("/catalog/models/9/delete")
    assert r.status_code == 302 and r["Location"] == "/catalog"
    r = signed_in.post("/catalog/brands/3", {"action": "delete"})
    assert r.status_code == 302 and r["Location"] == "/catalog"


def test_variant_create_collects_specs(signed_in, catalog_core):
    signed_in.post(
        "/catalog/models/9/variants/new",
        {
            "sku": "NL-1",
            "title": "نو",
            "condition": "new",
            "availability": "in_showroom",
            "spec_wavelength": "808 nm",
            "spec_power": "",
            "manufacture_year": "2025",
            "is_active": "on",
        },
    )
    body = catalog_core[-1][2]["json"]
    assert body["specs"] == {"wavelength": "808 nm"} and body["manufacture_year"] == 2025
    assert "price_min_toman" not in body  # no pricing permission → no price sent


def _listed(mid, name, published, variants, images=1, **extra):
    return MODEL | {
        "id": mid,
        "name": name,
        "is_published": published,
        "variants": variants,
        "main_image": "/media/a.png" if images else None,
        "image_count": images,
        "video_count": 0,
        "faq_count": 0,
        "has_summary": True,
        "benefit_count": 1,
        "parent_category": {"id": 1, "name_fa": "لیزر موهای زائد"},
        "created_at": "2026-01-01T10:00:00+00:00",
        "updated_at": "2026-01-02T10:00:00+00:00",
        "price_updated_at": None,
        **extra,
    }


VARIANT_ROW = {
    "id": 70,
    "sku": "AL-1",
    "title": "نو، ۲۰۲۵",
    "condition": "new",
    "availability": "in_showroom",
    "import_eta": None,
    "price_min_toman": None,
    "price_max_toman": None,
    "installment_eligible": True,
    "is_active": True,
    "manufacture_year": 2025,
    "handpieces": 2,
    "specs": {"power": "1"},
    "health_score": None,
}


def test_catalog_list_cards_show_content_status_and_variants(signed_in, catalog_core, monkeypatch):
    items = [
        _listed(1, "Soprano", True, [VARIANT_ROW]),
        _listed(2, "Empty Draft", False, [], images=0),
    ]
    monkeypatch.setitem(CATALOG, "items", items)
    html = signed_in.get("/catalog").content.decode()
    assert html.count('class="card product-card"') == 2
    assert "AL-1" in html and 'href="/catalog/models/2/variants/new"' in html
    assert "برای انتشار، تصویر و واریانت فعال لازم است" in html  # draft without image/variant
    assert "check-chip is-required" in html and "check-chip is-ok" in html
    only_incomplete = signed_in.get("/catalog?status=incomplete").content.decode()
    assert "Empty Draft" in only_incomplete and "Soprano" in only_incomplete  # Soprano has no video/FAQ
    assert "Empty Draft" not in signed_in.get("/catalog?status=published").content.decode()
    by_sku = signed_in.get("/catalog?q=al-1").content.decode()
    assert "Soprano" in by_sku and "Empty Draft" not in by_sku


def test_variant_form_is_grouped_by_site_location(signed_in, catalog_core):
    html = signed_in.get("/catalog/models/9/variants/new").content.decode()
    assert html.count('class="form-section"') >= 4 and "data-variant-editor" in html
    assert 'data-when="condition" data-values="used refurbished"' in html
    assert 'data-when="availability" data-values="importing"' in html


def test_catalog_filters_by_category_time_and_price(signed_in, catalog_core, monkeypatch):
    from datetime import timedelta

    from django.utils import timezone

    recent = (timezone.now() - timedelta(days=2)).isoformat()
    cheap = VARIANT_ROW | {
        "id": 71,
        "sku": "CH-1",
        "price_min_toman": 900_000_000,
        "price_max_toman": 1_100_000_000,
    }
    pricey = VARIANT_ROW | {
        "id": 72,
        "sku": "PR-1",
        "price_min_toman": 4_000_000_000,
        "price_max_toman": 5_000_000_000,
    }
    items = [
        _listed(1, "Cheap Laser", True, [cheap], updated_at=recent, price_updated_at=recent),
        _listed(
            2,
            "Pricey Laser",
            True,
            [pricey],
            category={"id": 5, "name_fa": "هایفو"},
            parent_category={"id": 4, "name_fa": "سفت‌کننده"},
        ),
        _listed(3, "Ask Price", False, [VARIANT_ROW]),
    ]
    monkeypatch.setitem(CATALOG, "items", items)

    def names(query):
        html = signed_in.get(f"/catalog?{query}").content.decode()
        return {n for n in ("Cheap Laser", "Pricey Laser", "Ask Price") if f">{n}</bdi>" in html}

    assert names("category=4") == {"Pricey Laser"}  # top-level category includes its sub-categories
    assert names("category=5") == {"Pricey Laser"}
    assert names("time=updated_7") == {"Cheap Laser"}
    assert names("time=price_30") == {"Cheap Laser"}
    assert names("time=stale_90") == {"Pricey Laser", "Ask Price"}
    assert names("price_min=۲,۰۰۰,۰۰۰,۰۰۰") == {"Pricey Laser"}  # Persian digits as typed
    assert names("price_max=1000000000") == {"Cheap Laser"}  # ranges overlap
    assert names("no_price=1") == {"Ask Price"}
    html = signed_in.get("/catalog?sort=price_desc").content.decode()
    assert html.index("Pricey Laser") < html.index("Cheap Laser") < html.index("Ask Price")
    assert "حذف فیلترها" in signed_in.get("/catalog?time=updated_7").content.decode()


# ── customer devices (proposal 003) ──────────────────────────────────────────────────────────────────

DEVICE_CAN = {
    "create": True,
    "update": True,
    "verify": True,
    "maintenance": True,
    "transfer": True,
    "print": True,
}
DEVICE = {
    "id": 4,
    "passport_code": "SA-7K2M-9QXD-4HFA",
    "serial": "STI-24-0A7731",
    "model": {"id": 2, "name": "Soprano Titanium", "name_fa": "", "brand": "Alma Lasers"},
    "owner": {"id": 8, "full_name": "کلینیک نمونه", "phone": "+989121000201"},
    "source": "sadra_ako",
    "verification": "pending",
    "status": "active",
    "nickname": "شعبه‌ی ونک",
    "manufacture_year": 2024,
    "purchased_at": "2025-09-01",
    "warranty_until": "2027-09-01",
    "warranty_state": "valid",
    "created_at": "2026-10-18T10:00:00+00:00",
}
CHOICES = {
    "models": [{"id": 2, "name": "Soprano Titanium", "name_fa": "", "brand__name": "Alma Lasers"}],
    "personas": [["clinic_manager", "مدیر کلینیک"]],
    "entry_kinds": [["pm", "سرویس دوره‌ای"], ["correction", "اصلاحیه"]],
    "transfer_reasons": [["resale", "فروش دست دوم"]],
    "sources": [["sadra_ako", "خرید از صدرا آکو"], ["external", "خرید از جای دیگر"]],
    "verifications": [["pending", "در انتظار تأیید"], ["verified", "تأییدشده"]],
}
DEVICE_DETAIL = (
    DEVICE
    | CHOICES
    | {
        "sold_variant": None,
        "retired_reason": "",
        "verified_by": "",
        "verified_at": None,
        "shot_count": 395000,
        "passport_url": "http://localhost:8100/passport/SA-7K2M-9QXD-4HFA",
        "model_variants": [],
        "entries": [
            {
                "id": 31,
                "kind": "pm",
                "kind_label": "سرویس دوره‌ای",
                "performed_on": "2026-10-01",
                "shot_count": 395000,
                "note": "یادداشت",
                "technician": "کارشناس",
                "outside": False,
                "by_owner": False,
                "created_by": "کارشناس",
                "corrects": None,
            },
        ],
        "transfers": [],
        "activity": [],
        "can": DEVICE_CAN,
    }
)


@pytest.fixture
def devices_core(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if path.startswith("/devices") or path.startswith("/catalog"):
            calls.append((method, path, kwargs))
            if path == "/catalog/models":
                return CATALOG
            if path == "/devices":
                if method == "POST":
                    return DEVICE
                return {
                    "items": [DEVICE],
                    "total": 1,
                    "page": 1,
                    "pages": 1,
                    "pending": 1,
                    "can": DEVICE_CAN,
                } | CHOICES
            if path == "/devices/customer-lookup":
                return {
                    "found": kwargs["params"]["phone"].endswith("1"),
                    "full_name": "کلینیک نمونه",
                    "devices": 2,
                }
            return DEVICE_DETAIL
        return real(request, method, path, **kwargs)

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize("path", ["/devices", "/devices/new", "/devices/4", "/devices/4/qr"])
def test_device_pages_render(signed_in, devices_core, monkeypatch, path):
    if path.endswith("/qr"):
        monkeypatch.setitem(DEVICE_DETAIL, "svg", "<svg></svg>")
    r = signed_in.get(path)
    assert r.status_code == 200, path
    html = r.content.decode()
    if path == "/devices":
        assert "SA-7K2M-9QXD-4HFA" in html and "در انتظار کارشناسی" in html and "۲ مهر" not in html
    if path == "/devices/4":
        assert 'value="verify"' in html and 'value="transfer"' in html and 'data-values="correction"' in html
        assert "۳۹۵,۰۰۰" in html or "۳۹۵٬۰۰۰" in html


def test_device_register_sends_typed_values(signed_in, devices_core):
    r = signed_in.post(
        "/devices/new",
        {
            "phone": "0912 100 0201",
            "model_id": "2",
            "serial": "STI-1",
            "source": "external",
            "sold_variant_id": "70",
            "purchased_at": "2025-09-01",
            "shot_count": "۱۲۰,۰۰۰",
        },
    )
    assert r.status_code == 302 and r["Location"] == "/devices/4"
    body = next(k["json"] for m, p, k in devices_core if (m, p) == ("POST", "/devices"))
    assert body["shot_count"] == 120000 and body["sold_variant_id"] is None  # external → no sold variant
    assert "warranty_until" not in body and body["model_id"] == 2


@pytest.mark.parametrize(
    ("form", "call"),
    [
        ({"action": "verify"}, ("POST", "/devices/4/verify", {"approve": True, "note": ""})),
        (
            {"action": "reject", "note": "پلاک ناخوانا"},
            ("POST", "/devices/4/verify", {"approve": False, "note": "پلاک ناخوانا"}),
        ),
        ({"action": "retire", "reason": "صادر شد"}, ("POST", "/devices/4/retire", {"reason": "صادر شد"})),
    ],
)
def test_device_actions(signed_in, devices_core, form, call):
    r = signed_in.post("/devices/4", form)
    assert r.status_code == 302 and "#summary" in r["Location"]
    assert (devices_core[-1][0], devices_core[-1][1], devices_core[-1][2]["json"]) == call


def test_device_entry_and_lookup(signed_in, devices_core):
    signed_in.post(
        "/devices/4", {"action": "entry", "kind": "pm", "performed_on": "2026-10-18", "shot_count": "400000"}
    )
    sent = devices_core[-1][2]["json"]
    assert sent["shot_count"] == 400000 and sent["corrects_id"] is None
    assert (
        "کلینیک نمونه" in signed_in.get("/devices/customer-lookup", {"phone": "09121000201"}).content.decode()
    )
    new = signed_in.get("/devices/customer-lookup", {"phone": "09121000200"}).content.decode()
    assert 'name="full_name"' in new and 'name="persona"' in new


# ── showroom (proposal 004) ──────────────────────────────────────────────────────────────────────────

SHOWROOM_CAN = {"slots": True, "update": True, "update_all": True, "waitlist": True}
APPT = {
    "id": 5,
    "code": "SA-A-7K2M9Q",
    "status": "confirmed",
    "status_label": "تأییدشده",
    "outcome": "",
    "outcome_label": "",
    "starts_at": "2026-10-20T06:30:00+00:00",
    "ends_at": "2026-10-20T07:30:00+00:00",
    "slot_id": 9,
    "customer": {"id": 1, "full_name": "کلینیک نمونه", "phone": "+989121000201", "persona": "مدیر کلینیک"},
    "device": {"model": "Soprano Titanium", "title": "نو", "sku": "ALM-1", "slug": "soprano"},
    "rep": {"id": 2, "full_name": "کارشناس فروش", "user_id": 1},
    "customer_note": "",
    "staff_note": "",
    "reschedules": 0,
    "cancel_reason": "",
    "created_at": "2026-10-18T10:00:00+00:00",
}
SHOWROOM = {
    "/showroom/dashboard": {
        "date": "2026-10-20",
        "agenda": [APPT],
        "reps": [{"id": 2, "full_name": "کارشناس فروش", "specialty": ""}],
        "kpis": {
            "today": 1,
            "next7": 3,
            "attendance_rate": 80,
            "no_show_rate": 20,
            "purchase_rate": 50,
            "cancel_rate": 10,
            "waiting": 2,
            "capacity_today": 18,
        },
        "pending_outcome": [APPT],
        "can": SHOWROOM_CAN,
    },
    "/showroom/week": {
        "start": "2026-10-20",
        "days": [
            {
                "date": "2026-10-20",
                "closed": False,
                "slots": [
                    {
                        "id": 9,
                        "starts_at": APPT["starts_at"],
                        "ends_at": APPT["ends_at"],
                        "capacity": 2,
                        "appointments": [
                            {
                                "id": 5,
                                "customer": "کلینیک نمونه",
                                "device": "Soprano",
                                "rep": "x",
                                "status": "confirmed",
                            }
                        ],
                    }
                ],
            }
        ],
        "can": SHOWROOM_CAN,
    },
    "/showroom/appointments": {
        "items": [APPT],
        "total": 1,
        "page": 1,
        "pages": 1,
        "when": "upcoming",
        "reps": [{"id": 2, "full_name": "کارشناس فروش"}],
        "can": SHOWROOM_CAN,
    },
    "/showroom/appointments/5": APPT
    | {
        "free_slots": [{"id": 11, "starts_at": APPT["starts_at"], "rep": "x"}],
        "outcomes": [["purchase", "خرید"]],
        "history": [],
        "past_start": True,
        "can": SHOWROOM_CAN | {"this": True},
        "other_visits": 0,
    },
    "/showroom/waitlist": {
        "groups": [
            {
                "variant": {
                    "id": 3,
                    "model": "Pico",
                    "title": "نو",
                    "availability": "importing",
                    "import_eta": "2026-11-01",
                },
                "entries": [
                    {
                        "id": 8,
                        "status": "waiting",
                        "customer": "x",
                        "phone": "+989120000000",
                        "created_at": "2026-10-18T10:00:00+00:00",
                        "offered_at": None,
                    }
                ],
            }
        ],
        "can": SHOWROOM_CAN,
    },
    "/showroom/reps": {
        "reps": [
            {
                "id": 2,
                "user_id": 1,
                "full_name": "کارشناس فروش",
                "specialty": "",
                "is_active": True,
                "sort_order": 1,
                "upcoming": 3,
            }
        ],
        "candidates": [{"id": 4, "full_name": "دیگری"}],
        "can": SHOWROOM_CAN,
    },
}


@pytest.fixture
def showroom_core(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if path.startswith("/showroom"):
            calls.append((method, path, kwargs))
            if method == "GET":
                return SHOWROOM[path]
            if path == "/showroom/slots/generate":
                return {"created": 42, "dry_run": kwargs["json"]["dry_run"]}
            if path == "/showroom/days/capacity":
                return {"slots": 9, "booked": 1}
            return {"offered": 2}
        return real(request, method, path, **kwargs)

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize(
    "path",
    [
        "/showroom",
        "/showroom/week",
        "/showroom/appointments",
        "/showroom/appointments/5",
        "/showroom/waitlist",
        "/showroom/reps",
        "/showroom/slots",
    ],
)
def test_showroom_pages_render(signed_in, showroom_core, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path
    html = r.content.decode()
    if path == "/showroom":
        assert "کلینیک نمونه" in html and "۸۰٪" in html and "نیازمند ثبت نتیجه" in html
    if path == "/showroom/appointments/5":
        assert 'data-when="status"' in html and 'value="move"' in html and "09121000201" in html


def test_showroom_actions_send_the_right_bodies(signed_in, showroom_core):
    signed_in.post(
        "/showroom/appointments/5", {"action": "visit", "status": "no_show", "outcome": "purchase"}
    )
    assert showroom_core[-1][2]["json"]["outcome"] == ""  # no outcome without attendance
    r = signed_in.post(
        "/showroom/slots",
        {
            "action": "preview",
            "agency": "demo",
            "first_day": "2026-10-20",
            "last_day": "2026-10-30",
            "weekdays": ["5", "6"],
            "from_hour": "10",
            "to_hour": "18",
            "minutes": "60",
            "capacity": "2",
        },
    )
    assert "۴۲ زمان جدید" in r.content.decode() and showroom_core[-1][2]["json"]["weekdays"] == [5, 6]
    assert showroom_core[-1][2]["json"]["agency"] == "demo"
    signed_in.post("/showroom/day", {"date": "2026-10-20", "capacity": "0", "agency": "demo"})
    assert showroom_core[-1][2]["json"] == {"date": "2026-10-20", "capacity": 0, "agency": "demo"}
    signed_in.post("/showroom/waitlist", {"variant_id": "3", "count": "2"})
    assert showroom_core[-1][1] == "/showroom/waitlist/offer"


# ── CRM (proposal 005) ───────────────────────────────────────────────────────────────────────────────

CRM_CAN = {
    "create": True,
    "update": True,
    "followups": True,
    "reassign": True,
    "customers": True,
    "customers_update": True,
    "scope": "team",
}
CRM_CHOICES = {
    "stages": [
        ["new", "جدید"],
        ["contacted", "تماس گرفته شد"],
        ["showroom", "بازدید شوروم"],
        ["negotiation", "مذاکره"],
        ["won", "خرید"],
        ["lost", "از دست رفت"],
    ],
    "sources": [["phone", "تماس تلفنی"]],
    "personas": [["salon", "سالن زیبایی"]],
    "lost_reasons": [["price", "قیمت"]],
    "followup_kinds": [["call", "تماس"]],
}
LEAD = {
    "id": 7,
    "full_name": "سالن رز",
    "phone": "+989125553000",
    "org_name": "",
    "persona": "salon",
    "persona_label": "سالن زیبایی",
    "source": "phone",
    "source_label": "تماس تلفنی",
    "interest": "هایفو",
    "variant": None,
    "stage": "new",
    "stage_label": "جدید",
    "lost_reason": "",
    "lost_reason_label": "",
    "owner": {"id": 1, "full_name": "کارشناس"},
    "team": "فروش تهران",
    "value_estimate_toman": 2_500_000_000,
    "customer_id": None,
    "next_due": "2026-10-17T08:00:00+00:00",
    "overdue": True,
    "created_at": "2026-10-16T08:00:00+00:00",
    "updated_at": "2026-10-17T08:00:00+00:00",
    "closed_at": None,
}
CRM = {
    "/crm/leads": {
        "columns": [
            {"stage": k, "label": label, "leads": [LEAD] if k == "new" else [], "value": 0}
            for k, label in CRM_CHOICES["stages"]
        ],
        "kpis": {"open": 1, "overdue": 1, "today": 0, "win_rate": 40, "pipeline_value": 2_500_000_000},
        "owners": [{"id": 1, "full_name": "کارشناس"}],
        "can": CRM_CAN,
    }
    | CRM_CHOICES,
    "/crm/leads/7": LEAD
    | {
        "timeline": [
            {
                "id": 1,
                "kind": "call",
                "kind_label": "تماس",
                "body": "بودجه ۲ میلیارد",
                "from_stage": "",
                "to_stage": "",
                "actor": "کارشناس",
                "created_at": "2026-10-17T08:00:00+00:00",
            }
        ],
        "followups": [
            {
                "id": 3,
                "kind": "call",
                "kind_label": "تماس",
                "title": "تماس دوم",
                "due_at": "2026-10-17T08:00:00+00:00",
                "assignee": "کارشناس",
                "assignee_id": 1,
                "done_at": None,
                "result": "",
                "overdue": True,
            }
        ],
        "visits": [],
        "can": CRM_CAN | {"edit": True, "follow": True, "mine": True},
        "owners": [{"id": 1, "full_name": "کارشناس"}],
    }
    | CRM_CHOICES,
    "/crm/followups": {
        "items": [
            {
                "id": 3,
                "title": "تماس دوم",
                "kind_label": "تماس",
                "due_at": "2026-10-17T08:00:00+00:00",
                "lead": {"id": 7, "full_name": "سالن رز", "phone": "+989125553000", "stage_label": "جدید"},
                "assignee": "کارشناس",
                "bucket": "overdue",
            }
        ],
        "all": False,
        "can": CRM_CAN,
    },
    "/crm/customers": {
        "items": [
            {
                "id": 9,
                "full_name": "سالن رز",
                "phone": "+989125553000",
                "email": "",
                "persona": "salon",
                "persona_label": "سالن زیبایی",
                "has_login": True,
                "created_at": "2026-10-16T08:00:00+00:00",
                "devices": 1,
                "visits": 2,
                "open_leads": 1,
            }
        ],
        "total": 1,
        "page": 1,
        "pages": 1,
        "personas": [["salon", "سالن زیبایی"]],
        "can": CRM_CAN,
    },
    "/crm/customers/9": {
        "id": 9,
        "full_name": "سالن رز",
        "phone": "+989125553000",
        "email": "",
        "persona": "salon",
        "persona_label": "سالن زیبایی",
        "has_login": True,
        "created_at": "2026-10-16T08:00:00+00:00",
        "devices": [],
        "visits": [],
        "leads": [LEAD],
        "hidden_leads": 1,
        "personas": [["salon", "سالن زیبایی"]],
        "can": CRM_CAN,
    },
}


@pytest.fixture
def crm_core(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if path.startswith("/crm"):
            calls.append((method, path, kwargs))
            if method == "GET":
                return CRM[path]
            return (
                {"id": 7, "created": True}
                if path == "/crm/leads"
                else CRM.get(path.rsplit("/", 1)[0], {"id": 7})
            )
        return real(request, method, path, **kwargs)

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize(
    "path", ["/crm", "/crm/new", "/crm/leads/7", "/crm/followups", "/customers", "/customers/9"]
)
def test_crm_pages_render(signed_in, crm_core, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path
    html = r.content.decode()
    if path == "/crm":
        assert "سالن رز" in html and "تماس گرفتم" in html and "عقب‌افتاده" in html
    if path == "/crm/leads/7":
        assert "stage-steps" in html and 'value="done"' in html and "بودجه ۲ میلیارد" in html
    if path == "/customers/9":
        assert "خارج از محدوده" in html


def test_crm_actions_send_the_right_bodies(signed_in, crm_core):
    r = signed_in.post(
        "/crm/new",
        {
            "full_name": "سالن رز",
            "phone": "0912 555 3000",
            "persona": "salon",
            "source": "phone",
            "value_estimate_toman": "۲,۵۰۰,۰۰۰,۰۰۰",
        },
    )
    assert (
        r["Location"] == "/crm/leads/7" and crm_core[-1][2]["json"]["value_estimate_toman"] == 2_500_000_000
    )
    r = signed_in.post("/crm/leads/7", {"action": "stage", "stage": "contacted", "back": "/crm?owner=me"})
    assert crm_core[-1][1] == "/crm/leads/7/stage" and r["Location"] == "/crm?owner=me"
    signed_in.post("/crm/leads/7", {"action": "done", "followup": "3", "result": "جواب داد"})
    assert crm_core[-1][1] == "/crm/followups/3/done" and crm_core[-1][2]["json"] == {"result": "جواب داد"}
    signed_in.post(
        "/crm/leads/7", {"action": "followups", "title": "تماس", "due_at": "2026-10-20T11:00", "kind": "call"}
    )
    assert crm_core[-1][2]["json"]["due_at"] == "2026-10-20T11:00"
    r = signed_in.post("/crm/leads/7", {"action": "note", "body": "x", "back": "https://evil.example"})
    assert r["Location"] == "/crm/leads/7"


def test_showroom_filter_by_agency(signed_in, showroom_core, monkeypatch):
    branch = {"name": "شعبه نمونه", "slug": "demo", "city": "تهران"}
    payload = SHOWROOM["/showroom/appointments"]
    monkeypatch.setitem(payload, "agencies", [branch])
    monkeypatch.setitem(payload["items"][0], "agency", branch)
    html = signed_in.get("/showroom/appointments?agency=demo").content.decode()
    assert 'value="demo" selected' in html and html.count("شعبه نمونه") >= 2
    assert showroom_core[-1][2]["params"]["agency"] == "demo"


def test_personal_showroom_alert(signed_in, showroom_core, monkeypatch):
    alert = {
        "id": 17,
        "agency": "تهران",
        "appointment": 5,
        "device": "Example",
        "code": "SA-A-TEST",
        "starts_at": APPT["starts_at"],
    }
    monkeypatch.setitem(SHOWROOM["/showroom/dashboard"], "alerts", [alert])
    html = signed_in.get("/showroom").content.decode()
    assert "رزرو جدید" in html and "SA-A-TEST" in html and "/showroom/alerts/17/read" in html
    assert signed_in.post("/showroom/alerts/17/read").status_code == 302
    assert showroom_core[-1][:2] == ("POST", "/showroom/alerts/17/read")


def test_rep_update_preserves_agency(signed_in, showroom_core):
    response = signed_in.post("/showroom/reps", {"user_id": "1", "agency": "rasht", "is_active": "on"})
    assert response.status_code == 302
    assert showroom_core[-1][2]["json"]["agency"] == "rasht"
    count = len(showroom_core)
    signed_in.post("/showroom/reps", {"user_id": "1"})
    assert len(showroom_core) == count
