"""«سیستم ← پیام‌ها» (core proposal 014-A): the message plan (families → events → rules on a timeline), the
rule drawer (timing builder, variable chips, live phone preview, SMS parts, sms.ir template, test send,
history), the send log (KPIs, filters, detail drawer, CSV) and the sms.ir template checklist; plus the small
«پیام‌ها» list on an order / visit / ticket page. The core validates and permission-checks everything; a 422
re-renders the drawer open with the messages next to the fields."""

import csv
import io
import json

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from . import formatting
from .views import _pagination, _query, core_view, page, redirect_to_section

TABS = [
    ("/messages", "list", "برنامه‌ی پیام‌ها"),
    ("/messages/log", "history", "گزارش ارسال"),
    ("/messages/templates", "sms", "قالب‌های sms.ir"),
]
FIELDS = (
    "name",
    "text",
    "category",
    "timing",
    "amount",
    "unit",
    "send_at",
    "sms_template_id",
    "is_active",
    "reason",
)
CATEGORIES = (
    ("essential", "ضروری"),
    ("service", "خدمات"),
    ("reminder", "یادآوری"),
    ("marketing", "تبلیغاتی"),
)
UNITS = (("days", "روز"), ("hours", "ساعت"), ("minutes", "دقیقه"))
LOG_FILTERS = ("family", "channel", "status", "q", "since", "until", "customer", "ref", "page")


def _page(request, template, title, crumbs=(), **context):
    tabs = [{"href": h, "icon": i, "label": label, "active": request.path == h} for h, i, label in TABS]
    trail = [{"label": "پیام‌ها", "href": "/messages"}, *crumbs]
    return page(
        request, template, "messages", title, trail, tabs=tabs, categories=CATEGORIES, units=UNITS, **context
    )


def _plan_page(request, family="", drawer=None):
    data = client.get(request, "/messages/plan")
    families = data["families"]
    current = next((f for f in families if f["key"] == family), families[0])
    return _page(
        request,
        "console/messages/plan.html",
        "پیام‌های خودکار",
        [{"label": current["label"]}],
        data=data,
        family=current,
        drawer=drawer,
    )


def _digits(value):
    return "".join(
        ch for ch in str(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit()
    )


def _payload(post):
    body = {k: post.get(k, "") for k in FIELDS}
    body["is_active"] = "1" if post.get("is_active") else "0"
    body["amount"] = _digits(body["amount"]) or "0"
    body["sms_template_id"] = _digits(body["sms_template_id"]) or "0"
    return body


def _rule_payload(rule):
    """The current values of a rule as the editor would post them (used by the template checklist)."""
    return {
        "name": rule["name"],
        "text": rule["text"],
        "category": rule["category"],
        "timing": rule["timing"],
        "amount": str(rule["amount"]),
        "unit": rule["unit"],
        "send_at": rule["send_at"],
        "sms_template_id": str(rule["sms_template_id"]),
        "is_active": "1" if rule["is_active"] else "0",
    }


@require_http_methods(["GET", "POST"])
@core_view("messages")
def plan(request):
    family = request.GET.get("family", "") or request.POST.get("family", "")
    if request.method == "GET":
        return _plan_page(request, family)
    action, pk = request.POST.get("action", "save"), request.POST.get("id", "")
    back = f"/messages?family={family}" if family else "/messages"
    event = request.POST.get("event", "")
    try:
        if action == "save":
            body = _payload(request.POST)
            if pk:
                client.call(request, "POST", f"/messages/rules/{pk}", json=body)
            else:
                client.call(request, "POST", "/messages/rules", json=body | {"event": event})
            messages.success(request, "پیام ذخیره شد.")
        elif action == "toggle":
            detail = client.get(request, f"/messages/rules/{pk}")["rule"]
            body = _rule_payload(detail) | {"is_active": "0" if detail["is_active"] else "1"}
            body["reason"] = request.POST.get("reason", "")
            client.call(request, "POST", f"/messages/rules/{pk}", json=body)
            messages.success(request, "پیام خاموش شد." if detail["is_active"] else "پیام روشن شد.")
        elif action == "delete":
            client.call(request, "POST", f"/messages/rules/{pk}/delete")
            messages.success(request, "پیام حذف شد.")
        elif action == "test":
            sent = client.call(request, "POST", f"/messages/rules/{pk}/test")
            if sent["sent"]:
                messages.success(request, f"پیامک آزمایشی به شماره‌ی …{sent['phone']} فرستاده شد.")
            else:
                messages.error(request, "این پیام قالب sms.ir ندارد؛ پیامک آزمایشی فرستاده نشد.")
    except CoreError as error:
        if action != "save" or error.status != 422:
            raise
        drawer = _drawer_context(request, pk, event, error=error)
        return _plan_page(request, family, drawer)
    return redirect_to_section(request, back, f"ev-{event.replace('.', '-')}" if event else "plan")


def _drawer_context(request, pk="", event="", error=None):
    if pk:
        data = client.get(request, f"/messages/rules/{pk}")
    else:
        can = client.get(request, "/messages/plan")["can"]
        data = client.get(request, "/messages/rules/new", event=event) | {
            "rule": None,
            "history": [],
            "can": can,
        }
    rule, timed = data.get("rule"), data["event"]["timed"]
    defaults = {
        "name": "",
        "text": "صدرا آکو: ",
        "category": "service",
        "timing": "before" if timed else "after",
        "amount": "1",
        "unit": "days",
        "send_at": "10:00" if timed else "",
        "sms_template_id": "",
        "is_active": True,
        "reason": "",
    }
    values = _rule_payload(rule) | {"is_active": rule["is_active"], "reason": ""} if rule else defaults
    if error:
        values = {k: request.POST.get(k, "") for k in FIELDS}
        values["is_active"] = bool(request.POST.get("is_active"))
    if values["sms_template_id"] in ("0", 0):
        values["sms_template_id"] = ""
    data["v"] = values
    data["samples"] = json.dumps(
        {x["name"]: x["sample"] for x in data["event"]["variables"]}, ensure_ascii=False
    )
    data["form"] = request.POST if error else None
    data["errors"] = error.details if error else {}
    data["error"] = error.message if error else ""
    return data


@require_GET
@core_view("messages")
def rule_drawer(request, pk=None):
    data = _drawer_context(request, pk or "", request.GET.get("event", ""))
    context = {"d": data, "family": request.GET.get("family", ""), "categories": CATEGORIES, "units": UNITS}
    return render(request, "console/messages/_rule_drawer.html", context)


@require_GET
@core_view("messages")
def log(request):
    params = {k: request.GET.get(k, "") for k in LOG_FILTERS}
    query = {k: v for k, v in params.items() if v}
    if request.GET.get("export") == "csv":
        return _csv(request, query)
    data = client.get(request, "/messages/log", **query)
    return _page(
        request,
        "console/messages/log.html",
        "گزارش ارسال پیام‌ها",
        [{"label": "گزارش ارسال"}],
        data=data,
        f=params,
        pagination=_pagination(data["page"], max(1, -(-data["total"] // data["page_size"]))),
        query=_query(request, exclude=("page",)),
        csv_query=_query(request, exclude=("page", "export")),
    )


def _csv(request, query):
    data = client.get(request, "/messages/log", export="1", **{k: v for k, v in query.items() if k != "page"})
    out = io.StringIO()
    out.write("﻿")  # Excel opens UTF-8 Persian text correctly with a BOM
    writer = csv.writer(out)
    writer.writerow(
        ["زمان", "راه", "وضعیت", "پیام", "رویداد", "مشتری", "موبایل", "مرجع", "متن", "دلیل / خطا"]
    )
    channels = {"sms": "پیامک", "bale": "بله", "panel": "پنل", "auto": "زمان‌بندی"}
    for row in data["items"]:
        customer = row["customer"] or {}
        writer.writerow(
            [
                formatting.jdatetime(row["at"]),
                channels.get(row["channel"], row["channel"]),
                row["status_label"],
                (row["rule"] or {}).get("name", ""),
                (row["event"] or {}).get("label", ""),
                customer.get("name", ""),
                customer.get("phone", ""),
                row["ref"],
                row["text"],
                row["reason"] or row["error"],
            ]
        )
    response = HttpResponse(out.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="messages.csv"'
    return response


@require_http_methods(["GET", "POST"])
@core_view("messages")
def templates_page(request):
    if request.method == "POST":
        pk = request.POST.get("id", "")
        if request.POST.get("action") == "test":
            sent = client.call(request, "POST", f"/messages/rules/{pk}/test")
            if sent["sent"]:
                messages.success(request, f"پیامک آزمایشی به شماره‌ی …{sent['phone']} فرستاده شد.")
            else:
                messages.error(request, "این پیام قالب sms.ir ندارد؛ پیامک آزمایشی فرستاده نشد.")
        else:
            detail = client.get(request, f"/messages/rules/{pk}")["rule"]
            template = _digits(request.POST.get("sms_template_id")) or "0"
            client.call(
                request,
                "POST",
                f"/messages/rules/{pk}",
                json=_rule_payload(detail) | {"sms_template_id": template},
            )
            messages.success(request, "شناسه‌ی قالب ذخیره شد.")
        return redirect_to_section(request, "/messages/templates", f"t-{pk}")
    data = client.get(request, "/messages/plan")
    rows = [
        r | {"event_label": e["label"], "family_label": f["label"]}
        for f in data["families"]
        for e in f["events"]
        for r in e["rules"]
        if r["is_active"]
    ]
    missing = [r for r in rows if not r["sms_template_id"]]
    show = request.GET.get("show", "missing" if missing else "all")
    shown = missing if show == "missing" else rows
    return _page(
        request,
        "console/messages/templates.html",
        "قالب‌های sms.ir",
        [{"label": "قالب‌های sms.ir"}],
        data=data,
        rows=shown,
        total=len(rows),
        missing=len(missing),
        show=show,
    )


@require_GET
@core_view("messages")
def for_object(request):
    """The «پیام‌ها» card of an order / visit / ticket page (loaded by HTMX)."""
    ref = request.GET.get("ref", "")
    try:
        data = client.get(request, "/messages/for", ref=ref)
    except CoreError as error:
        if error.status not in (403, 404):
            raise
        data = None
    context = {"data": data, "ref": ref, "label": request.GET.get("label", ""), "mt": request.GET.get("mt")}
    return render(request, "console/messages/_for_object.html", context)
