"""Back office «سفارش‌ها» (core proposal 007): overview with work queues, the order list with CSV, the order
page (readiness per line, prepare, allocate, ship, pickup, deliver, cancel, notes, payments and refunds),
returns, refunds, payments, abandoned carts; «قیمت‌گذاری» under «انبار» and «کدهای تخفیف» under marketing.
Every read and write goes to the core `/shop/*` API; the core decides permissions and strips amounts for
roles without `orders.financials.view`."""

import csv

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from . import formatting
from .content_views import tabs_for as content_tabs
from .inventory_views import _page as inventory_page
from .views import core_view, page, redirect_to_section

TABS = [  # (href, icon, label, codes: shown when the user holds any; empty = everyone in the section)
    ("/orders", "dashboard", "نمای کلی", ()),
    ("/orders/list", "list", "سفارش‌ها", ()),
    ("/orders/returns", "refresh", "مرجوعی", ()),
    ("/orders/payments", "wallet", "پرداخت‌ها و بازپرداخت", ("finance.payments.view",)),
    ("/orders/carts", "cart", "سبدهای رهاشده", ("cart.orders.view",)),
]
FILTERS = ("q", "status", "queue", "method")
DONE = {
    "prepare": "آماده‌سازی شروع شد.",
    "allocate": "موجودی ردیف رزرو شد.",
    "ship": "ارسال ثبت شد؛ پیامک برای مشتری رفت.",
    "deliver": "تحویل ثبت شد.",
    "cancel": "سفارش لغو شد.",
    "note": "ثبت شد.",
}
QUEUE_LABELS = {
    "to_prepare": "منتظر آماده‌سازی",
    "preparing": "در حال آماده‌سازی",
    "waiting_supply": "منتظر ساخت / رسیدن کالا",
    "awaiting_balance": "منتظر پرداخت مانده",
    "pending_payment": "منتظر پرداخت",
    "shipped": "ارسال‌شده",
}


def _page(request, template, title, crumbs=(), **context):
    grants = (getattr(request, "staff", None) or {}).get("grants", {})
    tabs = [
        {
            "href": h,
            "icon": i,
            "label": label,
            "active": request.path == h or (h == "/orders/list" and request.path[8:].isdigit()),
        }
        for h, i, label, codes in TABS
        if not codes or any(code in grants for code in codes)
    ]
    trail = [{"label": "سفارش‌ها", "href": "/orders"}, *crumbs]
    return page(request, template, "orders", title, trail, tabs=tabs, **context)


def _digits(value):
    return "".join(
        ch for ch in str(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit()
    )


def _back(request, fallback):
    return redirect(request.headers.get("HX-Current-URL") or request.META.get("HTTP_REFERER") or fallback)


# ── overview, list ──────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("orders")
def overview(request):
    data = client.get(request, "/shop/overview")
    queues = [
        {"key": k, "label": label, "count": data["counts"].get(k, 0)} for k, label in QUEUE_LABELS.items()
    ]
    return _page(request, "console/orders/overview.html", "سفارش‌ها", data=data, queues=queues)


@require_GET
@core_view("orders")
def order_list(request):
    f = {k: request.GET.get(k, "").strip() for k in FILTERS}
    data = client.get(request, "/shop/orders", **f)
    if request.GET.get("format") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="orders.csv"'
        response.write("﻿")
        out = csv.writer(response)
        money = data["can"]["money"]
        head = ["کد", "وضعیت", "مشتری", "موبایل", "ارسال", "شهر", "اقلام", "ثبت", "پرداخت"]
        out.writerow(head + (["جمع (تومان)", "پرداخت‌شده (تومان)", "کد تخفیف"] if money else []))
        for o in data["items"]:
            row = [
                o["code"],
                o["status_label"],
                o["customer"]["full_name"],
                "0" + o["customer"]["phone"].removeprefix("+98"),
                o["method_label"],
                o["city"],
                o["units"] or 0,
                formatting.jdate(o["created_at"]),
                formatting.jdate(o["paid_at"]) if o["paid_at"] else "",
            ]
            if money:
                row += [o["total_toman"], o["paid_toman"], o["coupon_code"]]
            out.writerow(row)
        return response
    meta = client.get(request, "/shop/meta")
    return _page(
        request,
        "console/orders/list.html",
        "فهرست سفارش‌ها",
        [{"label": "فهرست"}],
        data=data,
        meta=meta,
        f=f,
        queue_labels=QUEUE_LABELS,
    )


# ── order page ──────────────────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("orders")
def order(request, pk):
    if request.method == "POST":
        return _order_post(request, pk)
    o = client.get(request, f"/shop/orders/{pk}")
    meta = client.get(request, "/shop/meta")
    lines = o["lines_detail"]
    return _page(
        request,
        "console/orders/order.html",
        o["code"],
        [{"label": "فهرست", "href": "/orders/list"}, {"label": o["code"]}],
        o=o,
        can=o["can"],
        meta=meta,
        lines=lines,
        shippable=[ln for ln in lines if ln["shippable"]],
        waiting=[ln for ln in lines if not ln["ready"] and not ln["shipped"]],
    )


def _order_post(request, pk):
    p = request.POST
    action = p.get("action", "")
    if action not in DONE:
        raise Http404
    if action == "ship":
        body = {
            "line_ids": [_digits(x) for x in p.getlist("line_ids") if _digits(x)],
            "tracking_code": p.get("tracking_code", ""),
            "carrier": p.get("carrier", ""),
        }
    elif action == "allocate":
        body = {"line_id": _digits(p.get("line_id"))}
    elif action == "note":
        body = {"body": p.get("body", ""), "public": p.get("public", "")}
    else:
        body = {"reason": p.get("reason", ""), "pickup_code": _digits(p.get("pickup_code"))}
    client.call(request, "POST", f"/shop/orders/{pk}/{action}", json=body)
    messages.success(request, DONE[action])
    anchor = {"note": "timeline", "allocate": "lines", "ship": "lines"}.get(action, "top")
    return redirect_to_section(request, f"/orders/{pk}", anchor)


# ── returns, payments, refunds, carts ───────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("orders")
def returns(request):
    if request.method == "POST":
        p = request.POST
        action = p.get("action", "")
        if action not in ("approve", "reject", "receive"):
            raise Http404
        body = {"reason": p.get("reason", ""), "warehouse_id": _digits(p.get("warehouse_id"))}
        client.call(request, "POST", f"/shop/returns/{_digits(p.get('return'))}/{action}", json=body)
        messages.success(
            request,
            {
                "approve": "مرجوعی تأیید شد؛ مشتری پیامک گرفت.",
                "reject": "مرجوعی رد شد.",
                "receive": "کالا دریافت و در انبار ثبت شد؛ بازپرداخت به مالی رفت.",
            }[action],
        )
        return _back(request, "/orders/returns")
    status = request.GET.get("status", "open")
    data = client.get(request, "/shop/returns", status=status)
    meta = client.get(request, "/shop/meta")
    return _page(
        request,
        "console/orders/returns.html",
        "مرجوعی‌ها",
        [{"label": "مرجوعی"}],
        data=data,
        meta=meta,
        shown=status,
    )


@require_http_methods(["GET", "POST"])
@core_view("orders")
def payments(request):
    if request.method == "POST":
        p = request.POST
        client.call(
            request,
            "POST",
            f"/shop/refunds/{_digits(p.get('refund'))}/done",
            json={"method": p.get("method", ""), "reference": p.get("reference", "")},
        )
        messages.success(request, "بازپرداخت ثبت شد.")
        return _back(request, "/orders/payments")
    f = {k: request.GET.get(k, "") for k in ("status", "purpose")}
    data = client.get(request, "/shop/payments", **f)
    refunds = client.get(request, "/shop/refunds", status=request.GET.get("refunds", "pending"))
    meta = client.get(request, "/shop/meta")
    return _page(
        request,
        "console/orders/payments.html",
        "پرداخت‌ها و بازپرداخت",
        [{"label": "پرداخت‌ها"}],
        data=data,
        refunds=refunds,
        meta=meta,
        f=f,
        refunds_status=request.GET.get("refunds", "pending"),
    )


@require_http_methods(["GET", "POST"])
@core_view("orders")
def carts(request):
    if request.method == "POST":
        result = client.call(request, "POST", f"/shop/carts/{_digits(request.POST.get('cart'))}/follow-up")
        messages.success(request, "سرنخ پیگیری در CRM ساخته شد.")
        return redirect(f"/crm/leads/{result['lead_id']}")
    data = client.get(request, "/shop/carts")
    return _page(
        request, "console/orders/carts.html", "سبدهای رهاشده", [{"label": "سبدهای رهاشده"}], data=data
    )


# ── pricing (under «انبار») ─────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("inventory")
def pricing(request):
    if request.method == "POST":
        p = request.POST
        if p.get("action") == "tiers":
            body = {k: p.get(k, "") for k in ("tier_wholesale", "tier_partner")}
            client.call(request, "POST", "/shop/pricing/tiers", json=body)
            messages.success(request, "درصد سطوح قیمت ذخیره شد.")
        else:
            body = {"min_qty": p.getlist("min_qty"), "percent": p.getlist("percent")}
            if p.get("part_id"):
                body["part_id"] = _digits(p.get("part_id"))
            client.call(request, "POST", "/shop/pricing/ladder", json=body)
            messages.success(request, "پله‌های تخفیف تعداد ذخیره شد.")
        return _back(request, "/inventory/pricing")
    data = client.get(request, "/shop/pricing")
    return inventory_page(
        request, "console/inventory/pricing.html", "قیمت‌گذاری قطعات", [{"label": "قیمت‌گذاری"}], data=data
    )


# ── coupons (marketing) ─────────────────────────────────────────────────────────────────────────────


COUPON_FIELDS = (
    "code",
    "kind",
    "percent",
    "amount_toman",
    "min_subtotal_toman",
    "max_uses",
    "max_uses_per_customer",
    "category_id",
    "valid_from",
    "valid_until",
    "note",
)


@require_http_methods(["GET", "POST"])
@core_view("marketing")
def coupons(request):
    values, errors = {}, {}
    if request.method == "POST":
        p = request.POST
        if p.get("action") == "active":
            client.call(
                request,
                "POST",
                f"/shop/coupons/{_digits(p.get('coupon'))}/active",
                json={"active": p.get("active")},
            )
            messages.success(request, "وضعیت کد تخفیف تغییر کرد.")
            return _back(request, "/marketing/coupons")
        values = {k: p.get(k, "").strip() for k in COUPON_FIELDS}
        body = dict(values)
        for key in ("amount_toman", "min_subtotal_toman", "max_uses", "max_uses_per_customer"):
            body[key] = _digits(body[key])
        for key, clock in (("valid_from", "00:00:00"), ("valid_until", "23:59:59")):
            if body[key]:  # a Gregorian date from the date picker → the start / end of that Tehran day
                body[key] = f"{body[key]}T{clock}+03:30"
        try:
            client.call(request, "POST", "/shop/coupons", json=body)
            messages.success(request, f"کد تخفیف {values['code'].upper()} ساخته شد.")
            return redirect("/marketing/coupons")
        except CoreError as error:
            if error.status not in (409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
    data = client.get(request, "/shop/coupons")
    return page(
        request,
        "console/marketing/coupons.html",
        "marketing",
        "کدهای تخفیف",
        [{"label": "محتوا و کمپین", "href": "/marketing"}, {"label": "کدهای تخفیف"}],
        tabs=content_tabs(request),
        data=data,
        values=values or {"kind": "percent", "max_uses_per_customer": "1"},
        errors=errors,
        status=422 if errors else 200,
    )
