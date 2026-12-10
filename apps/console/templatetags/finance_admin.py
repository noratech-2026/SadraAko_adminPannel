"""Badge tones and small helpers for «مالی و حسابداری» (core proposal 009)."""

from django import template

from apps.console import formatting

register = template.Library()

MOADIAN_TONES = {
    "queued": "badge-outline",
    "sent": "badge-primary",
    "accepted": "badge-success",
    "rejected": "badge-danger",
    "failed": "badge-warning",
}
CHEQUE_TONES = {
    "received": "badge-primary",
    "deposited": "badge-warning",
    "cleared": "badge-success",
    "bounced": "badge-danger",
    "returned": "badge-outline",
}
SUBJECT_TONES = {"correction": "badge-warning", "cancellation": "badge-danger", "return": "badge-danger"}
METHOD_ICONS = {
    "gateway": "globe",
    "cash": "wallet",
    "pos": "calculator",
    "transfer": "swap",
    "cheque": "invoice",
    "credit": "gift",
}


@register.filter
def moadian_tone(state):
    return MOADIAN_TONES.get(state or "queued", "")


@register.filter
def cheque_tone(status):
    return CHEQUE_TONES.get(status, "")


@register.filter
def subject_tone(subject):
    return SUBJECT_TONES.get(subject, "")


@register.filter
def method_icon(method):
    return METHOD_ICONS.get(method, "wallet")


@register.filter
def masked(value):
    """«0499370899» → «۰۴۹۹•••۸۹۹» for lists; the invoice page shows the full number to finance."""
    value = str(value or "")
    if len(value) < 7:
        return formatting.fa(value)
    return formatting.fa(value[:4]) + "•••" + formatting.fa(value[-3:])
