from django.http import HttpResponseNotFound


class LocalOnlyMiddleware:
    """Keep the intentionally vulnerable training app reachable only from localhost."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.META.get("REMOTE_ADDR") not in {"127.0.0.1", "::1"}:
            return HttpResponseNotFound()
        return self.get_response(request)
