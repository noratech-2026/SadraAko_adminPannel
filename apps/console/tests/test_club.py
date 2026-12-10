"""Back office «باشگاه مشتریان» (core proposal 010) against a fake core: every page renders, buttons follow
`can`, forms send the right calls (manual correction with sign, tiers, rewards), and the club card on the
customer page."""

import pytest

from apps.core_api import client

CAN = {"view": True, "manage": True, "adjust": True}
TIERS = [
    {
        "key": "silver",
        "name": "نقره‌ای",
        "min_points": 0,
        "multiplier": "1.00",
        "free_shipping_over_toman": None,
        "perks": "امتیاز",
        "perk_list": ["امتیاز"],
        "color": "silver",
    },
    {
        "key": "gold",
        "name": "طلایی",
        "min_points": 2000,
        "multiplier": "1.25",
        "free_shipping_over_toman": 5_000_000,
        "perks": "",
        "perk_list": [],
        "color": "gold",
    },
]
STANDING = {
    "tier": TIERS[1],
    "next_tier": None,
    "points": 2400,
    "balance": 900,
    "pending": 150,
    "to_next": 0,
    "percent": 100,
}
MEMBER = {
    "customer": {"id": 2, "name": "کلینیک رز", "phone": "+989121000303"},
    "code": "K7M2QX",
    "referred_by": "",
    "birth_date": "1990-03-21",
    "marketing_sms": True,
    "joined_at": "2026-10-19T10:00:00+03:30",
    "standing": STANDING,
    "history": [
        {
            "id": 1,
            "points": -500,
            "kind": "redeem",
            "kind_label": "دریافت جایزه",
            "order": None,
            "ticket": None,
            "reward": "۲۵۰ هزار تومان تخفیف",
            "note": "",
            "by": "",
            "available_at": "2026-10-19T10:00:00+03:30",
            "created_at": "2026-10-19T10:00:00+03:30",
        }
    ],
    "redemptions": [
        {
            "id": 3,
            "reward": "۲۵۰ هزار تومان تخفیف",
            "points": 500,
            "code": "CLUB-ABCDEF",
            "state": "فعال",
            "created_at": "2026-10-19T10:00:00+03:30",
        }
    ],
    "referrals": [{"name": "سارا ک…", "state": "ثبت‌نام کرد", "joined_at": "2026-10-19T10:00:00+03:30"}],
    "likes": {"parts": [{"sku": "PT-EYE", "name": "عینک محافظ", "waiting": True}], "models": []},
    "can": CAN,
}
GETS = {
    "/club/overview": {
        "members": 12,
        "tiers": [dict(t, count=6) for t in TIERS],
        "earned_month": 4200,
        "spent_month": 1500,
        "outstanding": 9000,
        "liability_toman": 4_500_000,
        "redemptions_month": 3,
        "top_referrers": [{"customer_id": 2, "customer__full_name": "کلینیک رز", "n": 2}],
        "liked": {
            "parts": [
                {"part_id": 9, "part__name_fa": "عینک محافظ", "part__sku": "PT-EYE", "n": 4, "waiting": 2}
            ],
            "models": [],
        },
        "can": CAN,
    },
    "/club/members": {
        "items": [
            {
                "customer_id": 2,
                "name": "کلینیک رز",
                "phone": "+989121000303",
                "code": "K7M2QX",
                "joined_at": "2026-10-19T10:00:00+03:30",
                "tier": TIERS[1],
                "points": 2400,
                "balance": 900,
            }
        ],
        "tiers": TIERS,
        "can": CAN,
    },
    "/club/members/2": MEMBER,
    "/club/tiers": {"items": TIERS, "can": CAN},
    "/club/rewards": {
        "items": [
            {
                "id": 1,
                "title": "۲۵۰ هزار تومان تخفیف",
                "description": "",
                "points_cost": 500,
                "kind": "amount",
                "percent": None,
                "amount_toman": 250_000,
                "min_subtotal_toman": 2_000_000,
                "valid_days": 30,
                "min_tier": None,
                "stock": None,
                "is_active": True,
                "sort_order": 1,
                "redeemed": 4,
            }
        ],
        "tiers": TIERS,
        "can": CAN,
    },
}


@pytest.fixture
def club(core, monkeypatch):
    calls = []
    real = client.call

    def fake(request, method, path, **kwargs):
        if not path.startswith("/club"):
            return real(request, method, path, **kwargs)
        calls.append((method, path, kwargs))
        if method == "GET":
            return GETS[path]
        return {"ok": True, "id": 2}

    monkeypatch.setattr(client, "call", fake)
    return calls


@pytest.mark.parametrize(
    "path",
    ["/club", "/club/members", "/club/members?tier=gold", "/club/members/2", "/club/tiers", "/club/rewards"],
)
def test_club_pages_render(signed_in, club, path):
    assert signed_in.get(path).status_code == 200, path


def test_member_page_and_correction(signed_in, club):
    html = signed_in.get("/club/members/2").content.decode()
    assert "CLUB-ABCDEF" in html and "drawer-adjust" in html and "منتظر موجودی" in html and "طلایی" in html
    signed_in.post("/club/members/2", {"direction": "minus", "points": "۱۲۰", "note": "اصلاح اشتباه"})
    assert club[-1][1:] == ("/club/members/2/adjust", {"json": {"points": -120, "note": "اصلاح اشتباه"}})


def test_tiers_and_rewards_send_calls(signed_in, club):
    signed_in.post(
        "/club/tiers",
        {
            "key": "gold",
            "name": "طلایی",
            "min_points": "۲,۵۰۰",
            "multiplier": "۱٫۳",
            "free_shipping_over_toman": "",
            "perks": "ارسال رایگان",
        },
    )
    assert club[-1][1] == "/club/tiers/gold"
    assert club[-1][2]["json"] | {} == {
        "name": "طلایی",
        "min_points": "2500",
        "multiplier": "1.3",
        "free_shipping_over_toman": None,
        "perks": "ارسال رایگان",
    }
    signed_in.post(
        "/club/rewards",
        {
            "id": "1",
            "title": "تخفیف",
            "points_cost": "۶۰۰",
            "kind": "amount",
            "amount_toman": "300,000",
            "is_active": "1",
        },
    )
    assert club[-1][1] == "/club/rewards/1" and club[-1][2]["json"]["points_cost"] == "600"
    assert club[-1][2]["json"]["amount_toman"] == "300000" and club[-1][2]["json"]["is_active"] is True
