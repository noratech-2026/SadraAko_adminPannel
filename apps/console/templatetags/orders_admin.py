from django import template

register = template.Library()

ORDER_TONES = {
    "pending_payment": "badge-warning",
    "paid": "badge-primary",
    "preparing": "badge-primary",
    "awaiting_balance": "badge-warning",
    "shipped": "badge-primary",
    "ready_for_pickup": "badge-success",
    "delivered": "badge-success",
    "cancelled": "badge-danger",
}
RETURN_TONES = {
    "requested": "badge-warning",
    "approved": "badge-primary",
    "rejected": "badge-danger",
    "received": "badge-success",
    "refunded": "badge-success",
}
PAYMENT_TONES = {"verified": "badge-success", "failed": "badge-danger", "initiated": "badge-warning"}


@register.filter
def order_tone(status):
    return ORDER_TONES.get(status, "")


@register.filter
def return_tone(status):
    return RETURN_TONES.get(status, "")


@register.filter
def payment_tone(status):
    return PAYMENT_TONES.get(status, "")
