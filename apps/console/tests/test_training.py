"""Back office «دوره‌ها و آموزش» (core proposal 015) against a fake core: every page renders, an instructor
(no «all cohorts») is sent to their classes and sees no management tabs, and forms send the right calls
(course details with Persian digits, lesson reordering, attendance marks, seat cancel with refund percent,
finance recording a course transfer by its code)."""

import pytest

from apps.core_api import client

CAN = {
    "view": True,
    "create": True,
    "update": True,
    "delete": True,
    "sessions": True,
    "enrollments": True,
    "attendance": True,
    "exams": True,
    "certificates": True,
    "licenses": True,
    "reviews": True,
    "receipts": True,
    "all_cohorts": True,
}
COURSE = {
    "id": 3,
    "slug": "diode-laser-repair",
    "title": "تعمیر لیزر دایود",
    "level": "specialist",
    "level_label": "تخصصی",
    "summary": "ساختار هندپیس",
    "hours": 40,
    "formats": ["in_person", "recorded"],
    "price_in_person_toman": 85_000_000,
    "price_live_toman": None,
    "price_recorded_toman": 32_000_000,
    "is_published": True,
    "cover": "",
    "instructor": None,
    "sort_order": 1,
    "enrolled": 4,
    "cohort_count": 2,
    "lesson_count": 3,
    "question_count": 12,
    "description": "",
    "topics": ["هندپیس"],
    "outcomes": ["تعویض بار"],
    "audience": "",
    "prerequisite_id": None,
    "instructor_id": None,
    "spotplayer_course_id": "SP-1",
    "license_device_limit": 1,
    "recorded_early_price_toman": None,
    "recorded_early_until": None,
    "group_min_seats": 3,
    "group_discount_percent": 10,
    "deposit_percent": 30,
    "instalments_min_toman": 25_000_000,
    "pass_attendance_percent": 80,
    "pass_exam_score": 70,
    "quiz_questions": 10,
    "quiz_minutes": 20,
    "quiz_pass_percent": 70,
    "bundle_with_device": False,
}
COHORT = {
    "id": 6,
    "code": "SA-K-AB12",
    "course": {"id": 3, "title": "تعمیر لیزر دایود", "slug": "diode-laser-repair"},
    "format": "in_person",
    "format_label": "حضوری",
    "starts_on": "2026-10-10",
    "ends_on": "2026-11-10",
    "schedule_label": "شنبه‌ها",
    "location": "کارگاه",
    "meeting_url": "",
    "capacity": 10,
    "taken": 1,
    "free": 9,
    "price_toman": None,
    "list_price_toman": 85_000_000,
    "early_price_toman": None,
    "early_until": None,
    "status": "running",
    "status_label": "در حال برگزاری",
    "grades_closed_at": None,
    "cancel_reason": "",
    "instructor": None,
}
SEAT = {
    "id": 11,
    "code": "SA-E-AAA111",
    "student": {"id": 2, "name": "رضا فرهادی", "phone": "+989125550110"},
    "course": {"id": 3, "title": "تعمیر لیزر دایود"},
    "format": "in_person",
    "format_label": "حضوری",
    "cohort": {"id": 6, "code": "SA-K-AB12", "starts_on": "2026-10-10"},
    "status": "active",
    "status_label": "ثبت‌نام قطعی",
    "purchase": "SA-A-XYZ123",
    "plan_label": "پرداخت کامل",
    "granted_reason": "",
    "exam_score": None,
    "paused": False,
    "license_status": None,
    "created_at": "2026-10-01T10:00:00+03:30",
    "offer_expires_at": None,
}
GETS = {
    "/academy/cohorts": {"items": [COHORT], "courses": [{"id": 3, "title": "تعمیر لیزر دایود"}], "can": CAN},
    "/academy/overview": {
        "active": 12,
        "waitlist": 2,
        "completion": 75,
        "revenue_month": 300_000_000,
        "certificates_month": 3,
        "cohorts_soon": [COHORT],
        "licenses_stuck": 1,
        "reviews_pending": 2,
        "overdue": 1,
        "can": CAN,
    },
    "/academy/courses": {
        "items": [COURSE],
        "levels": [{"key": "specialist", "label": "تخصصی"}],
        "formats": [],
        "can": CAN,
    },
    "/academy/courses/3": {
        "course": COURSE,
        "sections": [
            {
                "id": 1,
                "title": "هندپیس",
                "lessons": [
                    {"id": 7, "title": "الف", "minutes": 20, "is_free_preview": True, "preview_video": ""},
                    {"id": 8, "title": "ب", "minutes": 30, "is_free_preview": False, "preview_video": ""},
                ],
            }
        ],
        "materials": [
            {
                "id": 4,
                "title": "جزوه",
                "format": "",
                "section_id": None,
                "content_type": "application/pdf",
                "size_bytes": 2048,
                "created_at": "2026-10-01T10:00:00+03:30",
            }
        ],
        "faqs": [{"id": 5, "question": "سابقه لازم است؟", "answer": "نه"}],
        "questions": {"active": 12, "total": 12},
        "cohorts": [COHORT],
        "instructors": [],
        "courses": [],
        "levels": [{"key": "specialist", "label": "تخصصی"}],
        "public_url": "http://site/training/diode-laser-repair",
        "can": CAN,
    },
    "/academy/courses/3/questions": {
        "items": [
            {"id": 1, "text": "سؤال", "options": ["a", "b", "c", "d"], "correct_index": 2, "is_active": True}
        ]
    },
    "/academy/cohorts/6": {
        "cohort": COHORT,
        "meetings": [
            {
                "id": 31,
                "starts_at": "2026-10-10T16:00:00+03:30",
                "ends_at": "2026-10-10T20:00:00+03:30",
                "topic": "",
                "meeting_url": "",
                "is_cancelled": False,
            }
        ],
        "roster": [SEAT | {"attendance": 100, "marks": {"31": "present"}, "has_certificate": False}],
        "pass_rule": {"attendance": 80, "exam": 70},
        "instructors": [],
        "transfer_to": [{"code": "SA-K-CD34", "starts_on": "2026-12-01"}],
        "can": CAN,
    },
    "/academy/enrollments": {
        "items": [SEAT],
        "statuses": [{"key": "active", "label": "ثبت‌نام قطعی"}],
        "courses": [{"id": 3, "title": "تعمیر لیزر دایود", "formats": ["in_person"]}],
        "can": CAN,
    },
    "/academy/licenses": {
        "items": [
            {
                "id": 1,
                "enrollment": "SA-E-B",
                "student": "نگار",
                "course": "دوره",
                "provider": "fake",
                "status": "failed",
                "status_label": "خطا در صدور",
                "key": "",
                "device_limit": 1,
                "attempts": 3,
                "last_error": "سرویس در دسترس نیست",
                "issued_at": None,
                "revoke_reason": "",
                "created_at": "2026-10-01T10:00:00+03:30",
            }
        ],
        "can": CAN,
    },
    "/academy/certificates": {
        "items": [
            {
                "id": 1,
                "code": "SA-C-ABCDEFGH",
                "student_name": "نگار",
                "course_title": "دوره",
                "format_label": "حضوری",
                "grade_band": "عالی",
                "issued_at": "2026-10-01T10:00:00+03:30",
                "revoked_at": None,
                "revoke_reason": "",
                "enrollment": "SA-E-B",
            }
        ],
        "can": CAN,
    },
    "/academy/instructors": {
        "items": [
            {
                "id": 1,
                "full_name": "آرش کیانی",
                "title": "مدرس",
                "bio": "",
                "photo": "",
                "user_id": None,
                "user_name": "",
                "is_active": True,
                "cohorts": 2,
            }
        ],
        "staff": [],
        "can": CAN,
    },
    "/academy/reviews": {
        "items": [
            {
                "id": 1,
                "course": "دوره",
                "student": "ساناز",
                "format_label": "حضوری",
                "rating": 5,
                "body": "عالی",
                "status": "pending",
                "status_label": "در انتظار بررسی",
                "reject_reason": "",
                "created_at": "2026-10-01T10:00:00+03:30",
            }
        ]
    },
}


@pytest.fixture
def academy(core, monkeypatch):
    calls, overrides = [], {}
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith("/academy") and path != "/finance/receipts":
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return overrides.get(path) or GETS[path]
        return {"ok": True, "id": 3, "created": 2, "refunded": 0}

    monkeypatch.setattr(client, "call", fake)
    fake.calls, fake.overrides = calls, overrides
    return fake


@pytest.mark.parametrize(
    "path",
    [
        "/training",
        "/training/courses",
        "/training/courses/new",
        "/training/courses/3",
        "/training/courses/3/quiz",
        "/training/cohorts",
        "/training/cohorts/6",
        "/training/enrollments",
        "/training/licenses",
        "/training/certificates",
        "/training/instructors",
        "/training/reviews",
    ],
)
def test_training_pages_render(signed_in, academy, path):
    assert signed_in.get(path).status_code == 200, path


def test_instructor_goes_to_own_classes_without_management_tabs(signed_in, academy):
    academy.overrides["/academy/cohorts"] = GETS["/academy/cohorts"] | {
        "can": {"view": True, "attendance": True, "exams": True, "all_cohorts": False}
    }
    r = signed_in.get("/training")
    assert r.status_code == 302 and r["Location"] == "/training/cohorts"
    html = signed_in.get("/training/cohorts").content.decode()
    assert "کلاس‌های من" in html and "/training/licenses" not in html and "/training/enrollments" not in html


def test_course_details_and_lesson_order(signed_in, academy):
    signed_in.post(
        "/training/courses/3",
        {
            "action": "details",
            "title": "تعمیر",
            "slug": "x",
            "level": "specialist",
            "summary": "خلاصه‌ی دوره",
            "hours": "۴۲",
            "price_in_person_toman": "۸۵,۰۰۰,۰۰۰",
            "topics": "الف\nب\n",
            "bundle_with_device": "1",
        },
    )
    method, path, kw = academy.calls[-1]
    assert (method, path) == ("PATCH", "/academy/courses/3")
    assert kw["json"]["hours"] == "42" and kw["json"]["price_in_person_toman"] == "85000000"
    assert kw["json"]["topics"] == ["الف", "ب"] and kw["json"]["bundle_with_device"] is True
    signed_in.post("/training/courses/3", {"action": "move", "lesson": "8", "dir": "up"})
    assert academy.calls[-1][1] == "/academy/courses/3/order"
    assert academy.calls[-1][2]["json"] == {"layout": [{"section": 1, "lessons": [8, 7]}]}


def test_attendance_and_seat_cancel(signed_in, academy):
    signed_in.post(
        "/training/cohorts/6", {"action": "attendance", "meeting": "31", "mark_SA-E-AAA111": "late"}
    )
    assert academy.calls[-1][1:] == (
        "/academy/cohorts/6/attendance",
        {"json": {"meeting": "31", "marks": {"SA-E-AAA111": "late"}}},
    )
    signed_in.post(
        "/training/enrollments/11/cancel",
        {"reason": "انصراف", "percent": "50", "to_credit": "1", "back": "/training/cohorts/6"},
    )
    assert academy.calls[-1][1:] == (
        "/academy/enrollments/11/cancel",
        {"json": {"reason": "انصراف", "percent": "50", "to_credit": True}},
    )


def test_finance_records_a_course_transfer(signed_in, academy):
    r = signed_in.post(
        "/finance/receipts",
        {
            "purchase_code": "SA-A-XYZ123",
            "method": "transfer",
            "amount": "۱۱۰,۰۰۰,۰۰۰",
            "reference": "PAYA-1",
        },
    )
    assert r.status_code == 302
    assert academy.calls[-1][1:] == (
        "/finance/receipts",
        {
            "json": {
                "purchase_code": "SA-A-XYZ123",
                "method": "transfer",
                "amount": "110000000",
                "reference": "PAYA-1",
                "note": "",
            }
        },
    )
