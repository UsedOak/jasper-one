class Headers:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Validate Host before static files or upload limits can short-circuit CommonMiddleware.
        request.get_host()
        if request.path == "/api/equipment/vault":
            from django.http import JsonResponse
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 9 or int(size) > 12 << 20:
                return JsonResponse({"detail": "Maximum configuration size is 8 MiB."}, status=413)
        if request.path == "/api/files/upload":
            from django.http import JsonResponse
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 9 or int(size) > 65 << 20:
                return JsonResponse({"detail": "Upload requires a length and a file up to 64 MiB."}, status=413)
        response = self.get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; "
            "base-uri 'none'; form-action 'self'"
        )
        response["Cache-Control"] = "no-store"
        return response
