from django import template

register = template.Library()

TONES = {
    "assigned": "badge-primary",
    "inspection": "badge-primary",
    "diagnosis": "badge-primary",
    "awaiting_approval": "badge-warning",
    "repairing": "badge-primary",
    "waiting_parts": "badge-warning",
    "testing": "badge-primary",
    "ready": "badge-success",
    "delivered": "badge-success",
    "rejected": "badge-danger",
    "unrepairable": "badge-danger",
}
QUOTE_TONES = {
    "sent": "badge-warning",
    "approved": "badge-success",
    "rejected": "badge-danger",
    "draft": "badge-outline",
}
MOVE_ICONS = {
    "inspection": "box",
    "diagnosis": "search",
    "waiting_parts": "clock",
    "repairing": "wrench",
    "testing": "checkCircle",
    "ready": "check",
    "returned": "truck",
    "cancelled": "close",
    "unrepairable": "alert",
}


@register.filter
def repair_tone(status):
    """Badge tone per status — the prototype's REPAIR_TONE (components/cards.js)."""
    return TONES.get(status, "")


@register.filter
def quote_tone(status):
    return QUOTE_TONES.get(status, "")


@register.filter
def move_icon(status):
    return MOVE_ICONS.get(status, "arrowLeft")


@register.filter
def danger_move(status):
    return status in ("cancelled", "unrepairable", "returned")


@register.filter
def local_input(value):
    """ISO datetime from the core → the value of an <input type=datetime-local> in Tehran time."""
    from apps.console.formatting import to_local

    local = to_local(value)
    return local.strftime("%Y-%m-%dT%H:%M") if local else ""
