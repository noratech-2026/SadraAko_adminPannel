"""«محتوا و کمپین ← مجله» (core proposal 013 D2–D7, D14): the posts board by status (or a list), the full-page
block editor (blocks, live preview in the site's own styles, autosave, SEO panel, pre-publish checklist,
cover, linked products, revisions) and categories / authors. The editor talks JSON to the small endpoints
below, which pass everything to the core `/content/*` API; the core validates, checks permissions and
keeps the revisions."""

import json

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.core_api import client
from apps.core_api.client import CoreError

from .views import core_view, page, redirect_to_section

TABS = [  # (href, icon, label, codes: shown when the user holds any)
    ("/marketing/journal", "edit", "مجله", ("content.blog.view",)),
    ("/marketing/journal/setup", "layers", "دسته‌ها و نویسندگان", ("content.blog.view",)),
    ("/marketing/coupons", "tag", "کدهای تخفیف", ("marketing.coupons.manage",)),
]
COLUMNS = (  # the board, left to right in reading order
    ("draft", "پیش‌نویس", "edit"),
    ("review", "در بازبینی", "eye"),
    ("scheduled", "زمان‌بندی‌شده", "clock"),
    ("published", "منتشرشده", "globe"),
)
TONES = {"draft": "", "review": "warning", "scheduled": "primary", "published": "success", "archived": "ink"}
BLOCKS = (  # (type, label, icon) for the editor's «+» menu
    ("p", "پاراگراف", "list"),
    ("h2", "تیتر", "flag"),
    ("h3", "زیرتیتر", "flag"),
    ("img", "تصویر", "image"),
    ("gallery", "گالری", "grid"),
    ("quote", "نقل‌قول", "message"),
    ("callout", "کادر نکته", "info"),
    ("list", "فهرست", "list"),
    ("table", "جدول", "layers"),
    ("video", "ویدیو", "video"),
    ("faq", "پرسش و پاسخ", "message"),
    ("product", "کارت محصول", "box"),
    ("cta", "دکمه‌ی اقدام", "target"),
)
ACTIONS = {
    "review": "برای بازبینی فرستاده شد.",
    "draft": "به پیش‌نویس برگشت.",
    "publish": "منتشر شد.",
    "schedule": "زمان انتشار ثبت شد.",
    "archive": "بایگانی شد؛ نشانی آن هنوز باز می‌شود.",
    "feature": "مطلب ویژه‌ی صفحه‌ی مجله شد.",
    "restore": "این نسخه برگردانده شد.",
}
SAVE_FIELDS = (
    "title",
    "excerpt",
    "slug",
    "category",
    "author",
    "body",
    "cover_alt",
    "seo_title",
    "seo_description",
    "canonical_url",
    "noindex",
    "tags",
    "devices",
    "parts",
    "courses",
)


def tabs_for(request):
    grants = (getattr(request, "staff", None) or {}).get("grants", {})
    path = request.path
    active = max((h for h, *_ in TABS if path == h or path.startswith(h + "/")), key=len, default="")
    if path.startswith("/marketing/journal/") and path != "/marketing/journal/setup":
        active = "/marketing/journal"
    return [
        {"href": h, "icon": i, "label": label, "active": h == active}
        for h, i, label, codes in TABS
        if any(code in grants for code in codes)
    ]


def _page(request, template, title, crumbs=(), **context):
    trail = [{"label": "محتوا و کمپین", "href": "/marketing"}, *crumbs]
    return page(request, template, "marketing", title, trail, tabs=tabs_for(request), **context)


@require_GET
def section_home(request):
    grants = (getattr(request, "staff", None) or {}).get("grants", {})
    first = next((h for h, _i, _l, codes in TABS if any(c in grants for c in codes)), "/marketing/journal")
    return redirect(first)


# ── board ─────────────────────────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("marketing")
def journal(request):
    if request.method == "POST":
        body = {k: request.POST.get(k, "") for k in ("title", "category", "author")}
        try:
            post = client.call(request, "POST", "/content/posts", json=body)["post"]
        except CoreError as error:
            if error.status != 422:
                raise
            new = {"values": body, "errors": error.details or {}, "error": error.message}
            return _board(request, new=new)
        messages.success(request, "مطلب ساخته شد؛ متن را بنویسید.")
        return redirect(f"/marketing/journal/{post['id']}")
    return _board(request)


def _board(request, new=None):
    f = {k: request.GET.get(k, "") for k in ("q", "category", "author", "view", "status")}
    data = client.get(request, "/content/posts", q=f["q"], category=f["category"], author=f["author"])
    items = data["items"]
    counts = {key: sum(1 for x in items if x["status"] == key) for key, *_ in (*COLUMNS, ("archived",))}
    columns = [
        {"key": key, "label": label, "icon": icon, "items": [x for x in items if x["status"] == key]}
        for key, label, icon in COLUMNS
    ]
    rows = [x for x in items if not f["status"] or x["status"] == f["status"]]
    return _page(
        request,
        "console/marketing/journal.html",
        "مجله",
        [{"label": "مجله"}],
        data=data,
        f=f,
        columns=columns,
        rows=rows,
        counts=counts,
        tones=TONES,
        views_week=sum(x["views_week"] for x in items),
        new=new,
        status=422 if new else 200,
    )


# ── editor ────────────────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("marketing")
def editor(request, pk):
    data = client.get(request, f"/content/posts/{pk}")
    boot = {
        "id": pk,
        "post": data["post"],
        "assets": data["assets"],
        "products": data["products"],
        "checklist": data["checklist"],
        "revisions": data["revisions"],
        "preview_url": data["preview_url"],
        "can": data["can"],
        "tones": data["tones"],
        "ctas": data["ctas"],
        "blocks": [{"t": t, "label": label} for t, label, _i in BLOCKS],
        "site": data["public_url"].rsplit("/blog/", 1)[0],
    }
    return page(
        request,
        "console/marketing/editor.html",
        "marketing",
        data["post"]["title"],
        [
            {"label": "محتوا و کمپین", "href": "/marketing"},
            {"label": "مجله", "href": "/marketing/journal"},
            {"label": data["post"]["title"]},
        ],
        d=data,
        boot=boot,
        blocks=BLOCKS,
        tone=TONES.get(data["post"]["status"], ""),
    )


def _json_error(error):
    return JsonResponse(
        {"error": error.message, "details": error.details or {}}, status=error.status if error.status else 400
    )


@require_POST
def save(request, pk):
    """The editor's save / autosave (JSON in, JSON out)."""
    try:
        sent = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"error": "داده‌ی نامعتبر."}, status=400)
    body = {k: sent[k] for k in SAVE_FIELDS if k in sent}
    body["autosave"] = bool(sent.get("autosave"))
    body["meaningful"] = bool(sent.get("meaningful"))
    try:
        data = client.call(request, "POST", f"/content/posts/{pk}", json=body)
    except client.NotAuthenticated:
        return JsonResponse({"error": "نشست شما تمام شده است؛ دوباره وارد شوید."}, status=401)
    except CoreError as error:
        return _json_error(error)
    post = data["post"]
    return JsonResponse(
        {
            "updated_at": post["updated_at"],
            "slug": post["slug"],
            "reading_minutes": post["reading_minutes"],
            "checklist": data["checklist"],
            "revisions": data["revisions"],
            "preview_url": data["preview_url"],
            "status": post["status"],
        }
    )


@require_POST
@core_view("marketing")
def action(request, pk, name):
    back = f"/marketing/journal/{pk}"
    if name == "delete":
        client.call(request, "POST", f"/content/posts/{pk}/delete")
        messages.success(request, "پیش‌نویس حذف شد.")
        return redirect("/marketing/journal")
    if name not in ACTIONS:
        return redirect(back)
    body = {}
    if name == "schedule":
        body["publish_at"] = request.POST.get("publish_at", "")
    if name == "restore":
        body["revision"] = request.POST.get("revision", "")
    client.call(request, "POST", f"/content/posts/{pk}/{name}", json=body)
    messages.success(request, ACTIONS[name])
    return redirect(back)


def _json_call(request, method, path, **kwargs):
    """A core call for the editor's fetch requests: the body as JSON, errors as {error, details}."""
    try:
        return JsonResponse(client.call(request, method, path, **kwargs) or {})
    except client.NotAuthenticated:
        return JsonResponse({"error": "نشست شما تمام شده است؛ دوباره وارد شوید."}, status=401)
    except CoreError as error:
        return _json_error(error)


@require_POST
def cover(request, pk):
    upload = request.FILES.get("file")
    if upload is None:
        return JsonResponse({"error": "تصویر را انتخاب کنید.", "details": {"file": "لازم است"}}, status=422)
    response = _json_call(
        request,
        "POST",
        f"/content/posts/{pk}/cover",
        data={"alt": request.POST.get("alt", "")},
        files=[("file", (upload.name, upload, upload.content_type))],
    )
    if response.status_code == 200:
        post = json.loads(response.content)["post"]
        return JsonResponse({"cover": post["cover"], "cover_alt": post["cover_alt"]})
    return response


@require_http_methods(["GET", "POST"])
def assets(request):
    """Media library for the editor: list (GET ?kind=&q=) or upload (POST multipart file + alt)."""
    if request.method == "GET":
        return _json_call(
            request, "GET", "/content/assets", params={k: request.GET.get(k, "") for k in ("kind", "q")}
        )
    upload = request.FILES.get("file")
    if upload is None:
        return JsonResponse({"error": "فایل را انتخاب کنید.", "details": {"file": "لازم است"}}, status=422)
    return _json_call(
        request,
        "POST",
        "/content/assets",
        data={"alt": request.POST.get("alt", "")},
        files=[("file", (upload.name, upload, upload.content_type))],
    )


@require_GET
def products(request):
    return _json_call(request, "GET", "/content/products", params={"q": request.GET.get("q", "")})


# ── categories and authors ────────────────────────────────────────────────────────────────────────────


@require_http_methods(["GET", "POST"])
@core_view("marketing")
def setup(request):
    if request.method == "POST":
        kind, pk = request.POST.get("kind"), request.POST.get("id", "")
        fields = (
            ("name", "slug", "intro", "seo_title", "seo_description")
            if kind == "category"
            else ("name", "slug", "title", "bio")
        )
        body = {k: request.POST.get(k, "") for k in fields}
        body["is_active"] = "1" if request.POST.get("is_active") else "0"
        path = "/content/categories" if kind == "category" else "/content/authors"
        if pk:
            path += f"/{pk}"
        photo = request.FILES.get("photo")
        if kind == "author" and photo:
            client.call(
                request, "POST", path, data=body, files=[("photo", (photo.name, photo, photo.content_type))]
            )
        else:
            client.call(request, "POST", path, json=body)
        messages.success(request, "ذخیره شد.")
        anchor = "categories" if kind == "category" else "authors"
        return redirect_to_section(request, "/marketing/journal/setup", anchor)
    data = client.get(request, "/content/meta")
    return _page(
        request,
        "console/marketing/journal_setup.html",
        "دسته‌ها و نویسندگان",
        [{"label": "مجله", "href": "/marketing/journal"}, {"label": "دسته‌ها و نویسندگان"}],
        data=data,
    )
