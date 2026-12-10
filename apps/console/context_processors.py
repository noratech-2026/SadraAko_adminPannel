from django.conf import settings

from .navigation import nav_for


def console(request):
    staff = getattr(request, "staff", None)
    return {
        "staff": staff,
        "nav_groups": nav_for(staff["grants"]) if staff else [],
        "public_site_url": settings.PUBLIC_SITE_URL,
    }
