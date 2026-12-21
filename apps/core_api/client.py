"""Server-side client for the core internal API (/api/internal/v1). Tokens live only in the Django
session (Redis); the browser never sees them. A 401 triggers one refresh, then the session ends."""

import httpx
from django.conf import settings

SESSION_KEY = "core_tokens"


class CoreError(Exception):
    def __init__(self, status, message, details=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details or {}


class NotAuthenticated(CoreError):
    pass


def _transport():
    """Overridden in tests with httpx.MockTransport."""
    return None


# One client per process: httpx.Client is thread-safe and pools connections, so a console page that
# makes several API calls (or /me + data) reuses the TCP connection to the core instead of paying a
# handshake per call. Headers (Authorization, X-Request-ID) stay per-request. The client is rebuilt
# only when the transport changes (tests swap in a fresh MockTransport per case).
_client = None
_client_transport = object()


def _http():
    global _client, _client_transport
    transport = _transport()
    if _client is None or transport is not _client_transport:
        if _client is not None:
            _client.close()
        _client = httpx.Client(
            base_url=settings.CORE_API_URL,
            timeout=settings.CORE_API_TIMEOUT,
            transport=transport,
        )
        _client_transport = transport
    return _client


def _raise_for(response):
    if response.status_code < 400:
        return
    try:
        error = response.json().get("error", {})
    except ValueError:
        error = {}
    message = error.get("message") or "خطا در ارتباط با سرور اصلی."
    cls = NotAuthenticated if response.status_code == 401 else CoreError
    raise cls(response.status_code, message, error.get("details"))


def login(request, phone, password):
    http = _http()
    response = http.post(
        "/auth/token", json={"phone": phone, "password": password}, headers=_forward_headers(request)
    )
    _raise_for(response)
    request.session.cycle_key()  # new session id at privilege change
    request.session[SESSION_KEY] = response.json()


def request_login_code(request, phone):
    """Admin-panel OTP step 1: ask the core to SMS a 6-digit code to a staff phone."""
    response = _http().post(
        "/auth/otp/request", json={"phone": phone}, headers=_forward_headers(request)
    )
    _raise_for(response)
    return response.json()


def login_with_code(request, phone, code):
    """Admin-panel OTP step 2: a correct code stores the same JWT pair as password login."""
    http = _http()
    response = http.post(
        "/auth/otp/verify", json={"phone": phone, "code": code}, headers=_forward_headers(request)
    )
    _raise_for(response)
    request.session.cycle_key()  # new session id at privilege change
    request.session[SESSION_KEY] = response.json()


def logout(request):
    request.session.flush()


def _forward_headers(request):
    headers = {}
    if request_id := request.headers.get("X-Request-ID"):
        headers["X-Request-ID"] = request_id
    # The staff member's address, as set by our Nginx; the core trusts it only from the private network,
    # so per-IP limits and the audit log see the person, not this container.
    if real_ip := request.headers.get("X-Real-IP"):
        headers["X-Real-IP"] = real_ip
    return headers


def _refresh(request, http):
    tokens = request.session.get(SESSION_KEY) or {}
    response = http.post("/auth/refresh", json={"refresh": tokens.get("refresh", "")})
    if response.status_code != 200:
        request.session.flush()
        _raise_for(response)
    request.session[SESSION_KEY] = response.json()


def call(request, method, path, **kwargs):
    """JSON request as the signed-in staff member; returns the decoded body (or None for 204)."""
    if not request.session.get(SESSION_KEY):
        raise NotAuthenticated(401, "ابتدا وارد شوید.")
    http = _http()
    for attempt in (1, 2):
        access = request.session[SESSION_KEY]["access"]
        headers = {"Authorization": f"Bearer {access}", **_forward_headers(request)}
        response = http.request(method, path, headers=headers, **kwargs)
        if response.status_code == 401 and attempt == 1:
            _refresh(request, http)
            continue
        break
    if response.status_code == 401:
        request.session.flush()
    _raise_for(response)
    return response.json() if response.content else None


def get(request, path, **params):
    return call(request, "GET", path, params={k: v for k, v in params.items() if v not in (None, "")})


def download(request, path, **params):
    """A file from the core (finance exports): (content, content type, Content-Disposition)."""
    if not request.session.get(SESSION_KEY):
        raise NotAuthenticated(401, "ابتدا وارد شوید.")
    query = {k: v for k, v in params.items() if v not in (None, "")}
    http = _http()
    for attempt in (1, 2):
        headers = {
            "Authorization": f"Bearer {request.session[SESSION_KEY]['access']}",
            **_forward_headers(request),
        }
        response = http.get(path, params=query, headers=headers)
        if response.status_code == 401 and attempt == 1:
            _refresh(request, http)
            continue
        break
    _raise_for(response)
    return (
        response.content,
        response.headers.get("content-type", ""),
        response.headers.get("content-disposition", ""),
    )
