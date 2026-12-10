"""«دوره‌ها و آموزش» (core proposal 015 D13, D14): overview, courses (details, prices, syllabus, handouts, FAQ,
quiz bank), cohorts (class days, roster, attendance sheet, scores, grades, certificates, seats), enrollments,
SpotPlayer licenses, certificates, instructors and graduate reviews. The core checks every code and the
instructor's «کلاس‌های خودم» scope; buttons here only follow what the core says the user can do."""

import json

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.core_api import client
from apps.core_api.client import CoreError

from . import formatting
from .views import core_view, page, redirect_to_section

UPLOAD_TIMEOUT = 120
TABS = [
    ("/training", "dashboard", "نمای کلی", "all_cohorts"),
    ("/training/courses", "academy", "دوره‌ها", "view"),
    ("/training/cohorts", "calendar", "کلاس‌ها", None),
    ("/training/enrollments", "users", "ثبت‌نام‌ها", "all_cohorts"),
    ("/training/licenses", "key", "لایسنس‌ها", "all_cohorts"),
    ("/training/certificates", "certificate", "مدرک‌ها", "all_cohorts"),
    ("/training/instructors", "team", "مدرس‌ها", "all_cohorts"),
    ("/training/reviews", "message", "نظر هنرجویان", "reviews"),
]
COURSE_FIELDS = (
    "title",
    "slug",
    "level",
    "summary",
    "description",
    "audience",
    "hours",
    "instructor_id",
    "prerequisite_id",
    "price_in_person_toman",
    "price_live_toman",
    "price_recorded_toman",
    "recorded_early_price_toman",
    "recorded_early_until",
    "spotplayer_course_id",
    "license_device_limit",
    "group_min_seats",
    "group_discount_percent",
    "deposit_percent",
    "instalments_min_toman",
    "pass_attendance_percent",
    "pass_exam_score",
    "quiz_questions",
    "quiz_minutes",
    "quiz_pass_percent",
    "sort_order",
)
NUMBER_FIELDS = {
    "hours",
    "price_in_person_toman",
    "price_live_toman",
    "price_recorded_toman",
    "recorded_early_price_toman",
    "license_device_limit",
    "group_min_seats",
    "group_discount_percent",
    "deposit_percent",
    "instalments_min_toman",
    "pass_attendance_percent",
    "pass_exam_score",
    "quiz_questions",
    "quiz_minutes",
    "quiz_pass_percent",
    "sort_order",
    "capacity",
    "price_toman",
    "early_price_toman",
}
LICENSE_STATUSES = [
    ("", "همه"),
    ("pending", "در حال صدور"),
    ("failed", "خطا"),
    ("active", "فعال"),
    ("paused", "متوقف"),
    ("revoked", "باطل"),
]
WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]
MARKS = [("present", "حاضر"), ("late", "تأخیر"), ("excused", "موجه"), ("absent", "غایب")]


def _digits(value):
    return "".join(
        ch for ch in str(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit()
    )


def _clean(post, fields):
    out = {}
    for name in fields:
        value = post.get(name, "")
        value = value.strip() if isinstance(value, str) else value
        out[name] = (_digits(value) or None) if name in NUMBER_FIELDS else value
    return out


def _can(request):
    """What the user may do in this section (from the core's own answer, cached on the request)."""
    if not hasattr(request, "_training_can"):
        try:
            request._training_can = client.get(request, "/academy/cohorts")["can"]
        except CoreError:
            request._training_can = {}
    return request._training_can


def _page(request, template, title, crumbs=(), *, can=None, **context):
    can = can if can is not None else _can(request)
    tabs = [
        {
            "href": h,
            "icon": i,
            "label": label,
            "active": request.path == h or (h != "/training" and request.path.startswith(h + "/")),
        }
        for h, i, label, need in TABS
        if need is None or can.get(need)
    ]
    trail = [{"label": "دوره‌ها و آموزش", "href": "/training"}, *crumbs]
    return page(request, template, "training", title, trail, tabs=tabs, can=can, **context)


def _write(request, method, path, ok, *, json_body=None, **kwargs):
    """A write that may fail with a message the user should read (409 / 422) → toast; True when saved."""
    try:
        result = client.call(request, method, path, json=json_body, **kwargs)
    except CoreError as error:
        if error.status not in (403, 409, 422):
            raise
        messages.error(request, error.message)
        return None
    if ok:
        messages.success(request, ok)
    return result if result is not None else True


def _back(request, fallback):
    target = request.POST.get("back", "")
    return redirect(target if target.startswith("/training") else fallback)


# ── overview ─────────────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("training")
def overview(request):
    can = _can(request)
    if not can.get("all_cohorts"):  # an instructor: straight to their own classes (D13)
        return redirect("/training/cohorts")
    data = client.get(request, "/academy/overview")
    return _page(request, "console/training/overview.html", "دوره‌ها و آموزش", can=data["can"], data=data)


# ── courses ──────────────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("training")
def courses(request):
    f = {k: request.GET.get(k, "").strip() for k in ("q", "status")}
    data = client.get(request, "/academy/courses", **f)
    return _page(
        request,
        "console/training/courses.html",
        "دوره‌ها",
        [{"label": "دوره‌ها"}],
        can=data["can"],
        data=data,
        f=f,
    )


def _course_body(post):
    body = _clean(post, COURSE_FIELDS)
    body["topics"] = [t for t in post.get("topics", "").splitlines() if t.strip()]
    body["outcomes"] = [t for t in post.get("outcomes", "").splitlines() if t.strip()]
    body["bundle_with_device"] = post.get("bundle_with_device") == "1"
    return body


@require_http_methods(["GET", "POST"])
@core_view("training")
def course_new(request):
    values, errors = (
        {
            "level": "intro",
            "license_device_limit": 1,
            "quiz_questions": 10,
            "quiz_minutes": 20,
            "quiz_pass_percent": 70,
            "pass_attendance_percent": 80,
            "pass_exam_score": 70,
        },
        {},
    )
    if request.method == "POST":
        body = _course_body(request.POST)
        try:
            created = client.call(request, "POST", "/academy/courses", json=body)
            messages.success(request, "دوره ساخته شد؛ فصل‌ها و درس‌ها را اضافه کنید و سپس منتشر کنید.")
            return redirect(f"/training/courses/{created['id']}")
        except CoreError as error:
            if error.status not in (409, 422):
                raise
            messages.error(request, error.message)
            values, errors = (
                body
                | {"topics": request.POST.get("topics", ""), "outcomes": request.POST.get("outcomes", "")},
                error.details or {},
            )
    meta = client.get(request, "/academy/courses")
    instructors = client.get(request, "/academy/instructors")["items"]
    return _page(
        request,
        "console/training/course_form.html",
        "دوره‌ی تازه",
        [{"label": "دوره‌ها", "href": "/training/courses"}, {"label": "دوره‌ی تازه"}],
        can=meta["can"],
        v=values,
        errors=errors,
        levels=meta["levels"],
        instructors=instructors,
        courses=meta["items"],
        status=422 if errors else 200,
    )


@require_http_methods(["GET", "POST"])
@core_view("training")
def course(request, pk):
    if request.method == "POST":
        return _course_post(request, pk)
    data = client.get(request, f"/academy/courses/{pk}")
    c = data["course"]
    return _page(
        request,
        "console/training/course.html",
        c["title"],
        [{"label": "دوره‌ها", "href": "/training/courses"}, {"label": c["title"]}],
        can=data["can"],
        data=data,
        c=c,
        v=c | {"topics": "\n".join(c["topics"]), "outcomes": "\n".join(c["outcomes"])},
        errors={},
        weekdays=list(enumerate(WEEKDAYS)),
    )


def _course_post(request, pk):
    p = request.POST
    action = p.get("action", "")
    base = f"/training/courses/{pk}"
    if action == "details":
        _write(request, "PATCH", f"/academy/courses/{pk}", "مشخصات دوره ذخیره شد.", json_body=_course_body(p))
        return redirect_to_section(request, base, "details")
    if action == "publish":
        _write(
            request,
            "POST",
            f"/academy/courses/{pk}/publish",
            "وضعیت انتشار تغییر کرد.",
            json_body={"published": p.get("published") == "1"},
        )
        return redirect(base)
    if action == "delete":
        if _write(request, "DELETE", f"/academy/courses/{pk}", "دوره حذف شد."):
            return redirect("/training/courses")
        return redirect(base)
    if action == "cover" and request.FILES.get("file"):
        up = request.FILES["file"]
        _write(
            request,
            "POST",
            f"/academy/courses/{pk}/cover",
            "تصویر دوره ذخیره شد.",
            files={"file": (up.name, up, up.content_type)},
            timeout=UPLOAD_TIMEOUT,
        )
        return redirect_to_section(request, base, "details")
    if action == "section":
        sid = _digits(p.get("section"))
        if sid:
            _write(
                request,
                "PATCH",
                f"/academy/sections/{sid}",
                "فصل ذخیره شد.",
                json_body={"title": p.get("title", "")},
            )
        else:
            _write(
                request,
                "POST",
                f"/academy/courses/{pk}/sections",
                "فصل اضافه شد.",
                json_body={"title": p.get("title", "")},
            )
        return redirect_to_section(request, base, "syllabus")
    if action == "section-delete":
        _write(request, "DELETE", f"/academy/sections/{_digits(p.get('section'))}", "فصل حذف شد.")
        return redirect_to_section(request, base, "syllabus")
    if action == "lesson":
        body = {
            "title": p.get("title", ""),
            "minutes": _digits(p.get("minutes")),
            "is_free_preview": p.get("is_free_preview") == "1",
        }
        lid = _digits(p.get("lesson"))
        if lid:
            _write(request, "PATCH", f"/academy/lessons/{lid}", "درس ذخیره شد.", json_body=body)
        else:
            _write(
                request,
                "POST",
                f"/academy/sections/{_digits(p.get('section'))}/lessons",
                "درس اضافه شد.",
                json_body=body,
            )
        return redirect_to_section(request, base, "syllabus")
    if action == "lesson-delete":
        _write(request, "DELETE", f"/academy/lessons/{_digits(p.get('lesson'))}", "درس حذف شد.")
        return redirect_to_section(request, base, "syllabus")
    if action == "preview" and request.FILES.get("file"):
        up = request.FILES["file"]
        _write(
            request,
            "POST",
            f"/academy/lessons/{_digits(p.get('lesson'))}/preview",
            "ویدیوی پیش‌نمایش ذخیره شد.",
            files={"file": (up.name, up, up.content_type)},
            timeout=UPLOAD_TIMEOUT,
        )
        return redirect_to_section(request, base, "syllabus")
    if action == "move":  # one lesson up / down inside its section, or a section up / down
        data = client.get(request, f"/academy/courses/{pk}")
        layout = [
            {"section": sec["id"], "lessons": [x["id"] for x in sec["lessons"]]} for sec in data["sections"]
        ]
        step = -1 if p.get("dir") == "up" else 1
        lid, sid = int(_digits(p.get("lesson")) or 0), int(_digits(p.get("section")) or 0)
        for row in layout:
            items = row["lessons"]
            if lid in items:
                i = items.index(lid)
                if 0 <= i + step < len(items):
                    items[i], items[i + step] = items[i + step], items[i]
        if sid:
            ids = [row["section"] for row in layout]
            i = ids.index(sid) if sid in ids else -1
            if i >= 0 and 0 <= i + step < len(layout):
                layout[i], layout[i + step] = layout[i + step], layout[i]
        _write(request, "PUT", f"/academy/courses/{pk}/order", None, json_body={"layout": layout})
        return redirect_to_section(request, base, "syllabus")
    if action == "order":
        try:
            layout = json.loads(p.get("layout", "[]"))
        except ValueError:
            layout = []
        _write(
            request,
            "PUT",
            f"/academy/courses/{pk}/order",
            "ترتیب درس‌ها ذخیره شد.",
            json_body={"layout": layout},
        )
        return redirect_to_section(request, base, "syllabus")
    if action == "material":
        added = 0
        for up in request.FILES.getlist("file"):
            if _write(
                request,
                "POST",
                f"/academy/courses/{pk}/materials",
                None,
                files={"file": (up.name, up, up.content_type)},
                data={
                    "title": p.get("title", "") if len(request.FILES.getlist("file")) == 1 else "",
                    "section_id": p.get("section_id", ""),
                    "format": p.get("format", ""),
                },
                timeout=UPLOAD_TIMEOUT,
            ):
                added += 1
        if added:
            messages.success(
                request, f"{formatting.fa(added)} فایل اضافه شد؛ فقط هنرجویان ثبت‌نام‌شده می‌بینند."
            )
        return redirect_to_section(request, base, "materials")
    if action == "material-delete":
        _write(request, "DELETE", f"/academy/materials/{_digits(p.get('material'))}", "فایل حذف شد.")
        return redirect_to_section(request, base, "materials")
    if action == "faq":
        fid = _digits(p.get("faq"))
        body = {"question": p.get("question", ""), "answer": p.get("answer", "")}
        _write(
            request,
            "PATCH" if fid else "POST",
            f"/academy/faqs/{fid}" if fid else f"/academy/courses/{pk}/faqs",
            "پرسش ذخیره شد.",
            json_body=body,
        )
        return redirect_to_section(request, base, "faq")
    if action == "faq-delete":
        _write(request, "DELETE", f"/academy/faqs/{_digits(p.get('faq'))}", "پرسش حذف شد.")
        return redirect_to_section(request, base, "faq")
    if action == "cohort":
        body = _clean(
            p,
            (
                "format",
                "starts_on",
                "ends_on",
                "location",
                "meeting_url",
                "capacity",
                "price_toman",
                "early_price_toman",
                "early_until",
                "schedule_label",
                "instructor_id",
            ),
        )
        created = _write(request, "POST", f"/academy/courses/{pk}/cohorts", None, json_body=body)
        if created:
            messages.success(request, "کلاس ساخته شد (پیش‌نویس). جلسه‌ها را بسازید و ثبت‌نام را باز کنید.")
            return redirect(f"/training/cohorts/{created['id']}")
        return redirect_to_section(request, base, "cohorts")
    raise Http404


@require_http_methods(["GET", "POST"])
@core_view("training")
def quiz(request, pk):
    if request.method == "POST":
        p = request.POST
        qid = _digits(p.get("question"))
        if p.get("action") == "delete":
            _write(request, "DELETE", f"/academy/questions/{qid}", "سؤال حذف شد.")
        else:
            body = {
                "text": p.get("text", ""),
                "options": [p.get(f"option_{i}", "") for i in range(4)],
                "correct_index": p.get("correct_index", ""),
                "is_active": p.get("is_active", "1") == "1",
            }
            _write(
                request,
                "PATCH" if qid else "POST",
                f"/academy/questions/{qid}" if qid else f"/academy/courses/{pk}/questions",
                "سؤال ذخیره شد.",
                json_body=body,
            )
        return redirect(f"/training/courses/{pk}/quiz")
    data = client.get(request, f"/academy/courses/{pk}")
    letters = ["الف", "ب", "ج", "د"]
    questions = client.get(request, f"/academy/courses/{pk}/questions")["items"]
    for q in questions:
        q["rows"] = list(zip(letters, q["options"], strict=False))
    c = data["course"]
    return _page(
        request,
        "console/training/quiz.html",
        f"بانک سؤال — {c['title']}",
        [
            {"label": "دوره‌ها", "href": "/training/courses"},
            {"label": c["title"], "href": f"/training/courses/{pk}"},
            {"label": "بانک سؤال"},
        ],
        can=data["can"],
        c=c,
        questions=questions,
        blank={"rows": [(letter, "") for letter in letters]},
    )


# ── cohorts ──────────────────────────────────────────────────────────────────────────────────────────


@require_GET
@core_view("training")
def cohorts(request):
    f = {k: request.GET.get(k, "").strip() for k in ("status", "course", "format")}
    data = client.get(request, "/academy/cohorts", **f)
    return _page(
        request,
        "console/training/cohorts.html",
        "کلاس‌ها",
        [{"label": "کلاس‌ها"}],
        can=data["can"],
        data=data,
        f=f,
    )


@require_http_methods(["GET", "POST"])
@core_view("training")
def cohort(request, pk):
    if request.method == "POST":
        return _cohort_post(request, pk)
    data = client.get(request, f"/academy/cohorts/{pk}")
    meetings = data["meetings"]
    sel = _digits(request.GET.get("meeting"))
    now = timezone.now()
    past = [m for m in meetings if not m["is_cancelled"] and parse_datetime(m["starts_at"]) <= now]
    current = next((m for m in meetings if str(m["id"]) == sel), past[-1] if past else None)
    seated = [r for r in data["roster"] if r["status"] in ("active", "passed", "failed")]
    waiting = [r for r in data["roster"] if r["status"] in ("waitlisted", "offered", "held")]
    c = data["cohort"]
    return _page(
        request,
        "console/training/cohort.html",
        f"{c['course']['title']} — {c['code']}",
        [{"label": "کلاس‌ها", "href": "/training/cohorts"}, {"label": c["code"]}],
        can=data["can"],
        data=data,
        c=c,
        meetings=meetings,
        current=current,
        current_key=str(current["id"]) if current else "",
        seated=seated,
        waiting=waiting,
        marks=MARKS,
        weekdays=list(enumerate(WEEKDAYS)),
    )


def _cohort_post(request, pk):
    p = request.POST
    action = p.get("action", "")
    base = f"/training/cohorts/{pk}"
    if action == "details":
        body = _clean(
            p,
            (
                "format",
                "starts_on",
                "ends_on",
                "location",
                "meeting_url",
                "capacity",
                "price_toman",
                "early_price_toman",
                "early_until",
                "schedule_label",
                "instructor_id",
            ),
        )
        _write(request, "PATCH", f"/academy/cohorts/{pk}", "مشخصات کلاس ذخیره شد.", json_body=body)
        return redirect_to_section(request, base, "details")
    if action == "generate":
        body = {
            "weekdays": p.getlist("weekday"),
            "start_time": p.get("start_time", ""),
            "end_time": p.get("end_time", ""),
            "skip": [d for d in p.getlist("skip") if d],
        }
        done = _write(request, "POST", f"/academy/cohorts/{pk}/meetings/generate", None, json_body=body)
        if done:
            messages.success(request, f"{formatting.fa(done['created'])} جلسه ساخته شد.")
        return redirect_to_section(request, base, "meetings")
    if action == "meeting":
        mid = _digits(p.get("meeting"))
        body = {
            "starts_at": f"{p.get('day', '')}T{p.get('start_time', '')}",
            "ends_at": f"{p.get('day', '')}T{p.get('end_time', '')}",
            "topic": p.get("topic", ""),
            "meeting_url": p.get("meeting_url", ""),
        }
        if mid:
            body["is_cancelled"] = p.get("is_cancelled") == "1"
            if not p.get("day"):
                body = {k: v for k, v in body.items() if k not in ("starts_at", "ends_at")}
        _write(
            request,
            "PATCH" if mid else "POST",
            f"/academy/meetings/{mid}" if mid else f"/academy/cohorts/{pk}/meetings",
            "جلسه ذخیره شد.",
            json_body=body,
        )
        return redirect_to_section(request, base, "meetings")
    if action == "attendance":
        meeting = _digits(p.get("meeting"))
        marks = {k.removeprefix("mark_"): v for k, v in p.items() if k.startswith("mark_") and v}
        _write(
            request,
            "POST",
            f"/academy/cohorts/{pk}/attendance",
            "حضور و غیاب ثبت شد.",
            json_body={"meeting": meeting, "marks": marks},
        )
        return redirect(f"{base}?meeting={meeting}#attendance")
    if action == "score":
        _write(
            request,
            "POST",
            f"/academy/cohorts/{pk}/score",
            "نمره ثبت شد.",
            json_body={"code": p.get("code", ""), "score": _digits(p.get("score"))},
        )
        return redirect_to_section(request, base, "roster")
    if action in ("open", "close", "certificates", "cancel"):
        ok = {
            "open": "ثبت‌نام باز شد و علاقه‌مندان پیامک گرفتند.",
            "close": "نمره‌ها بسته شد و نتیجه‌ی هر هنرجو مشخص شد.",
            "certificates": "مدرک‌ها صادر شد و هنرجویان پیامک گرفتند.",
            "cancel": "کلاس لغو شد؛ هنرجویان برای انتقال یا بازپرداخت کامل پیامک گرفتند.",
        }[action]
        _write(
            request, "POST", f"/academy/cohorts/{pk}/{action}", ok, json_body={"reason": p.get("reason", "")}
        )
        return redirect(base)
    if action == "grant":
        body = {
            "course_id": p.get("course_id"),
            "format": p.get("format"),
            "cohort_id": pk,
            "phone": p.get("phone", ""),
            "name": p.get("name", ""),
            "reason": p.get("reason", ""),
            "device_id": _digits(p.get("device_id")) or None,
        }
        _write(request, "POST", "/academy/enrollments/grant", "ثبت‌نام رایگان انجام شد.", json_body=body)
        return redirect_to_section(request, base, "roster")
    raise Http404


# ── enrollments, licenses, certificates, instructors, reviews ────────────────────────────────────────


@require_GET
@core_view("training")
def enrollments(request):
    f = {k: request.GET.get(k, "").strip() for k in ("q", "status", "course", "format")}
    data = client.get(request, "/academy/enrollments", **f)
    return _page(
        request,
        "console/training/enrollments.html",
        "ثبت‌نام‌ها",
        [{"label": "ثبت‌نام‌ها"}],
        can=data["can"],
        data=data,
        f=f,
        cohorts=client.get(request, "/academy/cohorts", status="open")["items"]
        if data["can"].get("enrollments")
        else [],
    )


@require_POST
@core_view("training")
def enrollment_action(request, pk, action):
    p = request.POST
    if action == "cancel":
        done = _write(
            request,
            "POST",
            f"/academy/enrollments/{pk}/cancel",
            None,
            json_body={
                "reason": p.get("reason", ""),
                "percent": _digits(p.get("percent")) or "0",
                "to_credit": p.get("to_credit") == "1",
            },
        )
        if done:
            refunded = done.get("refunded", 0) if isinstance(done, dict) else 0
            messages.success(
                request,
                f"ثبت‌نام لغو شد. بازپرداخت: {formatting.fa(f'{refunded:,}')} تومان"
                if refunded
                else "ثبت‌نام لغو شد.",
            )
    elif action == "offer":
        _write(
            request, "POST", f"/academy/enrollments/{pk}/offer", "صندلی پیشنهاد شد؛ هنرجو ۲۴ ساعت فرصت دارد."
        )
    elif action == "transfer":
        _write(
            request,
            "POST",
            f"/academy/enrollments/{pk}/transfer",
            "هنرجو منتقل شد.",
            json_body={"cohort": p.get("cohort", "")},
        )
    else:
        raise Http404
    return _back(request, "/training/enrollments")


@require_POST
@core_view("training")
def grant(request):
    p = request.POST
    body = {
        "course_id": p.get("course_id"),
        "format": p.get("format"),
        "cohort_id": _digits(p.get("cohort_id")) or None,
        "phone": p.get("phone", ""),
        "name": p.get("name", ""),
        "reason": p.get("reason", ""),
        "device_id": _digits(p.get("device_id")) or None,
    }
    _write(request, "POST", "/academy/enrollments/grant", "ثبت‌نام رایگان انجام شد.", json_body=body)
    return _back(request, "/training/enrollments")


@require_http_methods(["GET", "POST"])
@core_view("training")
def licenses(request):
    if request.method == "POST":
        pk, action = _digits(request.POST.get("license")), request.POST.get("action", "")
        if action not in ("retry", "revoke", "reset"):
            raise Http404
        ok = {
            "retry": "صدور دوباره در صف قرار گرفت.",
            "revoke": "لایسنس باطل شد.",
            "reset": "دستگاه‌های لایسنس آزاد شد.",
        }[action]
        _write(
            request,
            "POST",
            f"/academy/licenses/{pk}/{action}",
            ok,
            json_body={"reason": request.POST.get("reason", "")},
        )
        return redirect(f"/training/licenses?status={request.POST.get('status', '')}")
    status = request.GET.get("status", "")
    data = client.get(request, "/academy/licenses", status=status)
    return _page(
        request,
        "console/training/licenses.html",
        "لایسنس‌های اسپات‌پلیر",
        [{"label": "لایسنس‌ها"}],
        can=data["can"],
        data=data,
        status_f=status,
        statuses=LICENSE_STATUSES,
    )


@require_http_methods(["GET", "POST"])
@core_view("training")
def certificates(request):
    if request.method == "POST":
        code = request.POST.get("code", "")
        _write(
            request,
            "POST",
            f"/academy/certificates/{code}/revoke",
            "مدرک باطل شد.",
            json_body={"reason": request.POST.get("reason", "")},
        )
        return redirect(f"/training/certificates?q={code}")
    q = request.GET.get("q", "").strip()
    data = client.get(request, "/academy/certificates", q=q)
    return _page(
        request,
        "console/training/certificates.html",
        "مدرک‌ها",
        [{"label": "مدرک‌ها"}],
        can=data["can"],
        data=data,
        q=q,
    )


@require_http_methods(["GET", "POST"])
@core_view("training")
def instructors(request):
    if request.method == "POST":
        p = request.POST
        pk = _digits(p.get("id"))
        if p.get("action") == "photo" and request.FILES.get("file"):
            up = request.FILES["file"]
            _write(
                request,
                "POST",
                f"/academy/instructors/{pk}/photo",
                "عکس مدرس ذخیره شد.",
                files={"file": (up.name, up, up.content_type)},
                timeout=UPLOAD_TIMEOUT,
            )
        else:
            body = {
                "full_name": p.get("full_name", ""),
                "title": p.get("title", ""),
                "bio": p.get("bio", ""),
                "user_id": _digits(p.get("user_id")) or None,
                "is_active": p.get("is_active") == "1",
            }
            _write(
                request,
                "PATCH" if pk else "POST",
                f"/academy/instructors/{pk}" if pk else "/academy/instructors",
                "مدرس ذخیره شد.",
                json_body=body,
            )
        return redirect("/training/instructors")
    data = client.get(request, "/academy/instructors")
    return _page(
        request,
        "console/training/instructors.html",
        "مدرس‌ها",
        [{"label": "مدرس‌ها"}],
        can=data["can"],
        data=data,
    )


@require_http_methods(["GET", "POST"])
@core_view("training")
def reviews(request):
    if request.method == "POST":
        pk = _digits(request.POST.get("review"))
        publish = request.POST.get("action") == "publish"
        _write(
            request,
            "POST",
            f"/academy/reviews/{pk}",
            "نظر منتشر شد." if publish else "نظر رد شد.",
            json_body={"publish": publish, "reason": request.POST.get("reason", "")},
        )
        return redirect("/training/reviews")
    status = request.GET.get("status", "pending")
    data = client.get(request, "/academy/reviews", status=status)
    return _page(
        request,
        "console/training/reviews.html",
        "نظر هنرجویان",
        [{"label": "نظرها"}],
        data=data,
        status_f=status,
    )


@require_GET
@core_view("training")
def material(request, pk):
    """Open a handout through the core's 10-minute signed link."""
    return redirect(client.get(request, f"/academy/materials/{pk}")["url"])
