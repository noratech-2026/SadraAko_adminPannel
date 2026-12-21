"""«طرح‌های مراقبت» (core proposal 011): overview, sold plans, counter sale, a plan's file (cancel, waive the
waiting days, notes, receipt), the periodic-service queue and the plan levels with their price table. The core
checks `contracts.view / contracts.subscriptions.manage / contracts.service_plans.manage` on every call; the
buttons here only follow what the core says the user can do."""

from django.contrib import messages
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.core_api import client
from apps.core_api.client import CoreError

from .views import _pagination, _query, _safe_next, core_view, page

TABS = [
    ("/care", "dashboard", "نمای کلی"),
    ("/care/list", "shield", "طرح‌های فروخته‌شده"),
    ("/care/visits", "calendar", "سرویس‌های دوره‌ای"),
    ("/care/plans", "tag", "سطح‌ها و قیمت"),
]
PLAN_FIELDS = (
    "code",
    "name",
    "tagline",
    "accent",
    "rank",
    "parts_discount_pct",
    "response_hours",
    "repairs_limit",
    "tax_category",
)
PLAN_FLAGS = ("labor_covered", "onsite_free", "priority", "is_featured", "is_active")
METHODS = (("cash", "نقد"), ("pos", "کارت‌خوان"), ("transfer", "کارت به کارت / حواله"))
NEW_PLAN = {"accent": "bronze", "is_active": True, "tax_category": "technical", "highlights": []}
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def _digits(value):
    return "".join(ch for ch in str(value or "").translate(DIGITS) if ch.isdigit())


def _page(request, template, title, crumbs=(), **context):
    tabs = [
        {
            "href": h,
            "icon": i,
            "label": label,
            "active": request.path == h or (h == "/care/list" and request.path.startswith("/care/s/")),
        }
        for h, i, label in TABS
    ]
    trail = [{"label": "طرح‌های مراقبت", "href": "/care"}, *crumbs]
    return page(request, template, "care", title, trail, tabs=tabs, **context)


@require_GET
@core_view("care")
def overview(request):
    data = client.get(request, "/care/overview")
    return _page(request, "console/care/overview.html", "طرح‌های مراقبت", data=data)


@require_GET
@core_view("care")
def subscriptions(request):
    f = {k: request.GET.get(k, "").strip() for k in ("q", "status", "plan")}
    data = client.get(request, "/care/subscriptions", page=request.GET.get("page") or 1, **f)
    return _page(
        request,
        "console/care/list.html",
        "طرح‌های فروخته‌شده",
        [{"label": "فروخته‌شده"}],
        data=data,
        f=f,
        pagination=_pagination(data["page"], max(1, -(-data["total"] // data["page_size"]))),
        query=_query(request, exclude=("page",)),
    )


@require_http_methods(["GET", "POST"])
@core_view("care")
def sell(request):
    """Counter / phone sale: find the device, pick the plan and term, optional staff discount."""
    device = (request.POST.get("device") or request.GET.get("device") or "").strip()
    quote, error, errors = None, "", {}
    plan_id, _, months = (request.POST.get("pick") or "").partition(":")
    if request.method == "POST":
        try:
            made = client.call(
                request,
                "POST",
                "/care/subscriptions",
                json={
                    "device_id": _digits(request.POST.get("device_id")),
                    "plan_id": _digits(plan_id),
                    "months": _digits(months),
                    "discount_toman": _digits(request.POST.get("discount_toman")) or 0,
                },
            )
            messages.success(
                request,
                f"طرح {made['code']} ثبت شد. مشتری از پنل خود آنلاین می‌پردازد، یا دریافت را همین‌جا ثبت کنید.",
            )
            return redirect(f"/care/s/{made['id']}")
        except CoreError as e:
            if e.status not in (409, 422):
                raise
            error, errors = e.message, e.details or {}
    if device:
        try:
            quote = client.get(request, "/care/quote", device=device)
        except CoreError as e:
            if e.status not in (404, 422):
                raise
            error = error or e.message
    for row in (quote or {}).get("plans", []):
        for term in row["terms"]:
            term["picked"] = str(row["id"]) == plan_id and str(term["months"]) == months
    return _page(
        request,
        "console/care/sell.html",
        "فروش طرح مراقبت",
        [{"label": "فروش"}],
        device=device,
        quote=quote,
        error=error,
        errors=errors,
        status=422 if request.method == "POST" else 200,
    )


@require_GET
@core_view("care")
def subscription(request, pk):
    data = client.get(request, f"/care/subscriptions/{pk}")
    return _page(
        request,
        "console/care/detail.html",
        f"طرح {data['code']}",
        [{"label": "فروخته‌شده", "href": "/care/list"}, {"label": data["code"]}],
        s=data,
        methods=METHODS,
    )


@require_POST
@core_view("care")
def subscription_action(request, pk, action):
    p = request.POST
    if action == "receipt":
        client.call(
            request,
            "POST",
            "/finance/receipts",
            json={
                "subscription_id": pk,
                "method": p.get("method", ""),
                "amount": _digits(p.get("amount")),
                "reference": p.get("reference", ""),
                "note": p.get("note", ""),
            },
        )
        messages.success(request, "دریافت ثبت شد؛ طرح فعال و صورتحساب آن صادر می‌شود.")
    elif action == "cancel":
        client.call(
            request,
            "POST",
            f"/care/subscriptions/{pk}/cancel",
            json={"reason": p.get("reason", ""), "refund": p.get("refund") == "1"},
        )
        messages.success(request, "طرح لغو شد.")
    elif action == "waive":
        client.call(request, "POST", f"/care/subscriptions/{pk}/waive", json={"note": p.get("note", "")})
        messages.success(request, "دوره‌ی انتظار برداشته شد؛ پوشش از امروز برقرار است.")
    elif action == "note":
        client.call(request, "POST", f"/care/subscriptions/{pk}/note", json={"body": p.get("body", "")})
        messages.success(request, "یادداشت ثبت شد.")
    return redirect(f"/care/s/{pk}")


@require_http_methods(["GET", "POST"])
@core_view("care")
def visits(request):
    if request.method == "POST":
        client.call(
            request,
            "POST",
            f"/care/visits/{_digits(request.POST.get('id'))}",
            json={"status": request.POST.get("status", ""), "note": request.POST.get("note", "")},
        )
        messages.success(request, "وضعیت سرویس دوره‌ای ثبت شد.")
        return redirect(_safe_next(request, "/care/visits"))
    data = client.get(request, "/care/visits")
    return _page(
        request, "console/care/visits.html", "سرویس‌های دوره‌ای", [{"label": "سرویس‌های دوره‌ای"}], data=data
    )


def _price_rows(post, terms):
    """The price grid of the plan form: one group per device category ('' = every device), a cell per term."""
    rows = []
    for g in range(int(_digits(post.get("groups")) or 0)):
        category = _digits(post.get(f"g{g}-category")) or None
        for months in terms:
            price = _digits(post.get(f"g{g}-{months}-price"))
            if not price:
                continue
            rows.append(
                {
                    "months": months,
                    "category_id": category,
                    "price_toman": price,
                    "value_toman": _digits(post.get(f"g{g}-{months}-value")) or None,
                    "visits": _digits(post.get(f"g{g}-{months}-visits")) or 0,
                }
            )
    return rows


def _groups(plan, terms):
    """Saved prices as form groups, plus an empty one for a new category."""
    groups = {}
    for row in (plan or {}).get("prices", []):
        group = groups.setdefault(row["category_id"], {"category_id": row["category_id"], "cells": {}})
        group["cells"][row["months"]] = row
    ordered = sorted(groups.values(), key=lambda g: g["category_id"] or 0)
    if not any(g["category_id"] is None for g in ordered):
        ordered.insert(0, {"category_id": None, "cells": {}})
    ordered.append({"category_id": "new", "cells": {}})
    return [
        {"category_id": g["category_id"], "cells": [{"months": m, **g["cells"].get(m, {})} for m in terms]}
        for g in ordered
    ]


@require_http_methods(["GET", "POST"])
@core_view("care")
def plans(request):
    data = client.get(request, "/care/plans")
    edit, errors, typed = request.GET.get("edit", ""), {}, None
    if request.method == "POST":
        p = request.POST
        pk = _digits(p.get("id"))
        values = {k: p.get(k, "").strip() for k in PLAN_FIELDS}
        body = values | {k: p.get(k) == "1" for k in PLAN_FLAGS}
        for key in ("rank", "parts_discount_pct", "response_hours", "repairs_limit"):
            body[key] = _digits(body[key]) or None
        body["highlights"] = [line.strip() for line in p.get("highlights", "").splitlines() if line.strip()]
        rows = _price_rows(p, data["terms"])
        try:
            saved = client.call(request, "POST", f"/care/plans/{pk}" if pk else "/care/plans", json=body)
            pk = str(saved["id"])  # a refused price table must not create the level a second time
            client.call(request, "POST", f"/care/plans/{pk}/prices", json={"rows": rows})
            messages.success(request, "طرح ذخیره شد. طرح‌های فروخته‌شده مزایای زمان خرید خود را نگه می‌دارند.")
            return redirect("/care/plans")
        except CoreError as e:
            if e.status not in (409, 422):
                raise
            messages.error(request, e.message)
            errors, edit = e.details or {"form": e.message}, pk or "new"
            data = client.get(request, "/care/plans")
            typed = body | {
                "prices": [
                    r | {"category_id": int(r["category_id"]) if r["category_id"] else None} for r in rows
                ]
            }
    plan = next((x for x in data["items"] if str(x["id"]) == str(edit)), None) if edit != "new" else None
    form = None
    if edit and (plan or edit == "new") and data["can"]["plans"]:
        shown = (plan or NEW_PLAN) | (typed or {})  # after a refusal the form keeps what was typed
        form = {"id": plan["id"] if plan else "", "plan": shown, "groups": _groups(shown, data["terms"])}
    return _page(
        request,
        "console/care/plans.html",
        "سطح‌ها و قیمت",
        [{"label": "سطح‌ها و قیمت"}],
        data=data,
        form=form,
        errors=errors,
        status=422 if errors else 200,
    )
