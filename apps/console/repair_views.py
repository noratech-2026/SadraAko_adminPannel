"""Back office «تعمیرات» (core proposal 008): overview, Kanban board, list with CSV, staff intake and the
ticket page where technicians work (triage, assignment, intake, quote builder, work log with parts from
stock, files, timeline, delivery). Every read and write goes to the core `/repairs/*` API; the core checks
the permission and the ticket's record scope of each action — a technician only sees their own tickets."""

import csv

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from . import formatting
from .views import UPLOAD_TIMEOUT, core_view, page, redirect_to_section

TABS = [
    ("/repairs", "dashboard", "نمای کلی"),
    ("/repairs/board", "grid", "کارتابل"),
    ("/repairs/list", "list", "فهرست"),
]
FILTERS = (
    "q",
    "technician",
    "priority",
    "discipline",
    "channel",
    "status",
    "service_type",
    "sla",
    "closed",
    "sort",
)
DONE = {
    "assign": "کارشناس تعیین شد.",
    "retriage": "تریاژ به‌روز شد.",
    "details": "جزئیات ذخیره شد.",
    "intake": "پذیرش دستگاه ثبت شد.",
    "move": "وضعیت پرونده تغییر کرد.",
    "quote": "پیش‌نویس پیش‌فاکتور ذخیره شد؛ برای مشتری «ارسال» کنید.",
    "send-quote": "پیش‌فاکتور برای مشتری ارسال شد (پیامک).",
    "decision": "تصمیم مشتری ثبت شد.",
    "work": "در گزارش کار ثبت شد.",
    "use-part": "قطعه از انبار کسر و در پرونده ثبت شد.",
    "return-part": "قطعه به انبار برگشت.",
    "files": "فایل‌ها اضافه شد.",
    "note": "ثبت شد.",
    "deliver": "دستگاه تحویل شد؛ گارانتی تعمیر در شناسنامه ثبت شد.",
    "return": "عودت دستگاه ثبت شد.",
}
ANCHORS = {
    "assign": "assign",
    "retriage": "triage",
    "details": "assign",
    "intake": "intake",
    "quote": "quote",
    "send-quote": "quote",
    "decision": "quote",
    "work": "work",
    "use-part": "work",
    "return-part": "work",
    "files": "files",
    "note": "timeline",
    "hide-file": "files",
}


def _page(request, template, title, crumbs=(), **context):
    tabs = [{"href": h, "icon": i, "label": label, "active": request.path == h} for h, i, label in TABS]
    trail = [{"label": "تعمیرات", "href": "/repairs"}, *crumbs]
    return page(request, template, "repairs", title, trail, tabs=tabs, **context)


def _digits(value):
    return "".join(
        ch for ch in str(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit()
    )


def _filters(request):
    return {k: request.GET.get(k, "").strip() for k in FILTERS}


# ── overview, board, list ────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("repairs")
def overview(request):
    data = client.get(request, "/repairs/overview")
    return _page(request, "console/repairs/overview.html", "تعمیرات و اورهال", data=data)


@require_GET
@core_view("repairs")
def board(request):
    f = _filters(request)
    f["closed"] = ""
    data = client.get(request, "/repairs/tickets", **f)
    meta = client.get(request, "/repairs/meta")
    by_status = {}
    for t in data["items"]:
        by_status.setdefault(t["status"], []).append(t)
    columns = [
        {"key": key, "label": label, "tickets": by_status.get(key, [])}
        for key, label in meta["board"]
        if by_status.get(key) or key not in ("rejected", "unrepairable")
    ]
    filtered = any(v for k, v in f.items() if k not in ("closed", "sort"))
    return _page(
        request,
        "console/repairs/board.html",
        "کارتابل تعمیرات",
        data=data,
        meta=meta,
        columns=columns,
        f=f,
        filtered=filtered,
        breached=sum(1 for t in data["items"] if t["sla"] == "breached"),
    )


@require_GET
@core_view("repairs")
def ticket_list(request):
    f = _filters(request)
    data = client.get(request, "/repairs/tickets", **f)
    if request.GET.get("format") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="repairs.csv"'
        response.write("﻿")
        out = csv.writer(response)
        out.writerow(
            [
                "کد",
                "وضعیت",
                "دستگاه",
                "سریال",
                "مشتری",
                "موبایل",
                "سرویس",
                "اولویت",
                "کارشناس",
                "پیش‌فاکتور (تومان)",
                "ثبت",
                "بسته‌شده",
            ]
        )
        for t in data["items"]:
            out.writerow(
                [
                    t["code"],
                    t["status_label"],
                    f"{t['model']['brand']} {t['model']['name']}",
                    t["serial"],
                    t["customer"]["full_name"],
                    "0" + t["customer"]["phone"].removeprefix("+98"),
                    t["problem_label"],
                    t["priority_label"],
                    (t["technician"] or {}).get("full_name", ""),
                    t["quote_total"] or "",
                    formatting.jdate(t["created_at"]),
                    formatting.jdate(t["closed_at"]) if t["closed_at"] else "",
                ]
            )
        return response
    meta = client.get(request, "/repairs/meta")
    return _page(request, "console/repairs/list.html", "فهرست پرونده‌ها", data=data, meta=meta, f=f)


# ── staff intake ─────────────────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("repairs")
def new(request):
    meta = client.get(request, "/repairs/meta")
    phone = request.GET.get("phone", "").strip() or request.POST.get("phone", "").strip()
    lookup = client.get(request, "/repairs/customer-lookup", phone=phone) if phone else None
    values, errors = {"service_type": "repair", "channel": "dropoff", "phone": phone}, {}
    if request.method == "POST":
        p = request.POST
        values = {
            k: p.get(k, "").strip()
            for k in (
                "phone",
                "full_name",
                "persona",
                "customer_id",
                "device_id",
                "device_model_id",
                "serial",
                "service_type",
                "problem",
                "description",
                "channel",
                "address",
            )
        }
        values["express"] = p.get("express") == "1"
        body = dict(values)
        body["answers"] = {k.removeprefix("q_"): v for k, v in p.items() if k.startswith("q_") and v.strip()}
        if body["service_type"] != "repair":
            body["problem"], body["answers"] = "", {}
        try:
            created = client.call(request, "POST", "/repairs/tickets", json=body)
            messages.success(
                request, f"پرونده‌ی {created['code']} ساخته شد و تریاژ شد؛ کارشناس را تعیین کنید."
            )
            return redirect(f"/repairs/{created['id']}")
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
    if lookup is None and phone:
        lookup = {"customer": None, "devices": []}
    if lookup is None:
        lookup = client.get(request, "/repairs/customer-lookup", phone="")
    return _page(
        request,
        "console/repairs/new.html",
        "پرونده‌ی جدید",
        [{"label": "پرونده‌ی جدید"}],
        meta=meta,
        lookup=lookup,
        values=values,
        errors=errors,
        status=422 if errors else 200,
    )


# ── ticket page ──────────────────────────────────────────────────────────────────────────────────────


def _picker(request, model_id):
    return client.get(request, "/repairs/parts", model=model_id)["items"]


@require_http_methods(["GET", "POST"])
@core_view("repairs")
def ticket(request, pk):
    if request.method == "POST":
        return _ticket_post(request, pk)
    data = client.get(request, f"/repairs/tickets/{pk}")
    meta = client.get(request, "/repairs/meta")
    t, can = data["ticket"], data["can"]
    parts = _picker(request, t["model"]["id"]) if (can["quote"] or can["work"]) else []
    open_quote = next((q for q in data["quotes"] if q["status"] in ("draft", "sent")), None)
    draft = open_quote if open_quote and open_quote["status"] == "draft" else None
    approved = next((q for q in data["quotes"] if q["status"] == "approved"), None)
    lines = [ln for ln in (draft or {}).get("lines", []) if ln["title"] != "سرویس فوری (Express)"]
    if not lines and not draft:
        lines = [{"kind": "labor", "title": "عیب‌یابی و اجرت تعمیر", "unit_price_toman": None, "quantity": 1}]
    move_labels = {m["to"]: m["label"] for m in data["moves"]}
    return _page(
        request,
        "console/repairs/ticket.html",
        t["code"],
        [{"label": "کارتابل", "href": "/repairs/board"}, {"label": t["code"]}],
        d=data,
        t=t,
        can=can,
        meta=meta,
        parts=parts,
        parts_map={str(x["id"]): {"price": x["price_toman"], "workshop": x["workshop"]} for x in parts},
        open_quote=open_quote,
        draft=draft,
        approved=approved,
        lines=lines,
        moves=data["moves"],
        move_labels=move_labels,
        can_quote_now=can["quote"]
        and t["status"] in ("inspection", "diagnosis", "awaiting_approval", "repairing", "waiting_parts"),
        can_work_now=can["work"]
        and t["status"] in ("inspection", "diagnosis", "repairing", "waiting_parts", "testing"),
        can_parts_now=can["work"] and t["status"] in ("repairing", "waiting_parts", "testing"),
    )


def _quote_body(p):
    rows = zip(
        p.getlist("line_kind"),
        p.getlist("line_title"),
        p.getlist("line_part"),
        p.getlist("line_qty"),
        p.getlist("line_price"),
        p.getlist("line_covered"),
        strict=False,
    )
    lines = []
    for kind, title, part, qty, price, covered in rows:
        if not (title.strip() or part):
            continue
        lines.append(
            {
                "kind": kind,
                "title": title.strip(),
                "part_id": _digits(part) if kind == "part" else "",
                "quantity": _digits(qty) or "1",
                "unit_price_toman": _digits(price),
                "covered": covered == "1",
            }
        )
    return {
        "lines": lines,
        "diagnosis": p.get("diagnosis", ""),
        "estimated_days": _digits(p.get("estimated_days")),
    }


def _ticket_post(request, pk):
    p = request.POST
    action = p.get("action", "")
    base = f"/repairs/tickets/{pk}"
    if action == "hide-file":
        client.call(request, "POST", f"/repairs/files/{_digits(p.get('file'))}/hide")
        messages.success(request, "فایل پنهان شد (حذف نمی‌شود).")
        return redirect_to_section(request, f"/repairs/{pk}", "files")
    if action not in DONE:
        raise Http404
    if action == "files":
        uploads = request.FILES.getlist("files")
        if not uploads:
            messages.error(request, "فایلی انتخاب نشده است.")
            return redirect_to_section(request, f"/repairs/{pk}", "files")
        client.call(
            request,
            "POST",
            f"{base}/files",
            files=[("files", (u.name, u, u.content_type)) for u in uploads],
            data={
                "kind": p.get("kind", ""),
                "caption": p.get("caption", ""),
                "internal": p.get("internal", ""),
            },
            timeout=UPLOAD_TIMEOUT,
        )
    else:
        if action == "quote":
            body = _quote_body(p)
        elif action == "intake":
            items = p.getlist("accessories") + [x.strip() for x in p.get("extra", "").split("،") if x.strip()]
            body = {"accessories": items, "condition_note": p.get("condition_note", "")}
        elif action in ("use-part", "return-part"):
            body = {
                "part_id": _digits(p.get("part_id")),
                "quantity": _digits(p.get("quantity")) or "1",
                "warehouse_id": _digits(p.get("warehouse_id")),
                "note": p.get("note", ""),
            }
        elif action == "work":
            body = {
                "kind": p.get("kind", "work"),
                "body": p.get("body", ""),
                "minutes": _digits(p.get("minutes")),
                "test_passed": p.get("test_passed", ""),
            }
        else:
            body = {k: v for k, v in p.items() if k not in ("csrfmiddlewaretoken", "action")}
        client.call(request, "POST", f"{base}/{action}", json=body)
    messages.success(request, DONE[action])
    if action == "send-quote" and p.get("and_next"):
        return redirect("/repairs/board")
    return redirect_to_section(request, f"/repairs/{pk}", ANCHORS.get(action, "top"))


# ── repair reviews (moderation lives in «نظرات مشتریان») ────────────────────────────────────────────


def repair_reviews_post(request):
    action = request.POST.get("action", "")
    review = _digits(request.POST.get("review"))
    if action not in ("publish", "reject", "reply"):
        raise Http404
    body = {"reason": request.POST.get("reason", ""), "reply": request.POST.get("reply", "")}
    client.call(request, "POST", f"/repairs/reviews/{review}/{action}", json=body)
    messages.success(
        request, {"publish": "نظر منتشر شد.", "reject": "نظر رد شد.", "reply": "پاسخ ثبت شد."}[action]
    )
    return redirect(
        request.headers.get("HX-Current-URL") or request.META.get("HTTP_REFERER") or "/reviews?kind=repairs"
    )
