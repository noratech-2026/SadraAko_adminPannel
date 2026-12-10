class NoCacheStaticMiddleware:
    """Development only: static files are revalidated on every load (304 when unchanged), so a browser never
    keeps running an old script or stylesheet after an edit. Production uses content-hashed names instead."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/static/"):
            response["Cache-Control"] = "no-cache"
        return response
