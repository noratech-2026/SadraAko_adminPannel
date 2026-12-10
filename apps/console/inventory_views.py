"""Back office «انبار» (core proposal 006): overview, parts, part editor, stock matrix with movement drawers,
ledger (کاردکس) with CSV, 3D-print queue, warehouses and categories. Every read and write goes to the core
`/inventory/*` API; the core checks the permission of each action."""

import csv
import json

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_http_methods

from apps.core_api import client
from apps.core_api.client import CoreError

from . import formatting
from .views import UPLOAD_TIMEOUT, core_view, page, redirect_to_section

TABS = [
    ("/inventory", "dashboard", "نمای کلی"),
    ("/inventory/parts", "part", "قطعات"),
    ("/inventory/stock", "box", "موجودی"),
    ("/inventory/ledger", "history", "کاردکس"),
    ("/inventory/print", "printer", "صف پرینت"),
    ("/inventory/warehouses", "settings", "انبارها و دسته‌ها"),
    ("/inventory/pricing", "tag", "قیمت‌گذاری"),  # hidden without catalog.pricing.view (_page)
    ("/reviews", "message", "نظرات"),
]
STOCK_ACTIONS = {
    "receive": "ورود کالا ثبت شد",
    "issue": "خروج / مصرف ثبت شد",
    "sell": "فروش حضوری ثبت شد",
    "scrap": "ضایعات ثبت شد",
    "return": "برگشتی ثبت شد",
    "transfer": "انتقال ثبت شد",
    "count": "شمارش ثبت شد",
}
PRINT_COLUMNS = [
    ("requested", "درخواست مشتری", "message"),
    ("quoted", "منتظر تأیید مشتری", "tag"),
    ("queued", "در صف", "clock"),
    ("printing", "در حال پرینت", "printer"),
    ("finishing", "پرداخت نهایی", "wrench"),
]


def _grants(request):
    return (getattr(request, "staff", None) or {}).get("grants", {})


def _page(request, template, title, crumbs=(), **context):
    tabs = [
        {
            "href": h,
            "icon": i,
            "label": label,
            "active": request.path == h or (h != "/inventory" and request.path.startswith(h + "/")),
        }
        for h, i, label in TABS
        if h != "/inventory/pricing" or "catalog.pricing.view" in _grants(request)
    ]
    trail = [{"label": "انبار", "href": "/inventory"}, *crumbs]
    return page(request, template, "inventory", title, trail, tabs=tabs, **context)


def _digits(value):
    return "".join(
        ch for ch in str(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit()
    )


def _back(request, fallback):
    return redirect(request.headers.get("HX-Current-URL") or request.META.get("HTTP_REFERER") or fallback)


# ── overview ─────────────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("inventory")
def overview(request):
    data = client.get(request, "/inventory/dashboard")
    return _page(request, "console/inventory/overview.html", "انبار و قطعات", data=data)


# ── parts ────────────────────────────────────────────────────────────────────────────────────────────

PART_FILTERS = ("q", "category", "type", "status", "published", "model", "archived")


@require_GET
@core_view("inventory")
def parts(request):
    f = {k: request.GET.get(k, "").strip() for k in PART_FILTERS}
    data = client.get(request, "/inventory/parts", **f)
    active = [w for w in data["warehouses"] if w["is_active"]]
    for x in data["items"]:
        x["cells"] = [
            {"name": w["name"], **(x["levels"].get(str(w["id"])) or {"on_hand": 0, "low": False})}
            for w in active
        ]
    counts = {
        "low": sum(1 for x in data["items"] if x["low"]),
        "out": sum(1 for x in data["items"] if x["total"] == 0 and x["supply_type"] == "stock"),
        "draft": sum(1 for x in data["items"] if not x["is_published"]),
    }
    return _page(request, "console/inventory/parts.html", "قطعات", data=data, f=f, counts=counts)


def _part_body(post):
    body = {
        k: post.get(k, "").strip()
        for k in (
            "name_fa",
            "name_en",
            "description",
            "material",
            "supply_type",
            "unit",
            "lifetime_unit",
            "category_id",
        )
    }
    for key in ("deposit_percent", "warranty_months", "lead_time_days", "lifetime_value"):
        body[key] = _digits(post.get(key))
    body["deposit_percent"] = body["deposit_percent"] or "0"
    body["warranty_months"] = body["warranty_months"] or "0"
    if body["supply_type"] != "custom":
        body["deposit_percent"] = "0"
    if not body["lifetime_value"]:
        body["lifetime_unit"] = ""
    return body


@require_http_methods(["GET", "POST"])
@core_view("inventory")
def part_new(request):
    values, errors = {"supply_type": request.GET.get("type", "stock"), "unit": "piece"}, {}
    if request.method == "POST":
        values = _part_body(request.POST) | {"sku": request.POST.get("sku", "").strip().upper()}
        try:
            created = client.call(request, "POST", "/inventory/parts", json=values)
            messages.success(request, "قطعه ساخته شد؛ حالا تصویر، سازگاری و موجودی را اضافه کنید.")
            return redirect(f"/inventory/parts/{created['id']}")
        except CoreError as error:
            if error.status not in (403, 409, 422):
                raise
            messages.error(request, error.message)
            errors = error.details or {}
    meta = client.get(request, "/inventory/meta")
    return _page(
        request,
        "console/inventory/part_new.html",
        "قطعه‌ی جدید",
        [{"label": "قطعات", "href": "/inventory/parts"}],
        meta=meta,
        values=values,
        errors=errors,
        status=422 if errors else 200,
    )


@require_http_methods(["GET", "POST"])
@core_view("inventory")
def part(request, pk):
    if request.method == "POST":
        return _part_post(request, pk)
    p = client.get(request, f"/inventory/parts/{pk}")
    fit_ids = {m["id"] for m in p["fits"]}
    brands = {}
    for m in p["models"]:
        brands.setdefault(m["brand__name"], []).append(
            m
            | {
                "checked": m["id"] in fit_ids,
                "note": next((x["note"] for x in p["fits"] if x["id"] == m["id"]), ""),
            }
        )
    return _page(
        request,
        "console/inventory/part.html",
        p["name_fa"],
        [{"label": "قطعات", "href": "/inventory/parts"}],
        p=p,
        brands=sorted(brands.items()),
        stock_json=_stock_json([{"part": p, "stock": p["stock"]}]),
        p_list=[{"id": p["id"], "sku": p["sku"], "name_fa": p["name_fa"]}],
    )


def _part_post(request, pk):
    section = request.POST.get("section", "")
    base = f"/inventory/parts/{pk}"
    if section == "details":
        client.call(request, "PATCH", base, json=_part_body(request.POST))
        messages.success(request, "مشخصات قطعه ذخیره شد.")
    elif section == "price":
        price = _digits(request.POST.get("price_toman"))
        client.call(request, "POST", f"{base}/price", json={"price_toman": price or None})
        messages.success(
            request, "قیمت ذخیره شد." if price else "قیمت برداشته شد؛ «استعلام قیمت» نمایش داده می‌شود."
        )
    elif section == "images":
        uploads = request.FILES.getlist("file")
        if not uploads:
            messages.error(request, "فایلی انتخاب نشده است.")
        else:
            client.call(
                request,
                "POST",
                f"{base}/images",
                files=[("files", (u.name, u, u.content_type)) for u in uploads],
                data={"alt": request.POST.get("alt", "")},
                timeout=UPLOAD_TIMEOUT,
            )
            messages.success(request, f"{formatting.fa(len(uploads))} تصویر اضافه شد.")
    elif section == "image_delete":
        client.call(request, "DELETE", f"/inventory/images/{_digits(request.POST.get('image'))}")
        messages.success(request, "تصویر حذف شد.")
    elif section == "image_main":
        ids = [int(x) for x in request.POST.getlist("order")]
        main = int(_digits(request.POST.get("image")) or 0)
        client.call(
            request, "POST", f"{base}/images-order", json={"ids": [main] + [i for i in ids if i != main]}
        )
        messages.success(request, "تصویر اصلی تغییر کرد.")
    elif section == "compat":
        chosen = request.POST.getlist("model")
        models = [{"id": int(m), "note": request.POST.get(f"note_{m}", "")} for m in chosen]
        client.call(request, "POST", f"{base}/compatibility", json={"models": models})
        messages.success(request, f"سازگاری ذخیره شد ({formatting.fa(len(models))} مدل).")
    elif section == "stock_settings":
        body = {"warehouse_id": request.POST.get("warehouse_id")}
        if "bin" in request.POST:
            body["bin"] = request.POST.get("bin", "")
        if "reorder_level" in request.POST:
            body["reorder_level"] = _digits(request.POST.get("reorder_level")) or "0"
            body["reorder_qty"] = _digits(request.POST.get("reorder_qty")) or "0"
        client.call(request, "POST", f"{base}/stock-settings", json=body)
        messages.success(request, "تنظیمات موجودی ذخیره شد.")
    elif section == "specs":
        labels, values = request.POST.getlist("spec_label"), request.POST.getlist("spec_value")
        rows = [{"label": lb, "value": v} for lb, v in zip(labels, values, strict=False)]
        client.call(request, "POST", f"{base}/specs", json={"specs": rows})
        messages.success(request, "مشخصات فنی ذخیره شد.")
    elif section in ("feature", "unfeature"):
        client.call(request, "POST", f"{base}/{section}")
        messages.success(
            request,
            "در «پیشنهاد ویژه»ی صفحه‌ی اصلی نمایش داده می‌شود."
            if section == "feature"
            else "از «پیشنهاد ویژه» برداشته شد.",
        )
    elif section in ("publish", "unpublish", "archive", "restore"):
        client.call(request, "POST", f"{base}/{section}")
        messages.success(
            request,
            {
                "publish": "قطعه در فروشگاه نمایش داده می‌شود.",
                "unpublish": "قطعه از فروشگاه برداشته شد.",
                "archive": "قطعه بایگانی شد.",
                "restore": "قطعه بازگردانی شد.",
            }[section],
        )
    elif section == "delete":
        client.call(request, "DELETE", base)
        messages.success(request, "قطعه حذف شد.")
        return redirect("/inventory/parts")
    else:
        raise Http404
    anchor = {
        "image_delete": "images",
        "image_main": "images",
        "stock_settings": "stock",
        "compat": "compat",
        "price": "details",
        "feature": "top",
        "unfeature": "top",
        "publish": "top",
        "unpublish": "top",
        "archive": "top",
        "restore": "top",
    }.get(section, section)
    return redirect_to_section(request, base, anchor)


# ── stock ────────────────────────────────────────────────────────────────────────────────────────────


def _stock_json(rows):
    """{part_id: {warehouse_id: on_hand}} for the drawers' «موجودی بعد از ثبت» preview."""
    out = {}
    for r in rows:
        part, stock = r["part"], r["stock"]
        out[str(part["id"])] = {str(s["id"]): s["on_hand"] for s in stock}
    return json.dumps(out)


@require_http_methods(["GET", "POST"])
@core_view("inventory")
def stock(request):
    if request.method == "POST":
        return _stock_post(request)
    f = {k: request.GET.get(k, "").strip() for k in ("q", "category", "status")}
    data = client.get(request, "/inventory/stock", **f)
    rows = [
        {
            "part": r["part"],
            "stock": [
                {"id": w["id"], "on_hand": r["levels"].get(str(w["id"]), {}).get("on_hand", 0)}
                for w in data["warehouses"]
            ],
        }
        for r in data["rows"]
    ]
    for r, view in zip(data["rows"], rows, strict=True):
        r["cells"] = [
            r["levels"].get(str(w["id"])) or {"on_hand": 0, "bin": "", "reorder_level": 0, "low": False}
            for w in data["warehouses"]
        ]
        view["part"] = r["part"]
    parts_list = [r["part"] for r in data["rows"]]
    return _page(
        request,
        "console/inventory/stock.html",
        "موجودی",
        data=data,
        f=f,
        parts_list=parts_list,
        stock_json=_stock_json(rows),
    )


def _stock_post(request):
    action = request.POST.get("action", "")
    if action not in STOCK_ACTIONS:
        raise Http404
    body = {
        k: request.POST.get(k, "").strip()
        for k in ("part_id", "warehouse_id", "from_id", "to_id", "reason", "reference", "supplier")
    }
    for key in ("quantity", "counted", "unit_cost_toman"):
        body[key] = _digits(request.POST.get(key)) or None
    result = client.call(request, "POST", f"/inventory/stock/{action}", json=body)
    if not result["changed"]:
        messages.info(request, "عدد شمارش‌شده با موجودی یکی است؛ اصلاحی لازم نبود.")
    else:
        messages.success(
            request,
            f"{STOCK_ACTIONS[action]} — موجودی جدید در {result['warehouse']}: "
            f"{formatting.fa(result['balance_after'])}",
        )
    return _back(request, "/inventory/stock")


# ── ledger ───────────────────────────────────────────────────────────────────────────────────────────

LEDGER_FILTERS = ("part", "warehouse", "kind", "from", "to", "before")


@require_GET
@core_view("inventory")
def ledger(request):
    f = {k: request.GET.get(k, "").strip() for k in LEDGER_FILTERS}
    if request.GET.get("format") == "csv":
        data = client.get(request, "/inventory/ledger", **(f | {"before": "", "limit": 2000}))
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="inventory-ledger.csv"'
        response.write("﻿")  # Excel opens UTF-8 Persian text correctly with a BOM
        writer = csv.writer(response)
        writer.writerow(
            [
                "تاریخ",
                "SKU",
                "قطعه",
                "انبار",
                "نوع",
                "تعداد",
                "موجودی بعد",
                "قیمت خرید",
                "تأمین‌کننده",
                "مرجع",
                "دلیل",
                "کاربر",
            ]
        )
        for m in data["items"]:
            writer.writerow(
                [
                    formatting.jdatetime(m["created_at"]),
                    m["part"]["sku"],
                    m["part"]["name_fa"],
                    m["warehouse"]["name"],
                    m["kind_label"],
                    m["quantity"],
                    m["balance_after"],
                    m["unit_cost_toman"] or "",
                    m["supplier"],
                    m["reference"],
                    m["reason"],
                    m["by"],
                ]
            )
        return response
    data = client.get(request, "/inventory/ledger", **f)
    query = "&".join(f"{k}={v}" for k, v in f.items() if v and k != "before")
    return _page(request, "console/inventory/ledger.html", "کاردکس", data=data, f=f, query=query)


# ── 3D print queue ───────────────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("inventory")
def print_queue(request):
    if request.method == "POST":
        return _print_post(request)
    closed = request.GET.get("closed") == "1"
    data = client.get(request, "/inventory/print-jobs", closed="1" if closed else "")
    columns = [
        {"key": k, "label": label, "icon": icon, "jobs": [j for j in data["items"] if j["status"] == k]}
        for k, label, icon in PRINT_COLUMNS
    ]
    return _page(
        request, "console/inventory/print.html", "صف پرینت سه‌بعدی", data=data, columns=columns, closed=closed
    )


def _print_post(request):
    action, job = request.POST.get("action", ""), _digits(request.POST.get("job"))
    if action == "new":
        client.call(
            request,
            "POST",
            "/inventory/print-jobs",
            json={
                "part_id": request.POST.get("part_id"),
                "quantity": _digits(request.POST.get("quantity")) or None,
                "warehouse_id": request.POST.get("warehouse_id"),
                "material": request.POST.get("material", ""),
                "staff_note": request.POST.get("staff_note", ""),
            },
        )
        messages.success(request, "کار پرینت به صف اضافه شد.")
    elif action == "quote":
        client.call(
            request,
            "POST",
            f"/inventory/print-jobs/{job}/quote",
            json={
                "price_toman": _digits(request.POST.get("price_toman")) or None,
                "eta_days": _digits(request.POST.get("eta_days")) or None,
            },
        )
        messages.success(request, "قیمت و زمان ساخت برای مشتری ثبت شد.")
    elif action == "move":
        client.call(
            request, "POST", f"/inventory/print-jobs/{job}/move", json={"status": request.POST.get("status")}
        )
        messages.success(request, "وضعیت کار پرینت به‌روز شد.")
    elif action == "finish":
        result = client.call(
            request,
            "POST",
            f"/inventory/print-jobs/{job}/finish",
            json={"warehouse_id": request.POST.get("warehouse_id") or None},
        )
        messages.success(
            request,
            "آماده شد"
            + (
                f" و به موجودی {result['warehouse']['name']} اضافه شد."
                if result["warehouse"] and not result["customer"]
                else "."
            ),
        )
    elif action == "cancel":
        client.call(
            request,
            "POST",
            f"/inventory/print-jobs/{job}/cancel",
            json={"reason": request.POST.get("reason", "")},
        )
        messages.success(request, "کار پرینت لغو شد.")
    else:
        raise Http404
    return _back(request, "/inventory/print")


# ── warehouses and categories ────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("inventory")
def warehouses(request):
    if request.method == "POST":
        action = request.POST.get("action")
        post = request.POST
        if action == "warehouse_new":
            client.call(
                request,
                "POST",
                "/inventory/warehouses",
                json={k: post.get(k, "") for k in ("code", "name", "kind", "address")},
            )
            messages.success(request, "انبار اضافه شد.")
        elif action == "warehouse_edit":
            client.call(
                request,
                "PATCH",
                f"/inventory/warehouses/{_digits(post.get('id'))}",
                json={
                    "name": post.get("name", ""),
                    "kind": post.get("kind", ""),
                    "address": post.get("address", ""),
                    "is_active": post.get("is_active") == "1",
                },
            )
            messages.success(request, "انبار ذخیره شد.")
        elif action == "category_new":
            client.call(
                request,
                "POST",
                "/inventory/categories",
                json={
                    "slug": post.get("slug", ""),
                    "name_fa": post.get("name_fa", ""),
                    "icon": post.get("icon", "part"),
                    "sort_order": _digits(post.get("sort_order")) or "0",
                },
            )
            messages.success(request, "دسته اضافه شد.")
        elif action == "category_edit":
            client.call(
                request,
                "PATCH",
                f"/inventory/categories/{_digits(post.get('id'))}",
                json={
                    "name_fa": post.get("name_fa", ""),
                    "icon": post.get("icon", "part"),
                    "sort_order": _digits(post.get("sort_order")) or "0",
                },
            )
            messages.success(request, "دسته ذخیره شد.")
        else:
            raise Http404
        return _back(request, "/inventory/warehouses")
    data = client.get(request, "/inventory/warehouses")
    meta = client.get(request, "/inventory/meta")
    return _page(request, "console/inventory/warehouses.html", "انبارها و دسته‌ها", data=data, meta=meta)


# ── customer reviews (006-A) ─────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("reviews")
def reviews(request):
    kind = (
        "repairs"
        if request.GET.get("kind") == "repairs" or request.POST.get("kind") == "repairs"
        else "parts"
    )
    if request.method == "POST" and kind == "repairs":
        from .repair_views import repair_reviews_post

        return repair_reviews_post(request)
    if request.method == "POST":
        action, review = request.POST.get("action", ""), _digits(request.POST.get("review"))
        if action not in ("publish", "reject", "reply"):
            raise Http404
        body = {"reason": request.POST.get("reason", ""), "reply": request.POST.get("reply", "")}
        client.call(request, "POST", f"/inventory/reviews/{review}/{action}", json=body)
        messages.success(
            request, {"publish": "نظر منتشر شد.", "reject": "نظر رد شد.", "reply": "پاسخ ثبت شد."}[action]
        )
        return _back(request, "/reviews")
    f = {k: request.GET.get(k, "").strip() for k in ("status", "rating", "q", "part")}
    f["status"] = f["status"] or "pending"
    if kind == "repairs":
        data = client.get(request, "/repairs/reviews", **{k: f[k] for k in ("status", "rating", "q")})
    else:
        data = client.get(request, "/inventory/reviews", **f)
    return page(
        request, "console/inventory/reviews.html", "reviews", "نظرات مشتریان", data=data, f=f, kind=kind
    )
