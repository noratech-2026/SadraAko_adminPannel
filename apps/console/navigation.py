"""Admin navigation — same groups, labels, icons and visibility rules as NAV in the prototype's
server/services/permissions.js. An item is shown when the user holds ANY of its codes. Hiding is only a
convenience: every core API call is authorized again by the core."""

NAV = [
    (
        "",
        [
            ("dashboard", "داشبورد", "dashboard", ["dashboard.view"]),
            ("site-stats", "آمار بازدید", "trend", ["analytics.site.view"]),  # core 026
        ],
    ),
    (
        "فروش",
        [
            (
                "catalog",
                "کاتالوگ",
                "device",
                ["catalog.models.view", "catalog.variants.view", "catalog.pricing.view"],
            ),
            ("showroom", "شوروم", "calendar", ["showroom.view"]),
            ("sales-contacts", "فهرست تماس فروش", "users", ["crm.contacts.view"]),
            ("crm", "CRM", "users", ["crm.leads.view", "crm.customers.view"]),
            ("customers", "کاربران", "user", ["crm.customers.view"]),
            ("contracts", "قراردادها", "contract", ["contracts.view"]),
        ],
    ),
    (
        "عملیات",
        [
            ("devices", "دستگاه‌های مشتریان", "qr", ["devices.view"]),
            (
                "labels",
                "برچسب اصالت",
                "shield",
                ["devices.labels.issue", "devices.units.manage", "devices.labels.void"],
            ),
            (
                "dealers",
                "شبکه‌ی نمایندگی",
                "network",
                [
                    "network.dealers.view",
                    "devices.sales.view",
                    "devices.shipments.manage",
                    "devices.reports.view",
                ],
            ),
            ("repairs", "تعمیرات", "wrench", ["repairs.tickets.view"]),
            ("care", "طرح‌های مراقبت", "shield", ["contracts.view"]),
            ("inventory", "انبار", "box", ["inventory.view", "catalog.pricing.update"]),
            ("orders", "سفارش‌ها", "cart", ["orders.view"]),
            ("audit", "تغییرات در پنل اصلی", "history", ["audit.view"]),
        ],
    ),
    ("آکادمی", [("training", "دوره‌ها و آموزش", "academy", ["training.courses.view"])]),
    (
        "بازاریابی",
        [
            ("marketing", "محتوا و کمپین", "megaphone", ["marketing.campaigns.view", "content.blog.view"]),
            ("reviews", "نظرات مشتریان", "message", ["marketing.testimonials.manage"]),
            ("club", "باشگاه مشتریان", "star", ["marketing.club.view"]),
        ],
    ),
    ("مالی", [("finance", "مالی و حسابداری", "wallet", ["finance.dashboard.view"])]),
    (
        "شبکه",
        [("network", "کلینیک‌ها و تکنسین‌ها", "network", ["network.clinics.view", "network.technicians.view"])],
    ),
    (
        "کنترل دسترسی",
        [
            ("users", "کارکنان", "team", ["users.view"]),
            ("roles", "نقش‌ها", "shield", ["roles.view"]),
            ("permissions", "ماتریس مجوزها", "grid", ["permissions.view"]),
            ("security", "امنیت", "lock", ["settings.view"]),
        ],
    ),
    (
        "سیستم",
        [
            (
                "settings",
                "تنظیمات",
                "settings",
                [  # 014 D3: every group owner sees its own group
                    "settings.view",
                    "settings.update",
                    "catalog.pricing.update",
                    "repairs.sla.manage",
                    "showroom.slots.manage",
                    "marketing.club.manage",
                    "training.courses.update",
                    "finance.settings.manage",
                    "inventory.reorder.manage",
                ],
            ),
            ("messages", "پیام‌ها", "sms", ["settings.messages.view"]),  # 014-A
            ("events", "صف رویدادها", "server", ["settings.outbox.view"]),  # 014 D6
            ("profile", "دسترسی من", "user", []),  # every active staff member
        ],
    ),
]

# Sections implemented in this BFF so far; the others show a "being prepared" state until their domain exists.
READY = {
    "dashboard",
    "site-stats",
    "users",
    "roles",
    "permissions",
    "profile",
    "catalog",
    "devices",
    "showroom",
    "crm",
    "sales-contacts",
    "customers",
    "inventory",
    "reviews",
    "repairs",
    "care",
    "orders",
    "marketing",
    "club",
    "finance",
    "training",
    "settings",
    "events",
    "messages",
}


def nav_for(grants):
    groups = []
    for label, items in NAV:
        visible = [
            {"key": key, "label": text, "icon": icon, "ready": key in READY}
            for key, text, icon, codes in items
            if not codes or any(code in grants for code in codes)
        ]
        if visible:
            groups.append({"label": label, "items": visible})
    return groups


def section(key):
    for group, items in NAV:
        for item_key, text, icon, codes in items:
            if item_key == key:
                return {"key": key, "label": text, "icon": icon, "codes": codes, "group": group}
    return None
