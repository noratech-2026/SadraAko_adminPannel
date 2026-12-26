"""Back office «برچسب اصالت» (core proposal 020, phase 1): issue label batches and print them once (QR label +
activation card), register devices with their label, IMED UID and serial, void or replace labels, and see a
device's scan history. Every read and write goes to the core `/devices/label-*` and `/devices/units` API;
the core checks the permission of each action and never sends a token or activation code twice."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from .views import _pagination, core_view, page

UNIT_FILTERS = ("q", "status")
ACTIONS = {"issue", "register", "void", "printed", "reprint"}


def _write_error(request, error):
    if error.status not in (403, 409, 422):
        raise error
    messages.error(request, error.message)
    return error.details or {}


@require_http_methods(["GET", "POST"])
@core_view("labels")
def labels(request):
    values, errors = {}, {}
    if request.method == "POST":
        action = request.POST.get("action")
        if action not in ACTIONS:
            raise Http404
        if action in ("reprint", "printed"):
            body = {
                "action": action,
                "numbers": request.POST.getlist("number"),
                "reason": request.POST.get("reason", ""),
            }
            try:
                result = client.call(request, "POST", "/devices/labels/print", json=body)
            except CoreError as error:
                errors = _write_error(request, error)
            else:
                if action == "printed":
                    messages.success(request, "چاپ موفق ثبت شد.")
                    return redirect("/labels")
                response = render(
                    request, "console/label_print.html", {"items": [result["item"]], "reprint": True}
                )
                response["Cache-Control"] = "no-store"
                return response
        elif action == "issue":
            body = {
                "quantity": request.POST.get("quantity", "").strip(),
                "note": request.POST.get("note", "").strip(),
            }
            try:
                issued = client.call(request, "POST", "/devices/label-batches", json=body)
            except CoreError as error:
                errors = _write_error(request, error)
            else:
                response = render(
                    request, "console/label_print.html", {"batch": issued["batch"], "items": issued["items"]}
                )
                response["Cache-Control"] = "no-store"  # activation codes: never kept by the browser
                return response
        elif action == "register":
            values = {
                k: request.POST.get(k, "").strip() for k in ("label_number", "model_id", "serial", "imed_uid")
            }
            try:
                unit = client.call(request, "POST", "/devices/units", json=values)
            except CoreError as error:
                errors = _write_error(request, error)
            else:
                messages.success(request, f"دستگاه با برچسب {unit['label']} ثبت شد.")
                return redirect(f"/labels/units/{unit['id']}")
        else:
            number = request.POST.get("number", "").strip()
            try:
                client.call(
                    request,
                    "POST",
                    f"/devices/labels/{number}/void",
                    json={"reason": request.POST.get("reason", "")},
                )
            except CoreError as error:
                errors = _write_error(request, error)
            else:
                messages.success(request, f"برچسب {number} باطل شد.")
                return redirect("/labels")
    f = {k: request.GET.get(k, "").strip() for k in UNIT_FILTERS}
    units = client.get(request, "/devices/units", page=request.GET.get("page"), **f)
    batches = client.get(request, "/devices/label-batches", page_size=10)
    pages = max(1, -(-units["total"] // units["page_size"]))
    return page(
        request,
        "console/labels.html",
        "labels",
        "برچسب اصالت",
        units=units,
        batches=batches,
        can=units["can"],
        f=f,
        filtered=any(f.values()),
        values=values,
        errors=errors,
        pagination=_pagination(units["page"], pages),
    )


@require_http_methods(["GET", "POST"])
@core_view("labels")
def unit_detail(request, pk):
    if request.method == "POST":
        body = {
            "new_label_number": request.POST.get("new_label_number", ""),
            "reason": request.POST.get("reason", ""),
        }
        try:
            client.call(request, "POST", f"/devices/units/{pk}/replace-label", json=body)
        except CoreError as error:
            _write_error(request, error)
        else:
            messages.success(request, "برچسب دستگاه تعویض شد و برچسب قبلی باطل شد.")
        return redirect(f"/labels/units/{pk}")
    unit = client.get(request, f"/devices/units/{pk}")
    crumbs = [{"label": "برچسب اصالت", "href": "/labels"}]
    return page(request, "console/label_unit.html", "labels", unit["model"]["name"], crumbs, unit=unit)
