"""«مالی و حسابداری» (core proposal 009 D15): dashboard, invoices (list, editor, page, print), receipts and
cheques, the Moadian queue, gateway reconciliation, day close, reports and Excel exports, settings. The core
checks a `finance.*` code on every call; the buttons here only follow what the core says the user can do."""

import json

from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from .views import core_view, page

TABS = [
    ("/finance", "dashboard", "نمای کلی"),
    ("/finance/invoices", "invoice", "صورتحساب‌ها"),
    ("/finance/receipts", "wallet", "دریافت‌ها"),
    ("/finance/cheques", "calendar", "چک‌ها"),
    ("/finance/moadian", "shield", "سامانه‌ی مودیان"),
    ("/finance/reconcile", "swap", "تطبیق درگاه"),
    ("/finance/days", "clock", "روزبسته"),
    ("/finance/reports", "chart", "گزارش‌ها و خروجی"),
    ("/finance/settings", "settings", "تنظیمات"),
]
LINE_FIELDS = (
    "kind",
    "description",
    "quantity",
    "unit_price",
    "discount",
    "tax_category",
    "part_id",
    "device_model_id",
)
IDENTITY_FIELDS = ("kind", "name", "national_id", "economic_no", "postal_code", "address")
INVOICE_FILTERS = ("q", "status", "subject", "type", "moadian", "paid", "start", "end", "page")


def _digits(value):
    return "".join(
        ch for ch in str(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit()
    )


def _page(request, template, title, crumbs=(), **context):
    path = request.path
    tabs = [
        {
            "href": h,
            "icon": i,
            "label": label,
            "active": path == h or (h != "/finance" and path.startswith(h + "/")),
        }
        for h, i, label in TABS
    ]
    trail = [{"label": "مالی و حسابداری", "href": "/finance"}, *crumbs]
    return page(request, template, "finance", title, trail, tabs=tabs, **context)


def _post(request, method, path, body, ok, back):
    """One write; 409 / 422 come back as a toast (and the form keeps its values through `errors`)."""
    try:
        result = client.call(request, method, path, json=body)
    except CoreError as error:
        if error.status not in (409, 422):
            raise
        messages.error(request, error.message)
        return None, redirect(back), error
    messages.success(request, ok)
    return result, None, None


# ── dashboard ───────────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("finance")
def overview(request):
    data = client.get(request, "/finance/dashboard")
    return _page(request, "console/finance/overview.html", "مالی و حسابداری", data=data)


# ── invoices ────────────────────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("finance")
def invoices(request):
    if request.method == "POST":  # «صدور فاکتور» for an order / repair from before 009
        body = {
            "order_id": request.POST.get("order_id") or None,
            "ticket_id": request.POST.get("ticket_id") or None,
        }
        result, back, _ = _post(
            request,
            "POST",
            "/finance/uninvoiced",
            body,
            "صورتحساب صادر شد.",
            "/finance/invoices?tab=uninvoiced",
        )
        return back or redirect(f"/finance/invoices/{result['id']}")
    tab = request.GET.get("tab", "")
    f = {k: request.GET.get(k, "").strip() for k in INVOICE_FILTERS}
    data = client.get(request, "/finance/invoices", **f)
    missing = client.get(request, "/finance/uninvoiced") if tab == "uninvoiced" else None
    return _page(
        request,
        "console/finance/invoices.html",
        "صورتحساب‌ها",
        [{"label": "صورتحساب‌ها"}],
        data=data,
        missing=missing,
        f=f,
        tab=tab,
        query="&".join(f"{k}={v}" for k, v in f.items() if v and k != "page"),
    )


def _editor_body(request):
    lines = []
    cols = {k: request.POST.getlist(f"line_{k}") for k in LINE_FIELDS}
    for i in range(len(cols["description"])):
        row = {k: (cols[k][i] if i < len(cols[k]) else "") for k in LINE_FIELDS}
        if not (
            row["description"].strip()
            or row["part_id"]
            or row["device_model_id"]
            or _digits(row["unit_price"])
        ):
            continue  # an empty row the user did not fill
        row["unit_price"] = _digits(row["unit_price"]) or "0"
        row["discount"] = _digits(row["discount"]) or "0"
        row["quantity"] = row["quantity"].translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٫", "0123456789.")) or "1"
        lines.append(row)
    identity = {k: request.POST.get(f"buyer_{k}", "").strip() for k in IDENTITY_FIELDS}
    if request.POST.get("official") != "1":
        identity = None
    return {
        "customer_id": request.POST.get("customer_id") or None,
        "device_id": request.POST.get("device_id") or None,
        "note": request.POST.get("note", ""),
        "identity": identity,
        "lines": lines,
    }


@require_http_methods(["GET", "POST"])
@core_view("finance")
def editor(request, pk=None):
    settings_data = client.get(request, "/finance/settings")
    errors, values = {}, None
    if request.method == "POST":
        body = _editor_body(request)
        try:
            if pk:
                client.call(request, "POST", f"/finance/invoices/{pk}", json=body)
                target = pk
            else:
                target = client.call(request, "POST", "/finance/invoices", json=body)["id"]
        except CoreError as error:
            if error.status not in (409, 422):
                raise
            messages.error(request, error.message)
            errors, values = error.details, body | {"customer_label": request.POST.get("customer_label", "")}
        else:
            if request.POST.get("then") == "issue":
                try:
                    issued = client.call(request, "POST", f"/finance/invoices/{target}/issue")
                    messages.success(request, f"صورتحساب {issued['number']} صادر شد و به صف مودیان رفت.")
                except CoreError as error:
                    if error.status not in (409, 422):
                        raise
                    messages.error(request, error.message)
            else:
                messages.success(request, "پیش‌نویس ذخیره شد.")
            return redirect(f"/finance/invoices/{target}")
    data = client.get(request, f"/finance/invoices/{pk}") if pk else None
    if data and data["status"] != "draft":
        messages.error(request, "صورتحساب صادرشده ویرایش نمی‌شود؛ صورتحساب اصلاحی صادر کنید.")
        return redirect(f"/finance/invoices/{pk}")
    if values is None and data:
        buyer = data["buyer"]
        values = {
            "customer_id": data["customer"]["id"],
            "customer_label": data["customer"]["name"],
            "device_id": (data["device"] or {}).get("id"),
            "note": data["note"],
            "identity": {k: buyer[k] for k in IDENTITY_FIELDS} if data["type"] == 1 else None,
            "lines": data["lines"],
        }
    title = "پیش‌نویس صورتحساب" if pk else "صورتحساب تازه"
    if data and data["subject"] != "original":
        title = f"پیش‌نویس {data['subject_label']} برای {data['corrects']['number']}"
    return _page(
        request,
        "console/finance/editor.html",
        title,
        [{"label": "صورتحساب‌ها", "href": "/finance/invoices"}, {"label": title}],
        data=data,
        values=values or {"lines": [{}]},
        errors=errors,
        settings=settings_data,
        rates=json.dumps({c["key"]: c["rate"] for c in settings_data["categories"]}),
    )


@require_GET
@core_view("finance")
def lookup(request):
    params = {k: request.GET.get(k, "") for k in ("q", "kind", "customer")}
    return JsonResponse(client.get(request, "/finance/lookup", **params))


INVOICE_ACTIONS = {
    "issue": "صورتحساب صادر شد و به صف مودیان رفت.",
    "delete": "پیش‌نویس حذف شد.",
    "correct": "پیش‌نویس اصلاحی ساخته شد؛ تغییرات را وارد و صادر کنید.",
    "cancel": "صورتحساب ابطالی صادر شد.",
    "resend": "دوباره به مودیان فرستاده شد.",
}


@require_http_methods(["GET", "POST"])
@core_view("finance")
def invoice(request, pk):
    back = f"/finance/invoices/{pk}"
    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "receipt":
            body = {
                "invoice_id": pk,
                "method": request.POST.get("method", ""),
                "amount": _digits(request.POST.get("amount")),
                "reference": request.POST.get("reference", ""),
                "received_on": request.POST.get("received_on") or None,
                "note": request.POST.get("note", ""),
            }
            if body["method"] == "cheque":
                body["cheque"] = {
                    k: request.POST.get(f"cheque_{k}", "")
                    for k in ("sayad_id", "bank", "branch", "holder_name", "due_on")
                }
            _, redirect_to, _ = _post(request, "POST", "/finance/receipts", body, "دریافت ثبت شد.", back)
            return redirect_to or redirect(back + "#receipts")
        if action == "cancel_receipt":
            rid = request.POST.get("receipt")
            _, redirect_to, _ = _post(
                request,
                "POST",
                f"/finance/receipts/{rid}/cancel",
                {"reason": request.POST.get("reason", "")},
                "دریافت باطل شد.",
                back,
            )
            return redirect_to or redirect(back + "#receipts")
        if action not in INVOICE_ACTIONS:
            return redirect(back)
        result, redirect_to, _ = _post(
            request,
            "POST",
            f"/finance/invoices/{pk}/{action}",
            {"reason": request.POST.get("reason", "")},
            INVOICE_ACTIONS[action],
            back,
        )
        if redirect_to:
            return redirect_to
        if action == "delete":
            return redirect("/finance/invoices")
        if action in ("correct", "cancel"):
            return redirect(f"/finance/invoices/{result['id']}" + ("/edit" if action == "correct" else ""))
        return redirect(back)
    data = client.get(request, f"/finance/invoices/{pk}")
    title = data["number"] or "پیش‌نویس صورتحساب"
    return _page(
        request,
        "console/finance/invoice.html",
        title,
        [{"label": "صورتحساب‌ها", "href": "/finance/invoices"}, {"label": title}],
        inv=data,
        methods=[("cash", "نقدی"), ("pos", "کارت‌خوان"), ("transfer", "کارت‌به‌کارت / واریز"), ("cheque", "چک")],
    )


@require_GET
@core_view("finance")
def invoice_print(request, pk):
    from django.shortcuts import render

    data = client.get(request, f"/finance/invoices/{pk}")
    return render(request, "console/finance/print.html", {"inv": data})


# ── receipts and cheques ────────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("finance")
def receipts(request):
    if request.method == "POST":  # 015 D17: a clinic's transfer or cheque for a course purchase (SA-A-…)
        p = request.POST
        body = {
            "purchase_code": p.get("purchase_code", "").strip(),
            "method": p.get("method", "transfer"),
            "amount": "".join(
                c
                for c in p.get("amount", "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
                if c.isdigit()
            ),
            "reference": p.get("reference", ""),
            "note": p.get("note", ""),
        }
        _, back, _ = _post(
            request,
            "POST",
            "/finance/receipts",
            body,
            "دریافت ثبت شد و صندلی‌های دوره فعال شد.",
            "/finance/receipts",
        )
        return back or redirect("/finance/receipts")
    f = {k: request.GET.get(k, "").strip() for k in ("q", "method", "start", "end")}
    data = client.get(request, "/finance/receipts", **f)
    total = sum(r["amount"] for r in data["items"] if r["status"] == "valid")
    return _page(
        request,
        "console/finance/receipts.html",
        "دریافت‌ها",
        [{"label": "دریافت‌ها"}],
        data=data,
        f=f,
        total=total,
    )


@require_http_methods(["GET", "POST"])
@core_view("finance")
def cheques(request):
    if request.method == "POST":
        pk = request.POST.get("cheque")
        body = {"status": request.POST.get("status", ""), "note": request.POST.get("note", "")}
        _, redirect_to, _ = _post(
            request, "POST", f"/finance/cheques/{pk}/status", body, "وضعیت چک ثبت شد.", "/finance/cheques"
        )
        return redirect_to or redirect(request.headers.get("HX-Current-URL") or "/finance/cheques")
    status = request.GET.get("status", "")
    data = client.get(request, "/finance/cheques", status=status)
    columns = []
    for s in data["statuses"]:
        rows = [c for c in data["items"] if c["status"] == s["key"]]
        columns.append({**s, "items": rows, "sum": sum(c["amount"] for c in rows)})
    return _page(
        request,
        "console/finance/cheques.html",
        "چک‌های دریافتی",
        [{"label": "چک‌ها"}],
        data=data,
        columns=columns,
        current=status,
    )


# ── Moadian, reconciliation, day close ──────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("finance")
def moadian(request):
    if request.method == "POST":
        pk = request.POST.get("invoice")
        _, redirect_to, _ = _post(
            request, "POST", f"/finance/invoices/{pk}/resend", {}, "دوباره فرستاده شد.", "/finance/moadian"
        )
        return redirect_to or redirect("/finance/moadian")
    data = client.get(request, "/finance/moadian")
    state = request.GET.get("state", "")
    items = [i for i in data["items"] if not state or (i["moadian"] or {}).get("state", "queued") == state]
    return _page(
        request,
        "console/finance/moadian.html",
        "سامانه‌ی مودیان",
        [{"label": "مودیان"}],
        data=data,
        items=items,
        state=state,
    )


@require_http_methods(["GET", "POST"])
@core_view("finance")
def reconcile(request):
    if request.method == "POST":
        if request.POST.get("action") == "ignore":
            _, redirect_to, _ = _post(
                request,
                "POST",
                f"/finance/reconcile/{request.POST.get('row')}/ignore",
                {"note": request.POST.get("note", "")},
                "ردیف کنار گذاشته شد.",
                "/finance/reconcile",
            )
            return redirect_to or redirect("/finance/reconcile")
        upload = request.FILES.get("file")
        if upload is None:
            messages.error(request, "فایل تسویه را انتخاب کنید.")
            return redirect("/finance/reconcile")
        try:
            summary = client.call(
                request,
                "POST",
                "/finance/reconcile",
                files={"file": (upload.name, upload, upload.content_type)},
                data={"unit": request.POST.get("unit", "rial")},
            )
            messages.success(
                request,
                f"{summary['rows']} ردیف خوانده شد: {summary['matched']} تطبیق، "
                f"{summary['unmatched']} بدون تطبیق.",
            )
        except CoreError as error:
            if error.status not in (409, 422):
                raise
            messages.error(request, error.message)
        return redirect("/finance/reconcile")
    data = client.get(request, "/finance/reconcile")
    return _page(
        request, "console/finance/reconcile.html", "تطبیق درگاه", [{"label": "تطبیق درگاه"}], data=data
    )


@require_http_methods(["GET", "POST"])
@core_view("finance")
def days(request):
    if request.method == "POST":
        counted = {
            m: _digits(request.POST.get(f"counted_{m}"))
            for m in ("cash", "pos", "transfer", "cheque", "gateway", "credit")
        }
        body = {
            "day": request.POST.get("day"),
            "counted": {k: v for k, v in counted.items() if v != ""},
            "note": request.POST.get("note", ""),
        }
        _, redirect_to, _ = _post(
            request,
            "POST",
            "/finance/days",
            body,
            "روز بسته شد؛ دریافت تازه با این تاریخ پذیرفته نمی‌شود.",
            "/finance/days",
        )
        return redirect_to or redirect("/finance/days")
    data = client.get(request, "/finance/days")
    return _page(request, "console/finance/days.html", "روزبسته", [{"label": "روزبسته"}], data=data)


# ── reports, exports, settings ──────────────────────────────────────────────────────────────────────


@require_GET
@core_view("finance")
def reports(request):
    year, _, q = request.GET.get("period", "").partition("-")
    data = client.get(request, "/finance/reports", year=_digits(year), q=_digits(q))
    return _page(
        request,
        "console/finance/reports.html",
        "گزارش‌ها و خروجی حسابداری",
        [{"label": "گزارش‌ها"}],
        data=data,
        f=request.GET,
    )


@require_GET
@core_view("finance")
def export(request):
    params = {k: request.GET.get(k, "") for k in ("kind", "start", "end", "year", "q")}
    params["file"] = request.GET.get("file", "xlsx")
    content, kind, disposition = client.download(request, "/finance/export", **params)
    response = HttpResponse(content, content_type=kind)
    response["Content-Disposition"] = disposition
    return response


@require_http_methods(["GET", "POST"])
@core_view("finance")
def settings_page(request):
    if request.method == "POST":
        what = request.POST.get("what", "")
        body = {"what": what}
        if what == "accounts":
            body["codes"] = {
                k.removeprefix("code_"): v for k, v in request.POST.items() if k.startswith("code_")
            }
        elif what == "rate":
            body |= {
                "key": request.POST.get("key"),
                "percent": request.POST.get("percent", ""),
                "valid_from": request.POST.get("valid_from"),
                "note": request.POST.get("note", ""),
            }
        elif what == "category":
            body |= {k: request.POST.get(k, "") for k in ("key", "name", "goods_id", "unit_label")} | {
                "is_active": request.POST.get("is_active") == "1"
            }
        elif what == "assign":
            body |= {k: request.POST.get(k) or None for k in ("part_category_id", "device_category_id")} | {
                "key": request.POST.get("key", "")
            }
        elif what == "goods":
            body |= {k: request.POST.get(k) or None for k in ("part_id", "model_id")} | {
                "goods_id": request.POST.get("goods_id", "")
            }
        _, redirect_to, _ = _post(
            request, "POST", "/finance/settings", body, "تنظیمات ذخیره شد.", "/finance/settings"
        )
        return redirect_to or redirect(f"/finance/settings#{what}")
    data = client.get(request, "/finance/settings")
    return _page(
        request, "console/finance/settings.html", "تنظیمات مالی و مالیاتی", [{"label": "تنظیمات"}], data=data
    )
