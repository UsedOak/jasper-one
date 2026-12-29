CSP = (
    "default-src 'self'; frame-ancestors 'none'; object-src 'none'; "
    "worker-src 'self'; base-uri 'none'; form-action 'self'"
)


class Headers:
    def __init__(self, get_response):
        self.get_response = get_response

    @staticmethod
    def _early(detail):
        from django.http import JsonResponse

        response = JsonResponse({"detail": detail}, status=413)
        response["Content-Security-Policy"] = CSP
        response["Cache-Control"] = "no-store"
        return response

    def __call__(self, request):
        # Validate Host before static files or upload limits can short-circuit CommonMiddleware.
        request.get_host()
        from core.platform.release import ready
        if request.path != "/healthz" and not ready():
            from django.http import JsonResponse
            return JsonResponse({"detail":"Installation verification pending."},status=503)
        if request.path.startswith("/api/admin/") and request.path.rsplit("/",1)[-1] in ("maintenance","recovery","platform","destination","network"):
            size=request.META.get("CONTENT_LENGTH") or "0"
            if not size.isdigit() or len(size)>5 or int(size)>8192:
                return self._early("Operation request exceeds 8 KiB.")
        if request.path in ("/api/profile", "/api/password", "/api/admin/manage"):
            size = request.META.get("CONTENT_LENGTH") or "0"
            if not size.isdigit() or len(size)>9 or int(size)>5*1024*1024:
                return self._early("Maximum photo size is 4 MiB.")
        if request.path == "/api/admin/integrations" and request.method == "POST":
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 6 or int(size) > 16384:
                return self._early("Setup requires a body up to 16 KiB.")
        if request.path in ("/api/notifications", "/api/notifications/preferences", "/api/notifications/subscriptions") and request.method == "POST":
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 5 or int(size) > 8192:
                return self._early("Notification requests are limited to 8 KiB.")
        if request.path in ("/api/search", "/api/search/library") and request.method == "POST":
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 5 or int(size) > 8192:
                return self._early("Search requests are limited to 8 KiB.")
        if request.path == "/api/credentials" and request.method == "POST":
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 6 or int(size) > 65536:
                return self._early("Credential vault requests are limited to 64 KiB.")
        if request.path == "/api/equipment/vault":
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 9 or int(size) > 12 << 20:
                return self._early("Maximum configuration size is 8 MiB.")
        if request.path == "/api/business/settings" and request.method == "POST":
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 7 or int(size) > 256 * 1024:
                return self._early("Settings requests are limited to 256 KiB.")
        if request.path == "/api/exports/download" and request.method == "POST":
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 5 or int(size) > 8192:
                return self._early("Export requests are limited to 8 KiB.")
        if request.path in ("/api/files/upload","/api/finance/receipt"):
            size = request.META.get("CONTENT_LENGTH") or ""
            if not size.isdigit() or len(size) > 9 or int(size) > 65 << 20:
                return self._early("Upload requires a length and a file up to 64 MiB.")
        response = self.get_response(request)
        response["Content-Security-Policy"] = CSP
        if request.path == "/sw.js":
            response["Content-Type"] = "text/javascript; charset=utf-8"
            response["Cache-Control"] = "no-cache"
        elif request.path.startswith("/brand/icon/") and response.status_code == 200:
            response["Cache-Control"] = "public, no-cache, must-revalidate"
        elif request.path == "/manifest.webmanifest":
            response["Content-Type"] = "application/manifest+json"
            response["Cache-Control"] = "no-cache"
        elif request.path.startswith("/assets/") and response.status_code == 200:
            response["Cache-Control"] = "public, max-age=31536000, immutable"
        elif request.path.startswith("/icons/") and response.status_code == 200:
            response["Cache-Control"] = "public, max-age=86400"
        elif not (
            request.path == "/api/brand/logo"
            and response.get("Cache-Control") == "public, max-age=31536000, immutable"
        ):
            response["Cache-Control"] = "no-store"
        return response


class Access:
    """Recheck the server-side session against the account on every request."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.contrib.auth import logout
        from django.http import JsonResponse
        from foundation.policy import personal, is_owner, can_use_vault
        from foundation.ledger import record_history
        from .models import Event
        user = request.user
        from django.conf import settings
        path = request.path
        from .activation import pending
        request.setup_only = path != "/healthz" and pending()
        if settings.MODE == "production" and not request.setup_only and path in ("/admin/development", "/api/admin/development"):
            return JsonResponse({"detail": "Unavailable."}, status=404)
        if request.setup_only and path not in {
            "/api/admin/activate", "/admin/network", "/api/admin/network",
            "/", "/healthz", "/api/session", "/api/login", "/api/logout", "/api/password",
            "/api/brand", "/api/brand/logo", "/api/profile", "/api/business/calendar",
            "/business/settings", "/api/business/settings", "/api/business/settings/logo",
            "/api/business/settings/history", "/api/business/settings/export",
            "/admin/recovery", "/api/admin/recovery", "/api/admin/destination",
            "/admin", "/system", "/api/admin/platform", "/admin/audit", "/api/admin/audit",
        } and not path.startswith(("/api/business/settings/logo/", "/api/photo/")):
            return JsonResponse({"detail": "Unavailable during setup."}, status=403)
        if user.is_authenticated:
            if not personal(user) or request.session.get("generation") != user.account.generation:
                logout(request)
                user = request.user
            elif user.account.required and path.startswith("/api/") and path not in (
                "/api/session", "/api/logout", "/api/password"
            ):
                return JsonResponse({"detail": "Change your password first."}, status=403)
        if user.is_authenticated and (
            (path in ("/reports", "/business/settings") and not is_owner(user))
            or (path == "/vault" and not can_use_vault(user))
        ):
            from django.http import HttpResponseRedirect
            return HttpResponseRedirect("/")
        if path.startswith(("/admin", "/system", "/api/admin", "/api/files/storage")) and not is_owner(user):
            if user.is_authenticated:
                record_history(Event, actor=user.pk, target=user.account.pk, action="admin.denied")
            return JsonResponse({"detail": "Access denied."}, status=403)
        return self.get_response(request)
