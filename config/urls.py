from django.conf import settings
from django.http import JsonResponse
from django.urls import path

from apps.console import care_views as care
from apps.console import club_views as club
from apps.console import contact_views
from apps.console import content_views as cv
from apps.console import dealer_views as dv
from apps.console import finance_views as fv
from apps.console import inventory_views as iv
from apps.console import label_views as lv
from apps.console import messages_views as mv
from apps.console import order_views as ov
from apps.console import repair_views as rv
from apps.console import settings_views as sv
from apps.console import training_views as tv
from apps.console import views as v


def health_live(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health/live", health_live),
    path("login", v.login_view),
    path("login/code", v.login_code_view),
    path("logout", v.logout_view),
    path("", v.home),
    path("dashboard", v.dashboard),
    path("site-stats", v.site_stats),
    path("profile", v.profile),
    path("users", v.users),
    path("users/new", v.user_new),
    path("users/<int:pk>", v.user_detail),
    path("users/<int:pk>/edit", v.user_edit),
    path("users/<int:pk>/<str:action>", v.user_action),
    path("roles", v.roles),
    path("roles/new", v.role_new),
    path("roles/<int:pk>", v.role_detail),
    path("roles/<int:pk>/edit", v.role_edit),
    path("roles/<int:pk>/permissions/preview", v.role_grants_preview),
    path("roles/<int:pk>/permissions", v.role_grants_save),
    path("roles/<int:pk>/<str:action>", v.role_action),
    path("permissions", v.permissions),
    path("catalog", v.catalog),
    path("catalog/models/new", v.catalog_model_new),
    path("catalog/models/<int:pk>", v.catalog_model),
    path("catalog/models/<int:pk>/variants/new", v.catalog_variant_new),
    path("catalog/brands/new", v.catalog_brand_new),
    path("catalog/brands/<int:pk>", v.catalog_brand),
    path("catalog/categories/<int:pk>", v.catalog_category),
    path("catalog/models/<int:pk>/<str:action>", v.catalog_publish),
    path("catalog/variants/<int:pk>", v.catalog_variant),
    path("inventory", iv.overview),
    path("inventory/parts", iv.parts),
    path("inventory/parts/new", iv.part_new),
    path("inventory/parts/<int:pk>", iv.part),
    path("inventory/stock", iv.stock),
    path("inventory/ledger", iv.ledger),
    path("inventory/print", iv.print_queue),
    path("inventory/warehouses", iv.warehouses),
    path("reviews", iv.reviews),
    path("inventory/pricing", ov.pricing),
    path("orders", ov.overview),
    path("orders/list", ov.order_list),
    path("orders/returns", ov.returns),
    path("orders/payments", ov.payments),
    path("orders/carts", ov.carts),
    path("orders/<int:pk>", ov.order),
    path("marketing", cv.section_home),
    path("marketing/journal", cv.journal),
    path("marketing/journal/setup", cv.setup),
    path("marketing/journal/assets", cv.assets),
    path("marketing/journal/products", cv.products),
    path("marketing/journal/<int:pk>", cv.editor),
    path("marketing/journal/<int:pk>/save", cv.save),
    path("marketing/journal/<int:pk>/cover", cv.cover),
    path("marketing/journal/<int:pk>/do/<str:name>", cv.action),
    path("marketing/coupons", ov.coupons),
    path("training", tv.overview),
    path("training/courses", tv.courses),
    path("training/courses/new", tv.course_new),
    path("training/courses/<int:pk>", tv.course),
    path("training/courses/<int:pk>/quiz", tv.quiz),
    path("training/cohorts", tv.cohorts),
    path("training/cohorts/<int:pk>", tv.cohort),
    path("training/enrollments", tv.enrollments),
    path("training/enrollments/grant", tv.grant),
    path("training/enrollments/<int:pk>/<str:action>", tv.enrollment_action),
    path("training/licenses", tv.licenses),
    path("training/certificates", tv.certificates),
    path("training/instructors", tv.instructors),
    path("training/reviews", tv.reviews),
    path("training/materials/<int:pk>", tv.material),
    path("care", care.overview),
    path("care/list", care.subscriptions),
    path("care/sell", care.sell),
    path("care/s/<int:pk>", care.subscription),
    path("care/s/<int:pk>/<str:action>", care.subscription_action),
    path("care/visits", care.visits),
    path("care/plans", care.plans),
    path("club", club.overview),
    path("club/members", club.members),
    path("club/members/<int:pk>", club.member),
    path("club/tiers", club.tiers),
    path("club/rewards", club.rewards),
    path("settings", sv.settings_page),
    path("settings/history/<str:key>", sv.setting_history),
    path("messages", mv.plan),
    path("messages/rules/new", mv.rule_drawer),
    path("messages/rules/<int:pk>", mv.rule_drawer),
    path("messages/log", mv.log),
    path("messages/templates", mv.templates_page),
    path("messages/for", mv.for_object),
    path("events", sv.events),
    path("events/<int:pk>", sv.event_detail),
    path("finance", fv.overview),
    path("finance/invoices", fv.invoices),
    path("finance/invoices/new", fv.editor),
    path("finance/invoices/<int:pk>", fv.invoice),
    path("finance/invoices/<int:pk>/edit", fv.editor),
    path("finance/invoices/<int:pk>/print", fv.invoice_print),
    path("finance/lookup", fv.lookup),
    path("finance/receipts", fv.receipts),
    path("finance/cheques", fv.cheques),
    path("finance/moadian", fv.moadian),
    path("finance/reconcile", fv.reconcile),
    path("finance/days", fv.days),
    path("finance/reports", fv.reports),
    path("finance/export", fv.export),
    path("finance/settings", fv.settings_page),
    path("repairs", rv.overview),
    path("repairs/board", rv.board),
    path("repairs/list", rv.ticket_list),
    path("repairs/new", rv.new),
    path("repairs/<int:pk>", rv.ticket),
    path("crm", v.crm),
    path("sales-contacts", v.sales_contacts),
    path("sales-contacts/members", contact_views.members),
    path("sales-contacts/<int:pk>/assignment", contact_views.assign_contact),
    path("crm/new", v.crm_new),
    path("crm/followups", v.crm_followups),
    path("crm/leads/<int:pk>", v.crm_lead),
    path("customers", v.customers),
    path("customers/<int:pk>", v.customer_detail),
    path("showroom", v.showroom),
    path("showroom/alerts/<int:pk>/read", v.read_showroom_alert),
    path("showroom/week", v.showroom_week),
    path("showroom/slots", v.showroom_slots),
    path("showroom/day", v.showroom_day),
    path("showroom/appointments", v.showroom_appointments),
    path("showroom/appointments/<int:pk>", v.showroom_appointment),
    path("showroom/waitlist", v.showroom_waitlist),
    path("showroom/reps", v.showroom_reps),
    path("devices", v.devices),
    path("devices/new", v.device_new),
    path("devices/customer-lookup", v.device_customer_lookup),
    path("devices/<int:pk>", v.device_detail),
    path("devices/<int:pk>/qr", v.device_qr),
    path("labels", lv.labels),  # core 020: authenticity labels
    path("labels/units/<int:pk>", lv.unit_detail),
    path("dealers", dv.dealers),  # core 020 phase 2: dealer network
    path("dealers/shipments/<str:code>", dv.shipment_detail),
    path("dealers/sales/new", dv.sale_new),  # core 021: HQ pre-registers the sale + label
    path("dealers/sales/<str:code>", dv.sale_detail),
    path("dealers/issues/<str:code>", dv.issue_detail),  # core 021: handover mismatches
    path("dealers/reports/<str:code>", dv.report_detail),  # core 020 phase 3
    path("dealers/<str:code>", dv.dealer_detail),
    path("<slug:key>", v.placeholder),
]

if settings.DEBUG:
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    urlpatterns = staticfiles_urlpatterns() + urlpatterns  # dev: via middleware (no-cache revalidation)
