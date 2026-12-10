from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import redirect

from apps.core_api import client

PUBLIC_PREFIXES = ("/login", "/static/", "/health")


class StaffSessionMiddleware:
    """Every console request loads the signed-in staff member from the core (`/me`), so a disabled
    account, a role change or a session reset takes effect on the very next click."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.staff = None
        if not request.path.startswith(PUBLIC_PREFIXES):
            had_session = bool(request.session.get(client.SESSION_KEY))
            try:
                request.staff = client.get(request, "/me")
            except client.NotAuthenticated:
                if had_session:
                    messages.info(request, "نشست شما پایان یافته یا لغو شده است؛ دوباره وارد شوید.")
                login_url = "/login?" + urlencode({"next": request.get_full_path()})
                if request.htmx:
                    response = redirect(login_url)
                    response["HX-Redirect"] = login_url
                    return response
                return redirect(login_url)
        return self.get_response(request)
