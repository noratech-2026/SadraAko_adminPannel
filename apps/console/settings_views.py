"""«سیستم ← تنظیمات» and «سیستم ← صف رویدادها» (core proposal 014 D1–D7, D6). The core decides who sees
and changes each group (owner code or settings.view / settings.update) and asks for a confirmation on
sensitive or large changes: that answer (409 with `details.confirm`) re-renders the card with a confirm box
instead of a toast, keeping what the user typed."""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from .views import _pagination, _query, core_view, page, redirect_to_section

SHIPPING = (("courier", "پیک"), ("tipax", "تیپاکس"), ("post", "پست"))
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٬,", "0123456789  ")


def _number(value):
    return "".join(str(value or "").translate(DIGITS).split())


def _value(post, kind):
    if kind == "shipping":
        return {
            m: {
                "fee": _number(post.get(f"fee_{m}")),
                "days": _number(post.get(f"days_{m}")),
                "free_over": _number(post.get(f"free_{m}")),
            }
            for m, _ in SHIPPING
        }
    if kind in ("toman", "percent", "minutes", "hours", "days", "count"):
        return _number(post.get("value"))
    return post.get("value", "").strip()


def _settings_page(request, group="", pending=None):
    data = client.get(request, "/settings")
    groups = data["groups"]
    current = next((g for g in groups if g["key"] == group), groups[0])
    return page(
        request,
        "console/settings/settings.html",
        "settings",
        "تنظیمات",
        [{"label": "تنظیمات"}, {"label": current["label"]}],
        data=data,
        group=current,
        pending=pending or {},
        shipping=SHIPPING,
    )


@require_http_methods(["GET", "POST"])
@core_view("settings")
def settings_page(request):
    group = request.GET.get("group", "") or request.POST.get("group", "")
    if request.method == "GET":
        return _settings_page(request, group)
    action, key = request.POST.get("action", "save"), request.POST.get("key", "")
    back = f"/settings?group={group}" if group else "/settings"
    try:
        if action == "save":
            body = {
                "value": _value(request.POST, request.POST.get("kind", "")),
                "effective_from": request.POST.get("effective_from", "")
                if request.POST.get("when") == "later"
                else "",
                "reason": request.POST.get("reason", ""),
                "confirm": request.POST.get("confirm", ""),
            }
            client.call(request, "POST", f"/settings/{key}", json=body)
            scheduled = request.POST.get("when") == "later"
            messages.success(
                request, "تغییر زمان‌بندی شد." if scheduled else "ذخیره شد؛ از همین حالا اعمال می‌شود."
            )
        elif action == "default":
            client.call(
                request, "POST", f"/settings/{key}/default", json={"reason": request.POST.get("reason", "")}
            )
            messages.success(request, "به مقدار پیش‌فرض برگشت.")
        elif action == "cancel":
            client.call(request, "POST", f"/settings/versions/{request.POST.get('version')}/cancel")
            messages.success(request, "تغییر زمان‌بندی‌شده لغو شد.")
        elif action == "revert":
            client.call(
                request,
                "POST",
                f"/settings/versions/{request.POST.get('version')}/revert",
                json={"reason": request.POST.get("reason", "")},
            )
            messages.success(request, "مقدار این نسخه دوباره اعمال شد.")
    except CoreError as error:
        if action != "save" or error.status not in (409, 422):
            raise
        pending = {
            "key": key,
            "post": request.POST,
            "notes": error.details.get("confirm", []),
            "message": error.message,
            "errors": {k: v for k, v in error.details.items() if k != "confirm"},
        }
        return _settings_page(request, group, pending)
    return redirect_to_section(request, back, f"s-{key.replace('.', '-')}" if key else "settings")


@require_GET
@core_view("settings")
def setting_history(request, key):
    data = client.get(request, f"/settings/{key}")
    return render(
        request, "console/settings/_history_drawer.html", {"h": data, "group": request.GET.get("group", "")}
    )


# ── outbox (D6) ──────────────────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("events")
def events(request):
    if request.method == "POST":
        pk, action = request.POST.get("id"), request.POST.get("action")
        if action in ("retry", "cancel"):
            client.call(
                request, "POST", f"/outbox/{pk}/{action}", json={"reason": request.POST.get("reason", "")}
            )
            messages.success(
                request, "دوباره در صف ارسال قرار گرفت." if action == "retry" else "رویداد لغو شد."
            )
        return redirect(request.headers.get("HX-Current-URL") or "/events")
    params = {k: request.GET.get(k, "") for k in ("status", "topic", "q", "page")}
    data = client.get(request, "/outbox", **{k: v for k, v in params.items() if v})
    return page(
        request,
        "console/settings/events.html",
        "events",
        "صف رویدادها",
        [{"label": "صف رویدادها"}],
        data=data,
        f=params,
        pagination=_pagination(data["page"], max(1, -(-data["total"] // data["page_size"]))),
        query=_query(request, exclude=("page",)),
    )


@require_GET
@core_view("events")
def event_detail(request, pk):
    return render(request, "console/settings/_event_drawer.html", {"e": client.get(request, f"/outbox/{pk}")})
