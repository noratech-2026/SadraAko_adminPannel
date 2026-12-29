"""Back office pages. Every read and write goes to the core internal API; the core enforces permissions,
record scopes and escalation rules. These views only render, and turn core errors into pages/toasts."""

import functools
import json
import time
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.core_api import client
from apps.core_api.client import CoreError

from . import formatting, test_accounts
from .navigation import section

PER_PAGE = 12


def redirect_to_section(request, path, anchor):
    """After saving one section of a long page, land on that section (`#…`). HTMX's boosted redirect drops
    URL fragments, so HTMX requests get a full navigation via HX-Redirect. `?saved=` changes on every save so
    the URL always differs from the current one (a fragment-only change makes the browser just scroll —
    e.g. saving the same section twice)."""
    joiner = "&" if "?" in path else "?"
    url = f"{path}{joiner}saved={anchor}-{time.time_ns() // 1_000_000 % 100_000}#{anchor}"
    if request.htmx:
        response = HttpResponse(status=204)
        response["HX-Redirect"] = url
        return response
    return redirect(url)


def page(request, template, key, title, crumbs=(), status=200, **context):
    group = (section(key) or {}).get("group", "")
    trail = ([{"label": group}] if group else []) + list(crumbs)
    return render(
        request,
        template,
        {"section_key": key, "page_title": title, "crumbs": trail, "today": formatting.today(), **context},
        status=status,
    )


def denied(request, key, error=None):
    sec = section(key)
    return page(
        request,
        "console/denied.html",
        key,
        "دسترسی محدود",
        status=403,
        label=sec["label"] if sec else None,
        error=error,
    )


def core_view(key):
    """403 from the core → access-denied page; 404 → not found; other errors on writes → toast + back."""

    def decorator(view):
        @functools.wraps(view)
        def wrapped(request, *args, **kwargs):
            try:
                return view(request, *args, **kwargs)
            except client.NotAuthenticated:
                return redirect("/login")
            except CoreError as error:
                if request.method == "POST" and error.status in (403, 409, 422):
                    messages.error(request, error.message, extra_tags=str(error.status))
                    return redirect(
                        request.headers.get("HX-Current-URL") or request.META.get("HTTP_REFERER") or "/"
                    )
                if error.status == 403:
                    return denied(request, key, error)
                if error.status == 404:
                    raise Http404(error.message) from error
                raise

        return wrapped

    return decorator


# ── auth ──────────────────────────────────────────────────────────────────────────────────────────────


OTP_PHONE_KEY = "otp_login_phone"
OTP_NEXT_KEY = "otp_login_next"
OTP_DEV_CODE_KEY = "otp_login_dev_code"
OTP_RESEND_KEY = "otp_login_resend_at"


def _login_next(request):
    next_url = request.GET.get("next", "")
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}
    ) or next_url.startswith("/login"):
        return "/dashboard"
    return next_url


def _safe_next(request, default):
    """A posted `next` (it comes from a ?next= link, so an attacker can choose it) only if it is a path on
    this host; otherwise the default. Keeps a save from bouncing staff to a phishing page."""
    next_url = request.POST.get("next", "")
    if next_url.startswith("/") and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return next_url
    return default


def _resume_session(request, next_url):
    if not request.session.get(client.SESSION_KEY):
        return None
    try:
        client.get(request, "/me")
    except client.NotAuthenticated:
        return None
    return redirect(next_url)


def _finish_login(request, next_url):
    # An absolute deadline keeps a background JWT refresh from extending the shift.
    request.session.set_expiry(timezone.now() + timedelta(seconds=settings.SESSION_COOKIE_AGE))
    return redirect(next_url)


@require_http_methods(["GET", "POST"])
def login_view(request):
    """Step 1: phone only (+ «ارسال کد») for OTP, or phone + password as fallback."""
    next_url = _login_next(request)
    if resumed := _resume_session(request, next_url):
        return resumed
    method = request.GET.get("method") or request.POST.get("method") or "otp"
    if method not in ("otp", "password"):
        method = "otp"
    context = {
        "next": next_url,
        "method": method,
        "phone": "",
        "test_accounts": test_accounts.accounts(settings.TEST_ACCOUNTS_PASSWORD),
    }
    if request.method == "POST":
        context["phone"] = request.POST.get("phone", "")
        try:
            if method == "password":
                client.login(request, context["phone"], request.POST.get("password", ""))
                return _finish_login(request, next_url)
            data = client.request_login_code(request, context["phone"])
            request.session[OTP_PHONE_KEY] = context["phone"]
            request.session[OTP_NEXT_KEY] = next_url
            request.session[OTP_DEV_CODE_KEY] = data.get("dev_code")
            request.session[OTP_RESEND_KEY] = time.time() + data.get("resend_after", 0)
            return redirect("/login/code")
        except CoreError as error:
            context["error"] = (
                "تعداد تلاش‌های ورود زیاد است؛ یک دقیقه دیگر دوباره امتحان کنید."
                if error.status == 429
                else error.message
            )
    return render(request, "console/login.html", context, status=200 if "error" not in context else 400)


@require_http_methods(["GET", "POST"])
def login_code_view(request):
    """Step 2: only the 6-digit code. The phone lives in the session, never in the URL."""
    if resumed := _resume_session(request, "/dashboard"):
        return resumed
    phone = request.session.get(OTP_PHONE_KEY)
    if not phone:
        return redirect("/login")
    next_url = request.session.get(OTP_NEXT_KEY) or "/dashboard"
    resend_at = request.session.get(OTP_RESEND_KEY) or 0
    context = {
        "next": next_url,
        "phone": phone,
        "dev_code": request.session.get(OTP_DEV_CODE_KEY),
        "resend_after": max(0, int(resend_at - time.time())),
        "error": None,
        "info": None,
    }
    if request.method == "POST":
        try:
            if request.POST.get("resend"):
                data = client.request_login_code(request, phone)
                request.session[OTP_DEV_CODE_KEY] = data.get("dev_code")
                request.session[OTP_RESEND_KEY] = time.time() + data.get("resend_after", 0)
                context["info"] = "کد جدید پیامک شد."
                context["resend_after"] = data.get("resend_after", 0)
            else:
                client.login_with_code(request, phone, request.POST.get("code", ""))
                for key in (OTP_PHONE_KEY, OTP_NEXT_KEY, OTP_DEV_CODE_KEY, OTP_RESEND_KEY):
                    request.session.pop(key, None)
                return _finish_login(request, next_url)
        except CoreError as error:
            context["error"] = (
                "تعداد تلاش‌های ورود زیاد است؛ یک دقیقه دیگر دوباره امتحان کنید."
                if error.status == 429
                else error.message
            )
    return render(request, "console/login_code.html", context, status=400 if context["error"] else 200)


@require_POST
def logout_view(request):
    client.logout(request)
    return redirect("/login")


def home(request):
    return redirect("/dashboard")


# ── dashboard / profile / placeholder sections ───────────────────────────────────────────────────────


@require_GET
@core_view("dashboard")
def dashboard(request):
    staff = request.staff
    if "dashboard.view" not in staff["grants"]:
        if STATS in staff["grants"]:  # the sales manager lands on the site numbers (026)
            return redirect("/site-stats")
        if "crm.contacts.view" in staff["grants"]:
            return redirect("/sales-contacts")
        return denied(request, "dashboard")
    stats = None
    if STATS in staff["grants"]:
        try:
            stats = client.get(request, "/analytics/summary", days=7)
        except CoreError:  # the dashboard must open even when the numbers can't be read
            stats = None
    return page(request, "console/dashboard.html", "dashboard", "داشبورد", me=staff, stats=stats)


STATS = "analytics.site.view"
STATS_RANGES = ((7, "۷ روز"), (30, "۳۰ روز"), (90, "۹۰ روز"))


@require_GET
@core_view("site-stats")
def site_stats(request):
    """«آمار بازدید» (core proposal 026): visits, time on site, sources and clicks, per day."""
    if STATS not in request.staff["grants"]:
        return denied(request, "site-stats")
    days = request.GET.get("days", "")
    days = int(days) if days in ("7", "30", "90") else 30
    data = client.get(request, "/analytics/summary", days=days)
    return page(
        request,
        "console/site_stats.html",
        "site-stats",
        "آمار بازدید",
        data=data,
        days=days,
        ranges=STATS_RANGES,
    )


@require_GET
@core_view("profile")
def profile(request):
    q = request.GET.get("q", "").strip()
    return page(
        request,
        "console/profile.html",
        "profile",
        "دسترسی من",
        me=request.staff,
        q=q,
        effective=_filter_effective(request.staff["effective"], q),
    )


@require_GET
def placeholder(request, key):
    sec = section(key)
    if sec is None:
        return denied(request, key)
    if sec["codes"] and not any(code in request.staff["grants"] for code in sec["codes"]):
        return denied(request, key)
    return page(request, "console/coming.html", key, sec["label"], sec=sec)


# ── employees ────────────────────────────────────────────────────────────────────────────────────────

SORTS = {
    "name": lambda u: u["full_name"],
    "activity": lambda u: u["last_activity_at"] or "",
    "access": lambda u: u["summary"]["permissions"],
}


@require_GET
@core_view("users")
def users(request):
    f = {k: request.GET.get(k, "") for k in ("q", "department", "role", "status", "sort", "view")}
    f["sort"] = f["sort"] if f["sort"] in SORTS else "name"
    f["view"] = "table" if f["view"] == "table" else "cards"
    active = {"active": "1", "disabled": "0"}.get(f["status"])
    data = client.get(
        request, "/access/users", q=f["q"], department=f["department"], role=f["role"], active=active
    )
    rows = sorted(data["items"], key=SORTS[f["sort"]], reverse=f["sort"] != "name")
    pages = max(1, -(-len(rows) // PER_PAGE))
    current = min(max(_int(request.GET.get("page"), 1), 1), pages)
    return page(
        request,
        "console/users.html",
        "users",
        "کارکنان",
        data=data,
        f=f,
        rows=rows[(current - 1) * PER_PAGE : current * PER_PAGE],
        total=len(rows),
        pagination=_pagination(current, pages),
        query=_query(request, exclude=("page",)),
        query_no_view=_query(request, exclude=("page", "view")),
    )


@require_http_methods(["GET", "POST"])
@core_view("users")
def user_new(request):
    meta = client.get(request, "/access/users")
    teams = client.get(request, "/access/teams")["items"]
    if not meta["can"]["create"]:
        return denied(request, "users")
    form = {"role_ids": []}
    errors = {}
    if request.method == "POST":
        form = {
            k: request.POST.get(k, "").strip()
            for k in ("full_name", "title", "phone", "email", "employee_code", "team_id", "password")
        }
        form["role_ids"] = [int(x) for x in request.POST.getlist("role") if x.isdigit()]
        body = {**form, "team_id": _int(form["team_id"], None), "email": form["email"] or None}
        try:
            created = client.call(request, "POST", "/access/users", json=body)
            messages.success(request, "کارمند ایجاد شد.")
            return redirect(f"/users/{created['id']}")
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
    return page(
        request,
        "console/user_form.html",
        "users",
        "کارمند جدید",
        [{"label": "کارکنان", "href": "/users"}],
        meta=meta,
        teams=teams,
        form=form,
        errors=errors,
    )


USER_TABS = [
    ("overview", "نمای کلی", "user"),
    ("roles", "نقش‌ها", "shield"),
    ("permissions", "مجوزها", "key"),
    ("effective", "دسترسی مؤثر", "target"),
    ("activity", "فعالیت", "history"),
    ("audit", "ممیزی", "eye"),
]


@require_GET
@core_view("users")
def user_detail(request, pk):
    user = client.get(request, f"/access/users/{pk}")
    meta = client.get(request, "/access/users")
    tab = request.GET.get("tab", "overview")
    tab = tab if tab in dict((k, k) for k, *_ in USER_TABS) else "overview"
    q = request.GET.get("q", "").strip()
    roles_by_id = (
        {r["id"]: r for r in client.get(request, "/access/roles")["items"]} if tab == "roles" else {}
    )
    counts = {"roles": len(user["roles"]), "permissions": len(user["effective"])}
    return page(
        request,
        "console/user_detail.html",
        "users",
        user["full_name"],
        [{"label": "کارکنان", "href": "/users"}],
        u=user,
        meta=meta,
        tab=tab,
        q=q,
        roles_by_id=roles_by_id,
        tabs=[
            {"key": k, "label": label, "icon": icon, "count": counts.get(k)} for k, label, icon in USER_TABS
        ],
        effective=_filter_effective(user["effective"], q, user["no_access"]) if tab == "effective" else None,
        groups=_group_effective(user["effective"]) if tab == "permissions" else None,
        free_roles=[
            r for r in meta["roles"] if r["is_active"] and r["id"] not in {x["id"] for x in user["roles"]}
        ],
    )


@require_http_methods(["GET", "POST"])
@core_view("users")
def user_edit(request, pk):
    user = client.get(request, f"/access/users/{pk}")
    teams = client.get(request, "/access/teams")["items"]
    if not user["can"]["update"]:
        return denied(request, "users")
    if request.method == "POST":
        body = {k: request.POST.get(k, "").strip() for k in ("full_name", "title", "email")}
        body["email"] = body["email"] or None
        if not user["is_self"]:
            body["team_id"] = _int(request.POST.get("team_id"), None)
        client.call(request, "PATCH", f"/access/users/{pk}", json=body)
        messages.success(request, "اطلاعات کارمند ذخیره شد.")
        return redirect(f"/users/{pk}")
    crumbs = [{"label": "کارکنان", "href": "/users"}, {"label": user["full_name"], "href": f"/users/{pk}"}]
    return page(request, "console/user_edit.html", "users", "ویرایش", crumbs, u=user, teams=teams)


@require_POST
@core_view("users")
def user_action(request, pk, action):
    if action not in ("disable", "enable", "reset-sessions", "roles"):
        raise Http404
    user = client.get(request, f"/access/users/{pk}")
    if action == "roles":
        current = [r["id"] for r in user["roles"]]
        if remove := _int(request.POST.get("remove"), None):
            wanted = [r for r in current if r != remove]
            note = "نقش حذف شد."
        else:
            wanted = [*current, _int(request.POST.get("add"), 0)]
            note = "نقش تخصیص داده شد."
        client.call(request, "PUT", f"/access/users/{pk}/roles", json={"role_ids": wanted})
        messages.success(request, note)
        return redirect(f"/users/{pk}?tab=roles")
    client.call(request, "POST", f"/access/users/{pk}/{action}")
    messages.success(
        request,
        {"disable": "کارمند غیرفعال شد.", "enable": "کارمند فعال شد.", "reset-sessions": "نشست‌ها باطل شد."}[
            action
        ],
    )
    if action == "reset-sessions" and user.get("is_self"):
        client.logout(request)
        return redirect("/login")
    return redirect(f"/users/{pk}")


# ── roles ────────────────────────────────────────────────────────────────────────────────────────────

ROLE_TABS = [
    ("overview", "نمای کلی", "info"),
    ("permissions", "مجوزها", "key"),
    ("scopes", "محدوده‌ها", "target"),
    ("users", "کارکنان", "users"),
    ("activity", "فعالیت", "history"),
]


@require_GET
@core_view("roles")
def roles(request):
    data = client.get(request, "/access/roles")
    items = data["items"]
    return page(
        request,
        "console/roles.html",
        "roles",
        "نقش‌ها",
        data=data,
        system=[r for r in items if r["is_system"]],
        custom=[r for r in items if not r["is_system"]],
    )


@require_http_methods(["GET", "POST"])
@core_view("roles")
def role_new(request):
    data = client.get(request, "/access/roles")
    if not data["can"]["create"]:
        return denied(request, "roles")
    form, errors = {}, {}
    if request.method == "POST":
        form = {k: request.POST.get(k, "").strip() for k in ("name", "description", "base")}
        grants = (
            client.get(request, f"/access/roles/{form['base']}")["grants"] if form["base"].isdigit() else {}
        )
        try:
            role = client.call(
                request,
                "POST",
                "/access/roles",
                json={"name": form["name"], "description": form["description"], "grants": grants},
            )
            messages.success(request, "نقش ساخته شد.")
            return redirect(f"/roles/{role['id']}?tab=permissions")
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
    return page(
        request,
        "console/role_form.html",
        "roles",
        "نقش سفارشی جدید",
        [{"label": "نقش‌ها", "href": "/roles"}],
        roles=data["items"],
        form=form,
        errors=errors,
    )


@require_GET
@core_view("roles")
def role_detail(request, pk):
    role = client.get(request, f"/access/roles/{pk}")
    tab = request.GET.get("tab", "overview")
    tab = tab if tab in {k for k, *_ in ROLE_TABS} else "overview"
    defs = _defs(role["registry"])
    scoped = [{"p": defs[c], "scope": s} for c, s in role["grants"].items() if defs[c]["scope_policy"]]
    counts = {"permissions": len(role["grants"]), "scopes": len(scoped), "users": len(role["member_list"])}
    return page(
        request,
        "console/role_detail.html",
        "roles",
        role["name"],
        [{"label": "نقش‌ها", "href": "/roles"}],
        r=role,
        tab=tab,
        scoped=scoped,
        editor=_editor(role) if tab == "permissions" else None,
        scopes=role["registry"]["scopes"],
        tabs=[
            {"key": k, "label": label, "icon": icon, "count": counts.get(k)} for k, label, icon in ROLE_TABS
        ],
    )


@require_POST
@core_view("roles")
def role_grants_preview(request, pk):
    """HTMX: the confirmation dialog for a grant change (added / removed / re-scoped, risk)."""
    role = client.get(request, f"/access/roles/{pk}")
    after = _grants_from_post(request.POST)
    change = _diff(role["grants"], after, _defs(role["registry"]))
    return render(
        request,
        "console/partials/_grants_confirm.html",
        {"r": role, "change": change, "after_json": json.dumps(after)},
    )


@require_POST
@core_view("roles")
def role_grants_save(request, pk):
    grants = json.loads(request.POST.get("grants", "{}"))
    client.call(request, "PUT", f"/access/roles/{pk}/permissions", json={"grants": grants})
    messages.success(request, "مجوزهای نقش ذخیره شد.")
    return redirect(f"/roles/{pk}?tab=permissions")


@require_http_methods(["GET", "POST"])
@core_view("roles")
def role_edit(request, pk):
    role = client.get(request, f"/access/roles/{pk}")
    if not role["can"]["edit"]:
        return denied(request, "roles")
    if request.method == "POST":
        body = {k: request.POST.get(k, "").strip() for k in ("name", "description")}
        client.call(request, "PATCH", f"/access/roles/{pk}", json=body)
        messages.success(request, "نقش به‌روز شد.")
        return redirect(f"/roles/{pk}")
    crumbs = [{"label": "نقش‌ها", "href": "/roles"}, {"label": role["name"], "href": f"/roles/{pk}"}]
    return page(request, "console/role_edit.html", "roles", "ویرایش نقش", crumbs, r=role)


@require_POST
@core_view("roles")
def role_action(request, pk, action):
    if action not in ("delete", "duplicate", "disable", "enable"):
        raise Http404
    if action == "delete":
        client.call(request, "DELETE", f"/access/roles/{pk}")
        messages.success(request, "نقش حذف شد.")
        return redirect("/roles")
    if action == "duplicate":
        role = client.call(request, "POST", f"/access/roles/{pk}/duplicate")
        messages.success(request, "کپی نقش ساخته شد.")
        return redirect(f"/roles/{role['id']}?tab=permissions")
    client.call(request, "POST", f"/access/roles/{pk}/{action}")
    messages.success(request, "وضعیت نقش تغییر کرد.")
    return redirect(request.headers.get("HX-Current-URL") or "/roles")


# ── permission matrix ────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("permissions")
def permissions(request):
    data = client.get(request, "/access/permissions")
    mode = "compare" if request.GET.get("mode") == "compare" else "role"
    by_id = {x["role"]["id"]: x for x in data["roles"]}
    selected = by_id.get(_int(request.GET.get("role"), 0)) or data["roles"][0]
    columns = data["columns"]
    rows = []
    for dom in data["domains"]:
        cells = []
        for col in columns:
            perms = [p for p in dom["permissions"] if p["column"] == col["key"]]
            on = [p for p in perms if p["code"] in selected["grants"]]
            cells.append(
                {
                    "col": col,
                    "perms": perms,
                    "on": len(on),
                    "state": "na"
                    if not perms
                    else "full"
                    if len(on) == len(perms)
                    else "part"
                    if on
                    else "none",
                    "title": "\n".join(
                        f"{'✓' if p['code'] in selected['grants'] else '—'} {p['label']}" for p in perms
                    ),
                }
            )
        policy = [p for p in dom["permissions"] if p["scope_policy"]]
        scopes = sorted({selected["grants"][p["code"]] for p in policy if p["code"] in selected["grants"]})
        compare = []
        for x in data["roles"]:
            if not x["role"]["is_active"]:
                continue
            dots = []
            for col in columns:
                perms = [p for p in dom["permissions"] if p["column"] == col["key"]]
                n = sum(p["code"] in x["grants"] for p in perms)
                dots.append(
                    {
                        "label": col["label"],
                        "cls": "na" if not perms else "full" if n == len(perms) else "part" if n else "",
                    }
                )
            compare.append({"role": x["role"], "dots": dots})
        rows.append(
            {"dom": dom, "cells": cells, "has_policy": bool(policy), "scopes": scopes, "compare": compare}
        )
    return page(
        request,
        "console/permissions.html",
        "permissions",
        "ماتریس مجوزها",
        data=data,
        mode=mode,
        selected=selected,
        rows=rows,
        active_roles=[x["role"] for x in data["roles"] if x["role"]["is_active"]],
    )


# ── helpers ──────────────────────────────────────────────────────────────────────────────────────────


def _int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _query(request, exclude=()):
    q = request.GET.copy()
    for k in exclude:
        q.pop(k, None)
    return q.urlencode()


def _pagination(current, pages):
    if pages <= 1:
        return None
    items = []
    for i in range(1, pages + 1):
        if i in (1, pages) or abs(i - current) <= 1:
            items.append(i)
        elif items[-1] != "…":
            items.append("…")
    return {"current": current, "pages": pages, "items": items, "prev": current - 1, "next": current + 1}


def _filter_effective(effective, q, no_access=()):
    rows = [{**p, "none": False} for p in effective] + [
        {"domain_label": d["label"], "resource_label": "—", "none": True} for d in no_access
    ]
    if not q:
        return rows

    def text(r):
        return " ".join(
            [
                r.get("domain_label", ""),
                r.get("resource_label", ""),
                r.get("action_label", ""),
                r.get("code", ""),
                *[s["role_name"] for s in r.get("sources", [])],
            ]
        )

    return [r for r in rows if q in text(r)]


def _group_effective(effective):
    groups = {}
    for p in effective:
        groups.setdefault(p["domain_label"], []).append(p)
    return list(groups.items())


def _defs(registry):
    return {
        p["code"]: {**p, "domain": d["key"], "domain_label": d["label"]}
        for d in registry["domains"]
        for p in d["permissions"]
    }


def _editor(role):
    """Domains → resources → permission chips with on/locked state and allowed scopes for this actor."""
    rank = {s["key"]: s["rank"] for s in role["registry"]["scopes"]}
    mine, grants, editable = role["authority"], role["grants"], role["can"]["edit"]
    domains = []
    for dom in role["registry"]["domains"]:
        resources = {}
        for p in dom["permissions"]:
            on = p["code"] in grants
            resources.setdefault(
                p["resource"], {"label": p["resource_label"], "policy": p["scope_policy"], "perms": []}
            )
            resources[p["resource"]]["perms"].append(
                {
                    **p,
                    "on": on,
                    "scope": grants.get(
                        p["code"], mine.get(p["code"], "all") if p["scope_policy"] else "all"
                    ),
                    "locked": not editable or (not on and p["code"] not in mine),
                    "outside": p["code"] not in mine,
                    "allowed_scopes": [
                        s["key"]
                        for s in role["registry"]["scopes"]
                        if p["code"] in mine and rank[s["key"]] <= rank[mine[p["code"]]]
                    ],
                }
            )
        granted = sum(p["code"] in grants for p in dom["permissions"])
        domains.append(
            {
                **dom,
                "resources": list(resources.values()),
                "granted": granted,
                "total": len(dom["permissions"]),
            }
        )
    return domains


def _grants_from_post(post):
    return {code: (post.get(f"scope:{code}") or "all") for code in post.getlist("perm")}


def _diff(before, after, defs):
    added = [(defs[c], s) for c, s in after.items() if c not in before]
    removed = [defs[c] for c in before if c not in after]
    scoped = [(defs[c], before[c], s) for c, s in after.items() if c in before and before[c] != s]
    touched = [x[0] for x in added] + [x[0] for x in scoped]
    if any(
        p["is_sensitive"] or p["domain"] in ("finance", "access", "system") for p in touched
    ):  # authz.riskOf
        risk = "high"
    elif any(p["action"] != "view" for p in touched):
        risk = "medium"
    else:
        risk = "low"
    return {
        "added": added,
        "removed": removed,
        "scoped": scoped,
        "count": len(added) + len(removed) + len(scoped),
        "risk": risk,
    }


# ── catalog ──────────────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("catalog")
def catalog(request):
    """One card per device model: what its public page will show (and what is missing) plus its variants."""
    data = client.get(request, "/catalog/models")
    keys = ("q", "status", "brand", "category", "time", "price_min", "price_max", "no_price", "sort")
    f = {k: request.GET.get(k, "").strip() for k in keys}
    items = data["items"]
    for m in items:
        active = [v for v in m["variants"] if v["is_active"]]
        m["active_count"] = len(active)
        m["checks"] = [
            {"label": "تصویر", "count": m["image_count"], "required": True, "anchor": "media"},
            {"label": "واریانت فعال", "count": len(active), "required": True, "anchor": "variants"},
            {"label": "خلاصه", "count": int(m["has_summary"]), "anchor": "details"},
            {"label": "کاربرد", "count": len(m["applications"]), "anchor": "details"},
            {"label": "مزایا", "count": m["benefit_count"], "anchor": "details"},
            {"label": "ویدیو", "count": m["video_count"], "anchor": "media"},
            {"label": "سؤال متداول", "count": m["faq_count"], "anchor": "faq"},
        ]
        m["missing"] = sum(1 for c in m["checks"] if not c["count"])
        m["publishable"] = all(c["count"] for c in m["checks"] if c.get("required"))
        prices = [v for v in m["variants"] if v["price_min_toman"] is not None]
        m["price_low"] = min((v["price_min_toman"] for v in prices), default=None)
        m["price_high"] = max((v["price_max_toman"] for v in prices), default=None)
    summary = {
        "models": len(items),
        "published": sum(m["is_published"] for m in items),
        "variants": sum(len(m["variants"]) for m in items),
        "incomplete": sum(1 for m in items if m["missing"]),
    }
    rows = [m for m in items if _catalog_match(m, f)]
    rows.sort(**CATALOG_SORTS.get(f["sort"], CATALOG_SORTS[""])[1])
    parents = [
        {"parent": c, "children": [x for x in data["categories"] if x["parent_id"] == c["id"]]}
        for c in data["categories"]
        if c["parent_id"] is None
    ]
    return page(
        request,
        "console/catalog.html",
        "catalog",
        "کاتالوگ",
        data=data,
        rows=rows,
        f=f,
        summary=summary,
        category_groups=parents,
        time_filters=CATALOG_TIMES,
        sorts=[(k, label) for k, (label, _) in CATALOG_SORTS.items()],
        filtered=any(f[k] for k in keys if k != "sort"),
    )


# time filter: key → (label, field, days, newer?) — "stale" = not changed for 90 days
CATALOG_TIMES = {
    "updated_7": ("تغییر در ۷ روز اخیر", "updated_at", 7, True),
    "updated_30": ("تغییر در ۳۰ روز اخیر", "updated_at", 30, True),
    "created_7": ("افزوده در ۷ روز اخیر", "created_at", 7, True),
    "created_30": ("افزوده در ۳۰ روز اخیر", "created_at", 30, True),
    "price_7": ("تغییر قیمت در ۷ روز اخیر", "price_updated_at", 7, True),
    "price_30": ("تغییر قیمت در ۳۰ روز اخیر", "price_updated_at", 30, True),
    "stale_90": ("بدون تغییر بیش از ۹۰ روز", "updated_at", 90, False),
}
_FAR = 10**18  # sort key for «استعلام قیمت» (no price) — always last
CATALOG_SORTS = {
    "": ("ترتیب نمایش در سایت", {"key": lambda m: (m["sort_order"], m["id"])}),
    "updated": ("آخرین تغییر", {"key": lambda m: m["updated_at"], "reverse": True}),
    "created": ("جدیدترین", {"key": lambda m: m["created_at"], "reverse": True}),
    "price_desc": ("گران‌ترین", {"key": lambda m: m["price_high"] or -1, "reverse": True}),
    "price_asc": ("ارزان‌ترین", {"key": lambda m: m["price_low"] or _FAR}),
    "name": ("نام", {"key": lambda m: m["name"].lower()}),
}


def _catalog_match(m, f):
    q = f["q"].lower()
    texts = [m["name"], m["name_fa"], m["brand"]["name"]] + [
        f"{v['sku']} {v['title']}" for v in m["variants"]
    ]
    if q and not any(q in t.lower() for t in texts):
        return False
    if (f["status"] == "published" and not m["is_published"]) or (
        f["status"] == "draft" and m["is_published"]
    ):
        return False
    if f["status"] == "incomplete" and not m["missing"]:
        return False
    if f["brand"] and str(m["brand"]["id"]) != f["brand"]:
        return False
    if f["category"] and f["category"] not in (
        str(m["category"]["id"]),
        str((m["parent_category"] or {}).get("id")),
    ):
        return False
    if f["time"] in CATALOG_TIMES:
        _, field, days, newer = CATALOG_TIMES[f["time"]]
        stamp = datetime.fromisoformat(m[field]) if m.get(field) else None
        cutoff = timezone.now() - timedelta(days=days)
        if newer and (not stamp or stamp < cutoff):
            return False
        if not newer and stamp and stamp >= cutoff:
            return False
    if f["no_price"]:  # «فقط استعلام قیمت»
        return m["price_low"] is None
    low, high = _toman(f["price_min"]), _toman(f["price_max"])
    if low is not None or high is not None:
        # any variant whose price range overlaps [low, high]
        return any(
            v["price_min_toman"] is not None
            and (high is None or v["price_min_toman"] <= high)
            and (low is None or v["price_max_toman"] >= low)
            for v in m["variants"]
        )
    return True


@require_POST
@core_view("catalog")
def catalog_publish(request, pk, action):
    if action == "delete":
        client.call(request, "DELETE", f"/catalog/models/{pk}")
        messages.success(request, "پیش‌نویس با واریانت‌ها، رسانه‌ها و سؤالاتش حذف شد.")
        return redirect("/catalog")
    if action not in ("publish", "unpublish"):
        raise Http404
    client.call(request, "POST", f"/catalog/models/{pk}/{action}")
    messages.success(request, "مدل منتشر شد." if action == "publish" else "انتشار مدل متوقف شد.")
    return redirect(request.headers.get("HX-Current-URL") or request.META.get("HTTP_REFERER") or "/catalog")


def _toman(value):
    """«۲,۴۷۰,۰۰۰,۰۰۰» / «2470000000» → 2470000000; empty → None."""
    digits = "".join(
        ch for ch in str(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit()
    )
    return int(digits) if digits else None


@require_http_methods(["GET", "POST"])
@core_view("catalog")
def catalog_variant(request, pk):
    if request.method == "POST":
        if request.POST.get("form") == "price":
            body = {
                "price_min_toman": _toman(request.POST.get("price_min")),
                "price_max_toman": _toman(request.POST.get("price_max")),
            }
            client.call(request, "PUT", f"/catalog/variants/{pk}/price", json=body)
            messages.success(request, "قیمت ذخیره شد و در لاگ تغییرات ثبت شد.")
        else:
            client.call(request, "PATCH", f"/catalog/variants/{pk}", json=_variant_body(request.POST))
            messages.success(request, "واریانت ذخیره شد.")
        return redirect(f"/catalog/variants/{pk}")
    v = client.get(request, f"/catalog/variants/{pk}")
    crumbs = [{"label": "کاتالوگ", "href": "/catalog"}, {"label": v["model"]["name"]}]
    return page(
        request,
        "console/catalog_variant.html",
        "catalog",
        v["sku"],
        crumbs,
        v=v,
        errors={},
        **_variant_choices(),
    )


# ── catalog: create / edit device (all fields shown on the public device page) ───────────────────────

APPLICATION_ORDER = [
    "hair",
    "tattoo",
    "pigment",
    "vascular",
    "rejuvenation",
    "tightening",
    "scar",
    "body",
    "skin",
    "acne",
]
CERTIFICATIONS = ["FDA", "CE", "IRC"]
SPEC_FIELDS = [
    ("wavelength", "طول‌موج"),
    ("power", "توان / انرژی"),
    ("spot_size", "اسپات سایز"),
    ("cooling", "سیستم خنک‌کننده"),
    ("pulse", "پالس"),
    ("screen", "نمایشگر"),
    ("weight", "وزن"),
]
CONDITIONS = [("new", "نو"), ("refurbished", "بازسازی‌شده"), ("used", "کارکرده")]
AVAILABILITY = [("in_showroom", "موجود در شوروم"), ("importing", "در حال واردات"), ("custom_order", "سفارشی")]
INSPECTIONS = [
    ("", "—"),
    ("pending", "در انتظار بررسی"),
    ("passed", "تأییدشده"),
    ("passed_with_notes", "تأیید با ملاحظات"),
    ("failed", "ردشده"),
]


def _model_body(post, create):
    body = {
        "name": post.get("name", "").strip(),
        "name_fa": post.get("name_fa", "").strip(),
        "brand_id": _int(post.get("brand_id"), None),
        "category_id": _int(post.get("category_id"), None),
        "technology": post.get("technology", "").strip(),
        "skin_types": post.get("skin_types", "").strip(),
        "summary": post.get("summary", "").strip(),
        "applications": post.getlist("applications"),
        "certifications": post.getlist("certifications"),
        "benefits": [line.strip() for line in post.get("benefits", "").splitlines() if line.strip()],
        "released_at": post.get("released_at") or None,
        "is_featured": post.get("is_featured") == "on",
        "sort_order": _int(post.get("sort_order"), 100),
    }
    if create:
        body["slug"] = post.get("slug", "").strip().lower()
    return body


def _model_context(data, values, errors):
    parents = {c["id"]: c for c in data["categories"] if c["parent_id"] is None}
    groups = [
        {"parent": p, "children": [c for c in data["categories"] if c["parent_id"] == p["id"]]}
        for p in parents.values()
    ]
    apps = data["applications"]
    return {
        "category_groups": groups,
        "brands": data["brands"],
        "can": data["can"],
        "values": values,
        "errors": errors,
        "applications": [(k, apps[k]) for k in APPLICATION_ORDER if k in apps],
        "certifications": CERTIFICATIONS,
    }


@require_http_methods(["GET", "POST"])
@core_view("catalog")
def catalog_model_new(request):
    data = client.get(request, "/catalog/models")
    if not data["can"]["model_create"]:
        return denied(request, "catalog")
    values, errors = {"applications": [], "certifications": [], "sort_order": 100}, {}
    if request.method == "POST":
        values = _model_body(request.POST, create=True)
        try:
            created = client.call(request, "POST", "/catalog/models/new", json=values)
            messages.success(request, "مدل ساخته شد. حالا واریانت، تصویر و سؤالات متداول را اضافه کنید.")
            return redirect(f"/catalog/models/{created['id']}")
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
    crumbs = [{"label": "کاتالوگ", "href": "/catalog"}]
    return page(
        request,
        "console/catalog_model_form.html",
        "catalog",
        "مدل جدید",
        crumbs,
        create=True,
        **_model_context(data, values, errors),
    )


@require_http_methods(["GET", "POST"])
@core_view("catalog")
def catalog_model(request, pk):
    if request.method == "POST":
        section = request.POST.get("section")
        if section == "details":
            client.call(
                request, "PATCH", f"/catalog/models/{pk}/edit", json=_model_body(request.POST, create=False)
            )
            messages.success(request, "مشخصات مدل ذخیره شد.")
        elif section == "media":
            _upload_media(request, pk)
        elif section == "media_alt":
            client.call(
                request,
                "PATCH",
                f"/catalog/media/{_int(request.POST.get('media'), 0)}",
                json={"alt": request.POST.get("alt", "")},
            )
            messages.success(request, "متن جایگزین ذخیره شد.")
        elif section == "media_move":
            _move(request, pk, "media", "media", "ترتیب رسانه‌ها ذخیره شد.")
        elif section == "media_delete":
            client.call(request, "DELETE", f"/catalog/media/{_int(request.POST.get('media'), 0)}")
            messages.success(request, "رسانه حذف شد.")
        elif section == "faq":
            client.call(
                request,
                "POST",
                f"/catalog/models/{pk}/faqs",
                json={"question": request.POST.get("question", ""), "answer": request.POST.get("answer", "")},
            )
            messages.success(request, "سؤال اضافه شد.")
        elif section == "faq_edit":
            client.call(
                request,
                "PATCH",
                f"/catalog/faqs/{_int(request.POST.get('faq'), 0)}",
                json={"question": request.POST.get("question", ""), "answer": request.POST.get("answer", "")},
            )
            messages.success(request, "سؤال ویرایش شد.")
        elif section == "faq_move":
            _move(request, pk, "faqs", "faq", "ترتیب سؤالات ذخیره شد.")
        elif section == "faq_delete":
            client.call(request, "DELETE", f"/catalog/faqs/{_int(request.POST.get('faq'), 0)}")
            messages.success(request, "سؤال حذف شد.")
        else:
            raise Http404
        anchor = section.split("_")[0]
        return redirect_to_section(request, f"/catalog/models/{pk}", anchor)
    m = client.get(request, f"/catalog/models/{pk}")
    data = client.get(request, "/catalog/models")
    values = m | {
        "brand_id": m["brand"]["id"],
        "category_id": m["category"]["id"],
        "benefits_text": "\n".join(m["benefits"]),
    }
    main_image = next((x["id"] for x in m["media"] if x["kind"] == "image"), None)
    crumbs = [{"label": "کاتالوگ", "href": "/catalog"}]
    return page(
        request,
        "console/catalog_model.html",
        "catalog",
        m["name"],
        crumbs,
        m=m,
        main_image=main_image,
        create=False,
        **_model_context(data, values, {}),
    )


UPLOAD_TIMEOUT = 120  # seconds; videos may be up to 100 MB


def _upload_media(request, pk):
    """Several files at once; the kind follows each file's type. With more than one file the alt text gets
    a number («… — ۲»), editable afterwards."""
    uploads = request.FILES.getlist("file")
    alt = request.POST.get("alt", "").strip()
    if not uploads:
        messages.error(request, "فایلی انتخاب نشده است.")
        return
    added, failed = 0, []
    for n, upload in enumerate(uploads, start=1):
        kind = "video" if (upload.content_type or "").startswith("video/") else "image"
        try:
            client.call(
                request,
                "POST",
                f"/catalog/models/{pk}/media",
                files={"file": (upload.name, upload, upload.content_type)},
                data={
                    "kind": kind,
                    "alt": f"{alt} — {formatting.fa(n)}" if len(uploads) > 1 and alt else alt,
                },
                timeout=UPLOAD_TIMEOUT,
            )
            added += 1
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            failed.append(f"{upload.name}: {error.message}")
    if added:
        messages.success(request, f"{formatting.fa(added)} رسانه اضافه شد.")
    for line in failed:
        messages.error(request, line)


MOVES = {"first", "up", "down"}


def _move(request, pk, key, field, done):
    """Move one item (first / up / down) and send the whole new order; the first image is the main one."""
    item, to = _int(request.POST.get(field), 0), request.POST.get("to")
    ids = [x["id"] for x in client.get(request, f"/catalog/models/{pk}")[key]]
    if item not in ids or to not in MOVES:
        raise Http404
    i = ids.index(item)
    ids.pop(i)
    ids.insert({"first": 0, "up": max(i - 1, 0), "down": i + 1}[to], item)
    client.call(request, "PUT", f"/catalog/models/{pk}/{key}/order", json={"ids": ids})
    messages.success(request, done)


def _variant_body(post):
    specs = {
        key: post.get(f"spec_{key}", "").strip()
        for key, _ in SPEC_FIELDS
        if post.get(f"spec_{key}", "").strip()
    }
    return {
        "title": post.get("title", "").strip(),
        "condition": post.get("condition"),
        "availability": post.get("availability"),
        "import_eta": post.get("import_eta") or None,
        "manufacture_year": _int(post.get("manufacture_year"), None),
        "handpieces": _int(post.get("handpieces"), None),
        "specs": specs,
        "demo_minutes": _int(post.get("demo_minutes"), 45),
        "installment_eligible": post.get("installment_eligible") == "on",
        "is_rentable": post.get("is_rentable") == "on",
        "is_active": post.get("is_active", "on") == "on",
        "inspection_status": post.get("inspection_status", ""),
        "health_score": _int(post.get("health_score"), None),
        "shot_count": _int(post.get("shot_count"), None),
    }


def _variant_choices():
    return {
        "conditions": CONDITIONS,
        "availability_choices": AVAILABILITY,
        "inspections": INSPECTIONS,
        "spec_fields": SPEC_FIELDS,
    }


@require_http_methods(["GET", "POST"])
@core_view("catalog")
def catalog_variant_new(request, pk):
    m = client.get(request, f"/catalog/models/{pk}")
    if not m["can"]["variant_create"]:
        return denied(request, "catalog")
    values, errors = (
        {
            "condition": "new",
            "availability": "in_showroom",
            "demo_minutes": 45,
            "installment_eligible": True,
            "is_active": True,
            "specs": {},
        },
        {},
    )
    if request.method == "POST":
        values = _variant_body(request.POST) | {"sku": request.POST.get("sku", "").strip()}
        body = dict(values)
        if m["can"]["pricing"]:
            body["price_min_toman"] = _toman(request.POST.get("price_min"))
            body["price_max_toman"] = _toman(request.POST.get("price_max"))
        try:
            client.call(request, "POST", f"/catalog/models/{pk}/variants", json=body)
            messages.success(request, "واریانت ساخته شد.")
            return redirect_to_section(request, f"/catalog/models/{pk}", "variants")
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
            values["price_min_toman"] = body.get("price_min_toman")
            values["price_max_toman"] = body.get("price_max_toman")
    crumbs = [{"label": "کاتالوگ", "href": "/catalog"}, {"label": m["name"], "href": f"/catalog/models/{pk}"}]
    return page(
        request,
        "console/catalog_variant_form.html",
        "catalog",
        "واریانت جدید",
        crumbs,
        m=m,
        v=values,
        errors=errors,
        create=True,
        taken_skus=[
            x["sku"] for item in client.get(request, "/catalog/models")["items"] for x in item["variants"]
        ],
        **_variant_choices(),
    )


@require_http_methods(["GET", "POST"])
@core_view("catalog")
def catalog_brand_new(request):
    values = {}
    if request.method == "POST":
        values = {
            k: request.POST.get(k, "").strip() for k in ("slug", "name", "name_fa", "country", "country_fa")
        }
        values["slug"] = values["slug"].lower()
        try:
            client.call(request, "POST", "/catalog/brands", json=values)
            messages.success(request, "برند ثبت شد.")
            return redirect(_safe_next(request, "/catalog/models/new"))
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
    crumbs = [{"label": "کاتالوگ", "href": "/catalog"}]
    return page(
        request,
        "console/catalog_brand_form.html",
        "catalog",
        "برند جدید",
        crumbs,
        values=values,
        next=request.GET.get("next", "/catalog/models/new"),
    )


BRAND_FIELDS = ("name", "name_fa", "country", "country_fa")
CATEGORY_FIELDS = ("name_fa", "name_en", "description", "consumables")


@require_http_methods(["GET", "POST"])
@core_view("catalog")
def catalog_brand(request, pk):
    if request.method == "POST" and request.POST.get("action") == "delete":
        client.call(request, "DELETE", f"/catalog/brands/{pk}")
        messages.success(request, "برند حذف شد.")
        return redirect("/catalog")
    if request.method == "POST":
        values = {k: request.POST.get(k, "").strip() for k in BRAND_FIELDS}
        client.call(request, "PATCH", f"/catalog/brands/{pk}", json=values)
        messages.success(request, "برند ذخیره شد.")
        return redirect(f"/catalog/brands/{pk}")
    b = client.get(request, f"/catalog/brands/{pk}")
    crumbs = [{"label": "کاتالوگ", "href": "/catalog"}]
    return page(request, "console/catalog_brand.html", "catalog", b["name"], crumbs, b=b)


@require_http_methods(["GET", "POST"])
@core_view("catalog")
def catalog_category(request, pk):
    if request.method == "POST":
        values = {k: request.POST.get(k, "").strip() for k in CATEGORY_FIELDS}
        client.call(request, "PATCH", f"/catalog/categories/{pk}", json=values)
        messages.success(request, "دسته ذخیره شد.")
        return redirect(f"/catalog/categories/{pk}")
    c = client.get(request, f"/catalog/categories/{pk}")
    crumbs = [{"label": "کاتالوگ", "href": "/catalog"}]
    return page(request, "console/catalog_category.html", "catalog", c["name_fa"], crumbs, c=c)


# ── customer devices + QR passport (proposal 003) ─────────────────────────────────────────────────────

DEVICE_FILTERS = ("q", "model", "verification", "status", "source")


@require_GET
@core_view("devices")
def devices(request):
    f = {k: request.GET.get(k, "").strip() for k in DEVICE_FILTERS}
    data = client.get(request, "/devices", page=request.GET.get("page"), **f)
    return page(
        request,
        "console/devices.html",
        "devices",
        "دستگاه‌های مشتریان",
        data=data,
        f=f,
        filtered=any(f.values()),
        pagination=_pagination(data["page"], data["pages"]),
        query=_query(request, exclude=("page",)),
    )


def _date(value):
    return value or None


def _device_body(post):
    return {
        "phone": post.get("phone", "").strip(),
        "full_name": post.get("full_name", "").strip(),
        "persona": post.get("persona", ""),
        "model_id": _int(post.get("model_id"), None),
        "serial": post.get("serial", "").strip(),
        "source": post.get("source", "sadra_ako"),
        "sold_variant_id": _int(post.get("sold_variant_id"), None),
        "manufacture_year": _int(post.get("manufacture_year"), None),
        "purchased_at": _date(post.get("purchased_at")),
        "nickname": post.get("nickname", "").strip(),
        "shot_count": _toman(post.get("shot_count")),  # digits only, Persian digits accepted
    }


@require_http_methods(["GET", "POST"])
@core_view("devices")
def device_new(request):
    data = client.get(request, "/devices", page=1, q="__none__")  # choices + permissions only
    if not data["can"]["create"]:
        return denied(request, "devices")
    values, errors = {"source": "sadra_ako"}, {}
    if request.method == "POST":
        values = _device_body(request.POST)
        if values["source"] != "sadra_ako":
            values["sold_variant_id"] = None
        try:
            created = client.call(request, "POST", "/devices", json=values)
            messages.success(request, f"دستگاه ثبت شد — کد شناسنامه {created['passport_code']}")
            return redirect(f"/devices/{created['id']}")
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
    crumbs = [{"label": "دستگاه‌های مشتریان", "href": "/devices"}]
    return page(
        request,
        "console/device_form.html",
        "devices",
        "ثبت دستگاه مشتری",
        crumbs,
        data=data,
        values=values,
        errors=errors,
        variants=_variants_by_model(request),
    )


def _variants_by_model(request):
    """{model_id: [{id, sku, title}]} for the sold-variant select (filtered in the browser by model)."""
    catalog = client.get(request, "/catalog/models")
    return [
        {"id": v["id"], "model": m["id"], "label": f"{v['sku']} — {v['title']}"}
        for m in catalog["items"]
        for v in m["variants"]
    ]


@require_GET
@core_view("devices")
def device_customer_lookup(request):
    """HTMX: who owns this phone? (confirm the name before registering / transferring)."""
    phone = request.GET.get("phone", "").strip()
    found = (
        client.get(request, "/devices/customer-lookup", phone=phone) if len(phone) >= 10 else {"found": None}
    )
    return render(request, "console/partials/_customer_lookup.html", {"found": found, "phone": phone})


DEVICE_ACTIONS = {"edit", "verify", "reject", "entry", "transfer", "retire", "part"}


@require_http_methods(["GET", "POST"])
@core_view("devices")
def device_detail(request, pk):
    if request.method == "POST":
        action = request.POST.get("action")
        if action not in DEVICE_ACTIONS:
            raise Http404
        post = request.POST
        if action == "edit":
            body = {
                "serial": post.get("serial", "").strip(),
                "nickname": post.get("nickname", "").strip(),
                "manufacture_year": _int(post.get("manufacture_year"), None),
                "purchased_at": _date(post.get("purchased_at")),
            }
            client.call(request, "PATCH", f"/devices/{pk}", json=body)
            messages.success(request, "مشخصات دستگاه ذخیره شد.")
        elif action in ("verify", "reject"):
            body = {"approve": action == "verify", "note": post.get("note", "")}
            client.call(request, "POST", f"/devices/{pk}/verify", json=body)
            messages.success(request, "دستگاه تأیید شد." if action == "verify" else "ثبت دستگاه رد شد.")
        elif action == "entry":
            body = {
                "kind": post.get("kind"),
                "performed_on": post.get("performed_on"),
                "shot_count": _toman(post.get("shot_count")),
                "note": post.get("note", "").strip(),
                "outside_technician": post.get("outside_technician", "").strip(),
                "corrects_id": _int(post.get("corrects_id"), None),
            }
            client.call(request, "POST", f"/devices/{pk}/entries", json=body)
            messages.success(request, "سابقه ثبت شد.")
        elif action == "transfer":
            body = {
                k: post.get(k, "").strip()
                for k in ("phone", "full_name", "persona", "reason", "transferred_on", "note")
            }
            client.call(request, "POST", f"/devices/{pk}/transfer", json=body)
            messages.success(request, "مالکیت منتقل شد.")
        elif action == "retire":
            client.call(request, "POST", f"/devices/{pk}/retire", json={"reason": post.get("reason", "")})
            messages.success(request, "دستگاه از سرویس خارج شد.")
        elif action == "part":  # 014 D10: a lifetime part fitted on this device
            body = {
                "part_id": _int(post.get("part_id"), None),
                "installed_on": _date(post.get("installed_on")),
                "shots": _toman(post.get("shots")),
            }
            client.call(request, "POST", f"/devices/{pk}/parts", json=body)
            messages.success(request, "نصب قطعه ثبت شد؛ یادآوری تعویض خودکار است.")
        anchor = {"entry": "history", "transfer": "owner", "part": "parts"}.get(action, "summary")
        return redirect_to_section(request, f"/devices/{pk}", anchor)
    d = client.get(request, f"/devices/{pk}")
    try:
        parts = client.get(request, f"/devices/{pk}/parts")  # 014 D10
    except CoreError as error:
        if error.status not in (403, 404):
            raise
        parts = None
    crumbs = [{"label": "دستگاه‌های مشتریان", "href": "/devices"}]
    return page(
        request,
        "console/device_detail.html",
        "devices",
        d["passport_code"],
        crumbs,
        d=d,
        parts=parts,
        today=formatting.today().date().isoformat(),
    )


@require_GET
@core_view("devices")
def device_qr(request, pk):
    """Printable sticker page (no shell): QR + code + model."""
    qr = client.get(request, f"/devices/{pk}/qr")
    return render(request, "console/device_qr.html", {"qr": qr})


# ── showroom (proposal 004) ───────────────────────────────────────────────────────────────────────────

SHOWROOM_TABS = [
    ("/showroom", "dashboard", "امروز"),
    ("/showroom/week", "calendar", "تقویم هفته"),
    ("/showroom/appointments", "search", "جست‌وجوی وقت‌ها"),
    ("/showroom/waitlist", "clock", "صف انتظار"),
    ("/showroom/slots", "plus", "ساخت زمان‌ها"),
    ("/showroom/reps", "users", "کارشناسان"),
]
WEEKDAYS_FA = [
    (5, "شنبه"),
    (6, "یکشنبه"),
    (0, "دوشنبه"),
    (1, "سه‌شنبه"),
    (2, "چهارشنبه"),
    (3, "پنجشنبه"),
    (4, "جمعه"),
]
OUTCOMES = [("purchase", "خرید"), ("follow_up", "پیگیری"), ("declined", "منصرف شد")]


def _showroom_page(request, template, title, **context):
    tabs = [
        {"href": h, "icon": i, "label": label, "active": request.path == h} for h, i, label in SHOWROOM_TABS
    ]
    return page(
        request, template, "showroom", title, [{"label": "شوروم", "href": "/showroom"}], tabs=tabs, **context
    )


def _shift(day, days):
    from datetime import date, timedelta

    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


@require_GET
@core_view("showroom")
def showroom(request):
    data = client.get(request, "/showroom/dashboard", date=request.GET.get("date"))
    by_rep = [
        {"rep": r, "items": [a for a in data["agenda"] if a["rep"]["id"] == r["id"]]} for r in data["reps"]
    ]
    return _showroom_page(
        request,
        "console/showroom.html",
        "شوروم",
        data=data,
        by_rep=by_rep,
        prev_day=_shift(data["date"], -1),
        next_day=_shift(data["date"], 1),
        today=formatting.today().date().isoformat(),
    )


@require_POST
@core_view("showroom")
def read_showroom_alert(request, pk):
    client.call(request, "POST", f"/showroom/alerts/{pk}/read", json={})
    return redirect("/showroom")


@require_GET
@core_view("showroom")
def showroom_week(request):
    agency = request.GET.get("agency", "")
    data = client.get(request, "/showroom/week", start=request.GET.get("start"), agency=agency)
    return _showroom_page(
        request,
        "console/showroom_week.html",
        "تقویم هفته",
        data=data,
        agency=agency,
        prev_week=_shift(data["start"], -7),
        next_week=_shift(data["start"], 7),
    )


@require_http_methods(["GET", "POST"])
@core_view("showroom")
def showroom_slots(request):
    agencies = client.get(request, "/showroom/week").get("agencies", [])
    agency = request.POST.get("agency") if request.method == "POST" else request.GET.get("agency")
    values = {"weekdays": [5, 6, 0, 1, 2], "from_hour": 10, "to_hour": 19, "minutes": 60, "capacity": 2}
    preview = None
    if request.method == "POST":
        body = {
            "first_day": request.POST.get("first_day"),
            "last_day": request.POST.get("last_day"),
            "weekdays": [int(x) for x in request.POST.getlist("weekdays")],
            "from_hour": _int(request.POST.get("from_hour"), 10),
            "to_hour": _int(request.POST.get("to_hour"), 19),
            "minutes": _int(request.POST.get("minutes"), 60),
            "capacity": _int(request.POST.get("capacity"), 2),
            "dry_run": request.POST.get("action") == "preview",
        }
        if agency:
            body["agency"] = agency
        else:
            messages.error(request, "نمایندگی را انتخاب کنید.")
            return redirect("/showroom/slots")
        values = body
        result = client.call(request, "POST", "/showroom/slots/generate", json=body)
        if body["dry_run"]:
            preview = result["created"]
        else:
            messages.success(request, f"{formatting.fa(result['created'])} زمان ساخته شد.")
            return redirect("/showroom/week?start=" + body["first_day"] + "&agency=" + (agency or ""))
    if "first_day" not in values:
        from datetime import timedelta

        today = formatting.today().date()
        values |= {
            "first_day": (today + timedelta(days=1)).isoformat(),
            "last_day": (today + timedelta(days=14)).isoformat(),
        }
    return _showroom_page(
        request,
        "console/showroom_slots.html",
        "ساخت زمان‌ها",
        values=values,
        preview=preview,
        agencies=agencies,
        agency=agency,
        weekdays=WEEKDAYS_FA,
    )


@require_POST
@core_view("showroom")
def showroom_day(request):
    if not request.POST.get("agency"):
        messages.error(request, "ابتدا نمایندگی را انتخاب کنید.")
        return redirect("/showroom/week")
    capacity = _int(request.POST.get("capacity"), 0)
    result = client.call(
        request,
        "POST",
        "/showroom/days/capacity",
        json={"date": request.POST.get("date"), "capacity": capacity, "agency": request.POST["agency"]},
    )
    if capacity == 0:
        note = (
            f" — {formatting.fa(result['booked'])} وقت ثبت‌شده را جابه‌جا یا لغو کنید."
            if result["booked"]
            else ""
        )
        messages.success(request, f"روز بسته شد ({formatting.fa(result['slots'])} زمان){note}")
    else:
        messages.success(request, f"روز باز شد ({formatting.fa(result['slots'])} زمان).")
    return redirect(
        request.headers.get("HX-Current-URL") or request.META.get("HTTP_REFERER") or "/showroom/week"
    )


@require_GET
@core_view("showroom")
def showroom_appointments(request):
    f = {k: request.GET.get(k, "").strip() for k in ("q", "status", "mine", "rep", "when", "agency")}
    f["when"] = f["when"] if f["when"] in ("upcoming", "past", "all") else "upcoming"
    data = client.get(request, "/showroom/appointments", page=request.GET.get("page"), **f)
    return _showroom_page(
        request,
        "console/showroom_appointments.html",
        "وقت‌ها",
        data=data,
        f=f,
        pagination=_pagination(data["page"], data["pages"]),
        query=_query(request, exclude=("page",)),
        whens=[("upcoming", "پیش رو"), ("past", "گذشته"), ("all", "همه")],
    )


@require_http_methods(["GET", "POST"])
@core_view("showroom")
def showroom_appointment(request, pk):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "visit":
            body = {
                "status": request.POST.get("status"),
                "outcome": request.POST.get("outcome", "")
                if request.POST.get("status") == "attended"
                else "",
                "staff_note": request.POST.get("staff_note", ""),
            }
            client.call(request, "POST", f"/showroom/appointments/{pk}/visit", json=body)
            messages.success(
                request, "عدم حضور ثبت شد." if body["status"] == "no_show" else "نتیجه‌ی بازدید ثبت شد."
            )
        elif action == "move":
            client.call(
                request,
                "POST",
                f"/showroom/appointments/{pk}/move",
                json={"slot_id": _int(request.POST.get("slot_id"), 0)},
            )
            messages.success(request, "وقت جابه‌جا شد.")
        elif action == "cancel":
            client.call(
                request,
                "POST",
                f"/showroom/appointments/{pk}/cancel",
                json={"reason": request.POST.get("reason", "")},
            )
            messages.success(request, "وقت لغو شد.")
        elif action == "note":
            client.call(
                request,
                "POST",
                f"/showroom/appointments/{pk}/note",
                json={"staff_note": request.POST.get("staff_note", "")},
            )
            messages.success(request, "یادداشت ذخیره شد.")
        else:
            raise Http404
        back = request.POST.get("back", "")
        return redirect(
            back if back.startswith("/showroom") and "//" not in back else f"/showroom/appointments/{pk}"
        )
    a = client.get(request, f"/showroom/appointments/{pk}")
    return _showroom_page(request, "console/showroom_appointment.html", a["code"], a=a, outcomes=OUTCOMES)


@require_http_methods(["GET", "POST"])
@core_view("showroom")
def showroom_waitlist(request):
    if request.method == "POST":
        if request.POST.get("entry"):
            client.call(request, "POST", f"/showroom/waitlist/{_int(request.POST.get('entry'), 0)}/offer")
            messages.success(request, "به مشتری پیشنهاد رزرو داده شد.")
        else:
            body = {
                "variant_id": _int(request.POST.get("variant_id"), 0),
                "count": _int(request.POST.get("count"), 1),
            }
            result = client.call(request, "POST", "/showroom/waitlist/offer", json=body)
            messages.success(
                request, f"به {formatting.fa(result['offered'])} نفر اول صف پیشنهاد رزرو داده شد."
            )
        return redirect("/showroom/waitlist")
    data = client.get(request, "/showroom/waitlist")
    return _showroom_page(request, "console/showroom_waitlist.html", "صف انتظار", data=data)


@require_http_methods(["GET", "POST"])
@core_view("showroom")
def showroom_reps(request):
    if request.method == "POST":
        if not request.POST.get("agency"):
            messages.error(request, "نمایندگی کارشناس را انتخاب کنید.")
            return redirect("/showroom/reps")
        body = {
            "agency": request.POST["agency"],
            "user_id": _int(request.POST.get("user_id"), 0),
            "specialty": request.POST.get("specialty", ""),
            "is_active": request.POST.get("is_active") == "on",
            "sort_order": _int(request.POST.get("sort_order"), 100),
        }
        client.call(request, "POST", "/showroom/reps", json=body)
        messages.success(request, "کارشناس ذخیره شد.")
        return redirect("/showroom/reps")
    data = client.get(request, "/showroom/reps")
    return _showroom_page(request, "console/showroom_reps.html", "کارشناسان فروش", data=data)


# ── CRM (proposal 005) ────────────────────────────────────────────────────────────────────────────────

CRM_TABS = [
    ("/crm", "trend", "قیف فروش"),
    ("/crm/followups", "clock", "پیگیری‌های من"),
    ("/customers", "users", "مشتریان"),
]


def _crm_page(request, template, key, title, **context):
    tabs = [{"href": h, "icon": i, "label": label, "active": request.path == h} for h, i, label in CRM_TABS]
    return page(request, template, key, title, [{"label": "CRM", "href": "/crm"}], tabs=tabs, **context)


@require_GET
@core_view("sales-contacts")
def sales_contacts(request):
    if "crm.contacts.view" not in request.staff["grants"]:
        return denied(request, "sales-contacts")
    data = client.get(request, "/crm/contacts")
    response = page(request, "console/sales_contacts.html", "sales-contacts", "فهرست تماس فروش", **data)
    response["Cache-Control"] = "private, no-store"
    return response


@require_GET
@core_view("crm")
def crm(request):
    f = {k: request.GET.get(k, "").strip() for k in ("q", "source", "owner", "overdue")}
    data = client.get(request, "/crm/leads", **f)
    return _crm_page(request, "console/crm.html", "crm", "قیف فروش", data=data, f=f, filtered=any(f.values()))


@require_http_methods(["GET", "POST"])
@core_view("crm")
def crm_new(request):
    data = client.get(request, "/crm/leads", q="__none__")
    if not data["can"]["create"]:
        return denied(request, "crm")
    values, errors = {"source": "phone", "persona": "clinic_manager"}, {}
    if request.method == "POST":
        values = {
            k: request.POST.get(k, "").strip()
            for k in ("full_name", "phone", "org_name", "persona", "source", "interest", "note", "owner_id")
        }
        values["value_estimate_toman"] = _toman(request.POST.get("value_estimate_toman"))
        try:
            result = client.call(request, "POST", "/crm/leads", json=values)
            messages.success(
                request,
                "سرنخ ثبت شد."
                if result["created"]
                else "برای این شماره سرنخ باز وجود داشت؛ درخواست به همان اضافه شد.",
            )
            return redirect(f"/crm/leads/{result['id']}")
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
    return _crm_page(
        request, "console/crm_new.html", "crm", "سرنخ جدید", data=data, values=values, errors=errors
    )


CRM_ACTIONS = {"stage", "assign", "note", "followups", "link-customer", "done", "edit"}


@require_http_methods(["GET", "POST"])
@core_view("crm")
def crm_lead(request, pk):
    if request.method == "POST":
        action, post = request.POST.get("action"), request.POST
        if action not in CRM_ACTIONS:
            raise Http404
        if action == "done":
            client.call(
                request,
                "POST",
                f"/crm/followups/{_int(post.get('followup'), 0)}/done",
                json={"result": post.get("result", "")},
            )
            messages.success(request, "پیگیری انجام شد.")
        elif action == "edit":
            body = {k: post.get(k, "").strip() for k in ("full_name", "org_name", "persona", "interest")}
            body["value_estimate_toman"] = _toman(post.get("value_estimate_toman"))
            client.call(request, "PATCH", f"/crm/leads/{pk}", json=body)
            messages.success(request, "سرنخ ذخیره شد.")
        else:
            body = {
                "stage": {
                    "stage": post.get("stage"),
                    "lost_reason": post.get("lost_reason", ""),
                    "note": post.get("note", ""),
                },
                "assign": {"owner_id": _int(post.get("owner_id"), 0)},
                "note": {"body": post.get("body", ""), "kind": post.get("kind", "note")},
                "followups": {
                    "title": post.get("title", ""),
                    "due_at": post.get("due_at", ""),
                    "kind": post.get("kind", "call"),
                    "assignee_id": _int(post.get("assignee_id"), None),
                },
                "link-customer": {},
            }[action]
            client.call(request, "POST", f"/crm/leads/{pk}/{action}", json=body)
            messages.success(
                request,
                {
                    "stage": "مرحله تغییر کرد.",
                    "assign": "مسئول تغییر کرد.",
                    "note": "در تاریخچه ثبت شد.",
                    "followups": "پیگیری برنامه‌ریزی شد.",
                    "link-customer": "به مشتری وصل شد.",
                }[action],
            )
        back = post.get("back", "")
        return redirect(back if back.startswith("/crm") and "//" not in back else f"/crm/leads/{pk}")
    lead = client.get(request, f"/crm/leads/{pk}")
    default_due = (formatting.today() + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0)
    return _crm_page(
        request,
        "console/crm_lead.html",
        "crm",
        lead["full_name"],
        lead=lead,
        default_due=default_due.strftime("%Y-%m-%dT%H:%M"),
    )


@require_GET
@core_view("crm")
def crm_followups(request):
    data = client.get(request, "/crm/followups", all=request.GET.get("all"))
    groups = [
        (key, label, [x for x in data["items"] if x["bucket"] == key])
        for key, label in (("overdue", "عقب‌افتاده"), ("today", "امروز"), ("week", "۷ روز آینده"))
    ]
    return _crm_page(request, "console/crm_followups.html", "crm", "پیگیری‌های من", data=data, groups=groups)


@require_GET
@core_view("customers")
def customers(request):
    f = {k: request.GET.get(k, "").strip() for k in ("q", "persona")}
    data = client.get(request, "/crm/customers", page=request.GET.get("page"), **f)
    return _crm_page(
        request,
        "console/customers.html",
        "customers",
        "مشتریان",
        data=data,
        f=f,
        pagination=_pagination(data["page"], data["pages"]),
        query=_query(request, exclude=("page",)),
    )


@require_http_methods(["GET", "POST"])
@core_view("customers")
def customer_detail(request, pk):
    if request.method == "POST" and request.POST.get("action") == "tier":
        body = {"tier": request.POST.get("tier", ""), "note": request.POST.get("note", "")}
        client.call(request, "POST", f"/shop/customers/{pk}/tier", json=body)
        messages.success(request, "سطح قیمت مشتری ذخیره شد.")
        return redirect(f"/customers/{pk}")
    if request.method == "POST" and request.POST.get("action") == "credit":  # 009 D9: goodwill store credit
        body = {"amount": _toman(request.POST.get("amount")) or 0, "note": request.POST.get("note", "")}
        client.call(request, "POST", f"/finance/customers/{pk}", json=body)
        messages.success(request, "اعتبار خرید به حساب مشتری اضافه شد.")
        return redirect(f"/customers/{pk}#finance")
    if request.method == "POST":
        body = {k: request.POST.get(k, "").strip() for k in ("full_name", "persona", "email")}
        client.call(request, "PATCH", f"/crm/customers/{pk}", json=body)
        messages.success(request, "اطلاعات مشتری ذخیره شد.")
        return redirect(f"/customers/{pk}")
    c = client.get(request, f"/crm/customers/{pk}")
    try:
        shop = client.get(request, f"/shop/customers/{pk}/tier")  # 007: price tier + recent orders
    except CoreError as error:
        if error.status not in (403, 404):  # no shop permission (or a core without 007)
            raise
        shop = None
    try:
        club = client.get(request, f"/club/members/{pk}")  # 010: tier, points, likes
    except CoreError as error:
        if error.status not in (403, 404):  # no club permission (or a core without 010)
            raise
        club = None
    try:
        finance = client.get(request, f"/finance/customers/{pk}")  # 009: invoices, due, store credit
    except CoreError as error:
        if error.status not in (403, 404):  # no finance permission (or a core without 009)
            raise
        finance = None
    try:
        courses = client.get(request, f"/customers/{pk}/courses")  # 015: enrollments and certificates
    except CoreError as error:
        if error.status not in (403, 404):
            raise
        courses = None
    try:
        notices = client.get(request, f"/customers/{pk}/messages")  # 014 D12: what we told them, per channel
    except CoreError as error:
        if error.status not in (403, 404):
            raise
        notices = None
    return _crm_page(
        request,
        "console/customer_detail.html",
        "customers",
        c["full_name"],
        c=c,
        shop=shop,
        club=club,
        finance=finance,
        courses=courses,
        notices=notices,
    )
