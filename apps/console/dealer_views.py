"""Back office «شبکه‌ی نمایندگی» (core proposal 020, phase 2): dealers with their contracts, promissory
notes and staff (HQ approves every member), the province board, shipments to dealers, sales pre-registered
by HQ with their label printed once (021), «ارسال شد», the handover stages, mismatch issues and the correction
queue. Every read and write goes to the core `/network/*` and `/devices/shipments|sales|sale-*`
API; the core checks the permission of each action. Private files open through short-lived signed links."""

from datetime import date

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from .views import _pagination, core_view, page

TABS = (
    "dealers",
    "contracts",
    "members",
    "shipments",
    "sales",
    "corrections",
    "issues",
    "activations",
    "reports",
    "alerts",
)
DEALER_FIELDS = (
    "kind",
    "name",
    "national_id",
    "registration_no",
    "father_name",
    "ceo_name",
    "ceo_title",
    "office_address",
    "workshop_address",
    "postal_code",
    "phone",
    "mobile",
    "email",
    "agency_id",
)
CONTRACT_FIELDS = (
    "number",
    "province",
    "starts_on",
    "ends_on",
    "membership_fee_toman",
    "arbiter",
    "required_sellers",
    "required_technicians",
)
FILTERS = ("q", "status", "dealer", "out_of_province", "undelivered", "ending", "kind", "month", "stage")
MEMBER_FIELDS = ("phone", "full_name", "role", "national_code")
FIELD_LABELS = {
    "buyer_name": "نام خریدار",
    "buyer_first_name": "نام خریدار",
    "buyer_last_name": "نام خانوادگی خریدار",
    "model_id": "مدل (شناسه)",
    "serial": "سریال",
    "imed_uid": "شناسه‌ی IMED",
    "buyer_national_code": "کد ملی خریدار",
    "buyer_phone": "موبایل خریدار",
    "buyer_clinic": "کلینیک",
    "buyer_province": "استان خریدار",
    "sold_on": "تاریخ فروش",
    "seller_id": "کارشناس فروش (شناسه)",
}


def _write(request, method, path, ok, **kwargs):
    """Call the core; on 403/409/422 show the message and return its field errors (None on success)."""
    try:
        client.call(request, method, path, **kwargs)
    except CoreError as error:
        if error.status not in (403, 409, 422):
            raise
        messages.error(request, error.message)
        return error.details or {"_": True}
    messages.success(request, ok)
    return None


def _pick(request, fields):
    return {k: request.POST.get(k, "").strip() for k in fields}


def _total_pages(data):
    return max(1, -(-data["total"] // data["page_size"]))


def _shared_action(request, action):
    """Actions available from several pages. Returns (handled, errors)."""
    pk = request.POST.get("id", "")
    if action == "approve_member":
        return True, _write(request, "POST", f"/network/members/{pk}/approve", "عضو تأیید شد.")
    if action == "end_member":
        body = {"reason": request.POST.get("reason", "")}
        return True, _write(
            request, "POST", f"/network/members/{pk}/end", "همکاری عضو پایان یافت.", json=body
        )
    if action == "ship_unit":  # 021 D3: the dealer's 3 days start, its sales manager gets the SMS
        unit_id = request.POST.get("unit_id", "")
        return True, _write(
            request, "POST", f"/devices/units/{unit_id}/ship", "«ارسال شد» ثبت و پیامک نمایندگی فرستاده شد."
        )
    if action == "decide_report":
        code = request.POST.get("code", "")
        body = {"decision": request.POST.get("decision", ""), "note": request.POST.get("note", "")}
        return True, _write(request, "POST", f"/devices/reports/{code}/decide", "تصمیم ثبت شد.", json=body)
    if action == "decide":
        body = {"approve": request.POST.get("approve") == "1", "note": request.POST.get("note", "")}
        ok = "اصلاح تأیید شد و ردیف فروش تازه ساخته شد." if body["approve"] else "درخواست اصلاح رد شد."
        return True, _write(request, "POST", f"/devices/sale-corrections/{pk}/decide", ok, json=body)
    return False, None


@require_http_methods(["GET", "POST"])
@core_view("dealers")
def dealers(request):
    tab = request.GET.get("tab", "dealers")
    if tab not in TABS:
        raise Http404
    values, errors = {}, {}
    if request.method == "POST":
        action = request.POST.get("action", "")
        handled, errors = _shared_action(request, action)
        if not handled:
            if action == "create_dealer":
                values = _pick(request, DEALER_FIELDS)
                try:
                    dealer = client.call(request, "POST", "/network/dealers", json=values)
                except CoreError as error:
                    if error.status not in (403, 409, 422):
                        raise
                    messages.error(request, error.message)
                    errors = error.details or {}
                else:
                    messages.success(
                        request, f"نمایندگی {dealer['code']} ثبت شد. حالا قرارداد آن را وارد کنید."
                    )
                    return redirect(f"/dealers/{dealer['code']}")
            elif action == "ship":
                values = _pick(request, ("dealer", "label_numbers", "direction", "note"))
                body = {**values, "label_numbers": values["label_numbers"].replace("،", "\n").split()}
                errors = _write(request, "POST", "/devices/shipments", "محموله ثبت شد.", json=body)
            else:
                raise Http404
        if not errors:
            return redirect(request.get_full_path())
    f = {k: request.GET.get(k, "").strip() for k in FILTERS}
    p = request.GET.get("page")
    if tab == "dealers":
        data = client.get(request, "/network/dealers", page=p, q=f["q"])
    elif tab == "contracts":
        data = client.get(request, "/network/contracts", page=p, status=f["status"], ending=f["ending"])
    elif tab == "members":
        data = client.get(request, "/network/members", page=p, pending="1")
    elif tab == "shipments":
        data = client.get(request, "/devices/shipments", page=p, dealer=f["dealer"], status=f["status"])
    elif tab == "sales":
        data = client.get(
            request,
            "/devices/sales",
            page=p,
            q=f["q"],
            dealer=f["dealer"],
            out_of_province=f["out_of_province"],
            undelivered=f["undelivered"],
            stage=f["stage"],
        )
    elif tab == "corrections":
        data = client.get(request, "/devices/sale-corrections", page=p, status=f["status"] or "pending")
    elif tab == "issues":  # 021
        data = client.get(request, "/devices/issues", page=p, status=f["status"] or "open")
    elif tab == "activations":  # phase 3
        data = client.get(
            request, "/devices/activations", page=p, q=f["q"], dealer=f["dealer"], month=f["month"]
        )
    elif tab == "reports":
        data = client.get(request, "/devices/reports", page=p, status=f["status"] or "open", kind=f["kind"])
    else:
        data = client.get(request, "/devices/alerts")
    return page(
        request,
        "console/dealers.html",
        "dealers",
        "شبکه‌ی نمایندگی",
        tab=tab,
        data=data,
        can=data.get("can", {}),
        f=f,
        values=values,
        errors=errors or {},
        field_labels=FIELD_LABELS,
        pagination=_pagination(data["page"], _total_pages(data)),
    )


@require_http_methods(["GET", "POST"])
@core_view("dealers")
def dealer_detail(request, code):
    values, errors = {}, {}
    if request.method == "POST":
        action = request.POST.get("action", "")
        handled, errors = _shared_action(request, action)
        if handled:
            pass
        elif action == "update_dealer":
            values = _pick(request, DEALER_FIELDS)
            errors = _write(
                request, "PUT", f"/network/dealers/{code}", "مشخصات نمایندگی ذخیره شد.", json=values
            )
        elif action == "create_contract":
            values = _pick(request, CONTRACT_FIELDS)
            data = {**values, "dealer": code}
            for flag in ("covers_sales", "covers_service"):
                data[flag] = "true" if request.POST.get(flag) else "false"
            upload = request.FILES.get("signed_file")
            files = [("signed_file", (upload.name, upload, upload.content_type))] if upload else None
            errors = _write(
                request,
                "POST",
                "/network/contracts",
                "قرارداد به‌صورت پیش‌نویس ثبت شد.",
                data=data,
                files=files,
            )
        elif action == "contract_status":
            number = request.POST.get("number", "")
            body = {"status": request.POST.get("status", ""), "reason": request.POST.get("reason", "")}
            errors = _write(
                request, "POST", f"/network/contracts/{number}/status", "وضعیت قرارداد تغییر کرد.", json=body
            )
        elif action == "add_note":
            number = request.POST.get("number", "")
            body = _pick(request, ("note_number", "amount_toman"))
            errors = _write(request, "POST", f"/network/contracts/{number}/notes", "سفته ثبت شد.", json=body)
        elif action == "note_status":
            body = {"status": request.POST.get("status", "")}
            errors = _write(
                request,
                "POST",
                f"/network/notes/{request.POST.get('id')}/status",
                "وضعیت سفته ثبت شد.",
                json=body,
            )
        elif action == "add_member":
            values = _pick(request, MEMBER_FIELDS)
            body = {**values, "dealer": code}
            errors = _write(
                request, "POST", "/network/members", "عضو ثبت شد و منتظر تأیید ستاد است.", json=body
            )
        else:
            raise Http404
        if not errors:
            return redirect(f"/dealers/{code}")
    dealer = client.get(request, f"/network/dealers/{code}")
    crumbs = [{"label": "شبکه‌ی نمایندگی", "href": "/dealers"}]
    return page(
        request,
        "console/dealer_detail.html",
        "dealers",
        dealer["name"],
        crumbs,
        dealer=dealer,
        can=dealer["can"],
        values=values,
        errors=errors or {},
    )


@require_http_methods(["GET", "POST"])
@core_view("dealers")
def shipment_detail(request, code):
    if request.method == "POST":
        body = {"label_number": request.POST.get("label_number", "")}
        _write(request, "POST", f"/devices/shipments/{code}/receive", "دریافت دستگاه ثبت شد.", json=body)
        return redirect(f"/dealers/shipments/{code}")
    shipment = client.get(request, f"/devices/shipments/{code}")
    crumbs = [{"label": "شبکه‌ی نمایندگی", "href": "/dealers?tab=shipments"}]
    return page(
        request, "console/dealer_shipment.html", "dealers", f"محموله {code}", crumbs, shipment=shipment
    )


@require_http_methods(["GET", "POST"])
@core_view("dealers")
def sale_detail(request, code):
    if request.method == "POST":
        _shared_action(request, request.POST.get("action", ""))
        return redirect(f"/dealers/sales/{code}")
    sale = client.get(request, f"/devices/sales/{code}")
    crumbs = [{"label": "شبکه‌ی نمایندگی", "href": "/dealers?tab=sales"}]
    return page(
        request,
        "console/dealer_sale.html",
        "dealers",
        f"فروش {code}",
        crumbs,
        sale=sale,
        can=sale["can"],
        field_labels=FIELD_LABELS,
    )


@require_http_methods(["GET", "POST"])
@core_view("dealers")
def report_detail(request, code):
    """Phase 3: one counterfeit / loss report with its photo, the label's recent scans and HQ's decision."""
    if request.method == "POST":
        _shared_action(request, request.POST.get("action", ""))
        return redirect(f"/dealers/reports/{code}")
    report = client.get(request, f"/devices/reports/{code}")
    crumbs = [{"label": "شبکه‌ی نمایندگی", "href": "/dealers?tab=reports"}]
    return page(
        request, "console/dealer_report.html", "dealers", f"گزارش {code}", crumbs, r=report, can=report["can"]
    )


SALE_FIELDS = (
    "buyer_first_name",
    "buyer_last_name",
    "buyer_national_code",
    "buyer_phone",
    "buyer_clinic",
    "buyer_province",
    "model_id",
    "serial",
    "imed_uid",
    "sold_on",
)


@require_http_methods(["GET", "POST"])
@core_view("dealers")
def sale_new(request):
    """021 D1: HQ records buyer + device + dealer and its sales manager; the core makes the label in the same
    call and returns it once, so the print page is rendered straight from that response."""
    values, errors = {}, {}
    if request.method == "POST":
        values = _pick(request, SALE_FIELDS)
        # one select «dealer|seller id» (empty = HQ direct sale): the seller always belongs to its dealer
        values["seller"] = request.POST.get("seller", "").strip()
        values["dealer"], _, values["seller_id"] = values["seller"].partition("|")
        data = {k: v for k, v in values.items() if v and k != "seller"}
        upload = request.FILES.get("invoice_file")
        files = [("invoice_file", (upload.name, upload, upload.content_type))] if upload else None
        try:
            made = client.call(request, "POST", "/devices/sales", data=data, files=files)
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
        else:
            response = render(
                request,
                "console/label_print.html",
                {"items": [made["label"]], "sale": made["sale"], "back": "/dealers?tab=sales&stage=ready"},
            )
            response["Cache-Control"] = "no-store"  # the QR token is shown once (020)
            return response
    options = client.get(request, "/devices/sales/options")
    crumbs = [{"label": "شبکه‌ی نمایندگی", "href": "/dealers?tab=sales"}]
    return page(
        request,
        "console/dealer_sale_new.html",
        "dealers",
        "ثبت فروش و ساخت برچسب",
        crumbs,
        o=options,
        can=options.get("can", {}),
        values=values,
        errors=errors,
        today=date.today().isoformat(),
    )


CHANGE_FIELDS = (
    "buyer_first_name",
    "buyer_last_name",
    "buyer_national_code",
    "buyer_phone",
    "buyer_clinic",
    "buyer_province",
    "model_id",
    "serial",
    "imed_uid",
)


@require_http_methods(["GET", "POST"])
@core_view("dealers")
def issue_detail(request, code):
    """021: one «نگرفتم» / «مغایرت دارد» answer and HQ's resolution (corrected, relabelled or rejected)."""
    errors = {}
    if request.method == "POST":
        changes = {k: request.POST.get(f"c_{k}", "").strip() for k in CHANGE_FIELDS}
        body = {
            "resolution": request.POST.get("resolution", ""),
            "note": request.POST.get("note", ""),
            "changes": {k: v for k, v in changes.items() if v},
        }
        try:
            done = client.call(request, "POST", f"/devices/issues/{code}/resolve", json=body)
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {"_": True}
        else:
            if done.get("label"):  # a fresh label: printed now or never
                response = render(
                    request,
                    "console/label_print.html",
                    {"items": [done["label"]], "issue": done["issue"], "back": f"/dealers/issues/{code}"},
                )
                response["Cache-Control"] = "no-store"
                return response
            messages.success(request, "پرونده بسته شد و دستگاه به مرحله‌ی خودش برگشت.")
            return redirect(f"/dealers/issues/{code}")
    issue = client.get(request, f"/devices/issues/{code}")
    crumbs = [{"label": "شبکه‌ی نمایندگی", "href": "/dealers?tab=issues"}]
    return page(
        request,
        "console/dealer_issue.html",
        "dealers",
        f"مغایرت {code}",
        crumbs,
        i=issue,
        can=issue["can"],
        errors=errors,
        field_labels=FIELD_LABELS,
    )
