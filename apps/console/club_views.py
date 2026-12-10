"""«باشگاه مشتریان» (core proposal 010 D12): overview, members, a member's ledger with manual correction,
tiers and the rewards catalog. The core checks `marketing.club.view / manage / adjust` on every call; the
tabs and buttons here only follow what the core says the user can do."""

from django.contrib import messages
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from .views import core_view, page

TABS = [
    ("/club", "dashboard", "نمای کلی"),
    ("/club/members", "users", "اعضا"),
    ("/club/rewards", "gift", "جایزه‌ها"),
    ("/club/tiers", "star", "سطح‌ها"),
]
REWARD_FIELDS = (
    "title",
    "description",
    "points_cost",
    "kind",
    "percent",
    "amount_toman",
    "min_subtotal_toman",
    "valid_days",
    "min_tier",
    "stock",
    "sort_order",
)
MONEY_FIELDS = ("amount_toman", "min_subtotal_toman", "points_cost", "valid_days", "stock", "sort_order")


def _digits(value):
    return "".join(
        ch for ch in str(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit()
    )


def _page(request, template, title, crumbs=(), **context):
    tabs = [
        {
            "href": h,
            "icon": i,
            "label": label,
            "active": request.path == h
            or (h == "/club/members" and request.path.startswith("/club/members/")),
        }
        for h, i, label in TABS
    ]
    trail = [{"label": "باشگاه مشتریان", "href": "/club"}, *crumbs]
    return page(request, template, "club", title, trail, tabs=tabs, **context)


@require_GET
@core_view("club")
def overview(request):
    data = client.get(request, "/club/overview")
    return _page(request, "console/club/overview.html", "باشگاه مشتریان", data=data)


@require_GET
@core_view("club")
def members(request):
    q, tier = request.GET.get("q", "").strip(), request.GET.get("tier", "")
    data = client.get(request, "/club/members", q=q, tier=tier)
    return _page(
        request, "console/club/members.html", "اعضای باشگاه", [{"label": "اعضا"}], data=data, q=q, tier=tier
    )


@require_http_methods(["GET", "POST"])
@core_view("club")
def member(request, pk):
    if request.method == "POST":
        points = request.POST.get("points", "").strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
        sign = -1 if request.POST.get("direction") == "minus" else 1
        try:
            amount = sign * int(_digits(points) or 0)
            client.call(
                request,
                "POST",
                f"/club/members/{pk}/adjust",
                json={"points": amount, "note": request.POST.get("note", "")},
            )
            messages.success(request, "امتیاز اصلاح شد و مشتری در پنل خود می‌بیند.")
        except CoreError as error:
            if error.status not in (409, 422):
                raise
            messages.error(request, error.message)
        return redirect(f"/club/members/{pk}")
    data = client.get(request, f"/club/members/{pk}")
    return _page(
        request,
        "console/club/member.html",
        data["customer"]["name"],
        [{"label": "اعضا", "href": "/club/members"}, {"label": data["customer"]["name"]}],
        data=data,
    )


@require_http_methods(["GET", "POST"])
@core_view("club")
def tiers(request):
    errors, edit = {}, ""
    if request.method == "POST":
        key = request.POST.get("key", "")
        body = {
            "name": request.POST.get("name", ""),
            "min_points": _digits(request.POST.get("min_points")) or "0",
            "multiplier": request.POST.get("multiplier", "1").translate(
                str.maketrans("۰۱۲۳۴۵۶۷۸۹٫", "0123456789.")
            ),
            "free_shipping_over_toman": _digits(request.POST.get("free_shipping_over_toman")) or None,
            "perks": request.POST.get("perks", ""),
        }
        try:
            client.call(request, "POST", f"/club/tiers/{key}", json=body)
            messages.success(request, "سطح ذخیره شد؛ از همین حالا برای همه‌ی مشتریان اعمال می‌شود.")
            return redirect("/club/tiers")
        except CoreError as error:
            if error.status not in (409, 422):
                raise
            messages.error(request, error.message)
            errors, edit = error.details or {}, key
    data = client.get(request, "/club/tiers")
    return _page(
        request,
        "console/club/tiers.html",
        "سطح‌های باشگاه",
        [{"label": "سطح‌ها"}],
        data=data,
        errors=errors,
        edit=edit,
        status=422 if errors else 200,
    )


@require_http_methods(["GET", "POST"])
@core_view("club")
def rewards(request):
    values, errors = {}, {}
    if request.method == "POST":
        p = request.POST
        values = {k: p.get(k, "").strip() for k in REWARD_FIELDS}
        body = dict(values)
        for key in MONEY_FIELDS:
            body[key] = _digits(body[key])
        body["is_active"] = p.get("is_active") == "1"
        pk = _digits(p.get("id"))
        try:
            client.call(request, "POST", f"/club/rewards/{pk}" if pk else "/club/rewards", json=body)
            messages.success(
                request, "جایزه ذخیره شد." if pk else "جایزه ساخته شد و در پنل مشتریان دیده می‌شود."
            )
            return redirect("/club/rewards")
        except CoreError as error:
            if error.status not in (409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
            values["id"] = pk
    data = client.get(request, "/club/rewards")
    return _page(
        request,
        "console/club/rewards.html",
        "جایزه‌های باشگاه",
        [{"label": "جایزه‌ها"}],
        data=data,
        values=values or {"kind": "amount", "valid_days": "30", "is_active": "1"},
        errors=errors,
        status=422 if errors else 200,
    )
