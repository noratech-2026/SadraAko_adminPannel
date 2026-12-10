"""Audit-feed helpers (prototype pages/admin/helpers.js: ACTION_FA, MODULE_FA, MODULE_ICON, DANGER,
compareTable) for the core's event names (`user.created`, `role.permissions_updated`, …)."""

import json

from django import template
from django.utils.html import format_html, format_html_join

register = template.Library()

ACTION_FA = {
    "login.succeeded": "ورود",
    "login.failed": "ورود ناموفق",
    "user.created": "ایجاد",
    "user.updated": "ویرایش",
    "user.disabled": "غیرفعال‌سازی",
    "user.enabled": "فعال‌سازی",
    "user.sessions_reset": "ابطال نشست‌ها",
    "user.roles_changed": "تغییر نقش‌ها",
    "user.bootstrap_super_admin": "ایجاد مدیر کل نخست",
    "role.created": "ایجاد نقش",
    "role.updated": "ویرایش نقش",
    "role.permissions_updated": "تغییر مجوزها",
    "role.disabled": "غیرفعال‌سازی نقش",
    "role.enabled": "فعال‌سازی نقش",
    "role.deleted": "حذف نقش",
    "variant.price_changed": "تغییر قیمت",
    "variant.updated": "ویرایش واریانت",
    "variant.created": "ایجاد واریانت",
    "model.created": "ایجاد مدل",
    "model.updated": "ویرایش مدل",
    "model.published": "انتشار",
    "model.deleted": "حذف پیش‌نویس مدل",
    "model.unpublished": "توقف انتشار",
    "user.test_account_created": "ایجاد حساب آزمایشی",
    "media.added": "افزودن تصویر/ویدیو",
    "media.updated": "ویرایش متن جایگزین",
    "media.reordered": "تغییر ترتیب رسانه‌ها",
    "media.deleted": "حذف رسانه",
    "faq.added": "افزودن سؤال متداول",
    "faq.updated": "ویرایش سؤال متداول",
    "faq.reordered": "تغییر ترتیب سؤالات",
    "faq.deleted": "حذف سؤال متداول",
    "brand.created": "ایجاد برند",
    "brand.deleted": "حذف برند",
    "brand.updated": "ویرایش برند",
    "category.updated": "ویرایش دسته",
    "customer.created": "ایجاد مشتری",
    "device.registered": "ثبت دستگاه",
    "device.self_registered": "ثبت دستگاه توسط مشتری",
    "device.updated": "ویرایش دستگاه",
    "device.verified": "تأیید دستگاه",
    "device.rejected": "رد ثبت دستگاه",
    "device.entry_added": "ثبت سابقه‌ی سرویس",
    "device.entry_reported": "اعلام سرویس توسط مالک",
    "device.transferred": "انتقال مالکیت",
    "device.retired": "خروج از سرویس",
    "device.renamed": "تغییر نام دستگاه",
    "appointment.booked": "رزرو وقت شوروم",
    "appointment.rescheduled": "جابه‌جایی وقت",
    "appointment.cancelled": "لغو وقت",
    "appointment.visit_recorded": "ثبت نتیجه‌ی بازدید",
    "appointment.note_updated": "یادداشت وقت",
    "slots.generated": "ساخت زمان‌های بازدید",
    "slot.capacity_changed": "تغییر ظرفیت زمان",
    "rep.created": "افزودن کارشناس فروش",
    "rep.updated": "ویرایش کارشناس فروش",
    "waitlist.joined": "پیوستن به صف انتظار",
    "waitlist.left": "خروج از صف انتظار",
    "waitlist.offered": "پیشنهاد رزرو از صف",
    "otp.sent": "ارسال کد ورود",
    "otp.failed": "کد ورود نادرست",
    "customer.login": "ورود مشتری",
    "customer.signed_up": "ثبت‌نام مشتری",
    "customer.account_created": "ساخت حساب برای مشتری",
    "customer.updated": "ویرایش اطلاعات مشتری",
    "lead.created": "ثبت سرنخ",
    "lead.inquiry": "درخواست تماس از سایت",
    "part.created": "ایجاد قطعه",
    "part.updated": "ویرایش قطعه",
    "part.price_changed": "تغییر قیمت قطعه",
    "part.published": "نمایش در فروشگاه",
    "part.unpublished": "برداشتن از فروشگاه",
    "part.archived": "بایگانی قطعه",
    "part.restored": "بازگردانی قطعه",
    "part.deleted": "حذف قطعه",
    "part.image_added": "افزودن تصویر قطعه",
    "part.image_deleted": "حذف تصویر قطعه",
    "part.images_reordered": "تغییر تصویر اصلی",
    "part.compatibility_changed": "تغییر سازگاری قطعه",
    "part.specs_changed": "ویرایش مشخصات فنی",
    "part.featured": "افزودن به پیشنهاد ویژه",
    "part.unfeatured": "برداشتن از پیشنهاد ویژه",
    "review.submitted": "ثبت نظر مشتری",
    "review.edited": "ویرایش نظر مشتری",
    "review.published": "انتشار نظر",
    "review.rejected": "رد نظر",
    "review.replied": "پاسخ به نظر",
    "category.created": "ایجاد دسته",
    "warehouse.created": "ایجاد انبار",
    "warehouse.updated": "ویرایش انبار",
    "stock.settings_changed": "قفسه / حد سفارش",
    "stock.receipt": "ورود کالا",
    "stock.print_done": "ورود از پرینتر",
    "stock.return_in": "برگشتی",
    "stock.transfer_in": "انتقال (ورود)",
    "stock.transfer_out": "انتقال (خروج)",
    "stock.issue": "مصرف / خروج کالا",
    "stock.sale": "فروش حضوری",
    "stock.scrap": "ضایعات",
    "stock.adjust": "اصلاح شمارش انبار",
    "print.requested": "درخواست ساخت قطعه (مشتری)",
    "print.created": "کار پرینت جدید",
    "print.quoted": "اعلام قیمت ساخت",
    "print.moved": "تغییر وضعیت پرینت",
    "print.done": "اتمام پرینت",
    "print.cancelled": "لغو کار پرینت",
    "lead.inquiry_added": "درخواست دوباره روی سرنخ باز",
    "lead.updated": "ویرایش سرنخ",
    "lead.stage_changed": "تغییر مرحله‌ی سرنخ",
    "lead.assigned": "تغییر مسئول سرنخ",
    "lead.note_added": "ثبت تماس / یادداشت",
    "lead.customer_linked": "اتصال سرنخ به مشتری",
    "followup.created": "برنامه‌ریزی پیگیری",
    "followup.done": "انجام پیگیری",
    "stock.repair_use": "مصرف قطعه در تعمیر",
    "stock.repair_return": "برگشت قطعه از تعمیر",
    "ticket.submitted": "ثبت درخواست تعمیر (مشتری)",
    "ticket.opened": "ثبت پرونده‌ی تعمیر (پذیرش)",
    "ticket.retriaged": "تغییر تریاژ",
    "ticket.assigned": "ارجاع به کارشناس",
    "ticket.updated": "ویرایش جزئیات پرونده",
    "ticket.intake": "پذیرش دستگاه",
    "ticket.status": "تغییر وضعیت پرونده",
    "ticket.cancelled": "لغو درخواست تعمیر",
    "ticket.delivered": "تحویل دستگاه",
    "ticket.returned": "عودت دستگاه",
    "quote.saved": "ذخیره‌ی پیش‌فاکتور",
    "quote.sent": "ارسال پیش‌فاکتور",
    "quote.approved": "تأیید پیش‌فاکتور (مشتری)",
    "quote.rejected": "رد پیش‌فاکتور (مشتری)",
    "quote.decision_recorded": "ثبت تأیید تلفنی / حضوری",
    "work.logged": "ثبت گزارش کار",
    "part.used": "مصرف قطعه",
    "part.returned": "برگشت قطعه",
    "files.added": "افزودن عکس / فیلم",
    "file.hidden": "پنهان کردن فایل",
    "message.sent": "پیام پرونده",
    "note.added": "یادداشت داخلی",
}
MODULE_FA = {
    "repairs": "تعمیرات و اورهال",
    "catalog": "کاتالوگ",
    "system": "سیستم",
    "inventory": "انبار",
    "orders": "سفارش‌ها",
    "showroom": "شوروم",
    "crm": "CRM",
    "training": "آموزش",
    "contracts": "قراردادها",
    "marketing": "بازاریابی",
    "finance": "مالی",
    "access": "کنترل دسترسی",
    "settings": "تنظیمات",
    "devices": "دستگاه‌های مشتریان",
}
MODULE_ICON = {
    "repairs": "wrench",
    "catalog": "device",
    "system": "settings",
    "inventory": "box",
    "orders": "cart",
    "showroom": "calendar",
    "crm": "users",
    "training": "academy",
    "contracts": "contract",
    "marketing": "megaphone",
    "finance": "wallet",
    "access": "key",
    "devices": "qr",
}
DANGER = {
    "login.failed",
    "user.disabled",
    "role.deleted",
    "role.disabled",
    "user.sessions_reset",
    "device.rejected",
    "device.retired",
    "device.transferred",
    "appointment.cancelled",
    "otp.failed",
}


@register.filter
def action_label(value):
    return ACTION_FA.get(value, value)


@register.filter
def module_label(value):
    return MODULE_FA.get(value, value)


@register.filter
def module_icon(value):
    return MODULE_ICON.get(value, "history")


@register.filter
def is_danger(value):
    return value in DANGER


def _show(value):
    if value is None:
        return "—"
    return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)


@register.simple_tag
def compare_table(before, after):
    b, a = before or {}, after or {}
    keys = list(dict.fromkeys([*b, *a]))
    if not keys:
        return format_html('<p class="t-caption">این رویداد مقدار قبل/بعد ندارد.</p>')
    rows = format_html_join(
        "",
        '<tr class="{}"><th scope="row"><bdi class="ltr">{}</bdi></th>'
        "<td><del>{}</del></td><td><ins>{}</ins></td></tr>",
        (
            ("is-changed" if _show(b.get(k)) != _show(a.get(k)) else "", k, _show(b.get(k)), _show(a.get(k)))
            for k in keys
        ),
    )
    return format_html(
        '<div class="table-wrap"><table class="data-table compare-diff"><thead><tr><th scope="col">فیلد</th>'
        '<th scope="col">قبل</th><th scope="col">بعد</th></tr></thead><tbody>{}</tbody></table></div>',
        rows,
    )
