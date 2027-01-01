from foundation.ledger import record_history
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import transaction, DatabaseError
from django.http import JsonResponse, HttpResponse
from configuration import icons
from django.middleware.csrf import get_token
from django.urls import path
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .activation import activate
from .network import network
from .models import Attempt, Event
from customers.intelligence import intelligence
from customers.knowledge import knowledge
from customers.timeline import timeline
from customers.api import customers, people, search
from customers.merges import merge
from files import api as files
from equipment.api import equipment
from equipment.vault import vault
from credentials.api import credentials_endpoint, credentials_options


@require_GET
def index(request):
    html = (settings.WHITENOISE_ROOT / "index.html").read_text()
    return HttpResponse(html.replace("?v=install-brand", "?v=" + icons.revision()))


@require_GET
def health(request):
    from core.platform.release import ready
    if not ready(probe=True):
        return JsonResponse({"ready": False}, status=503)
    try:
        Event.objects.exists()
    except DatabaseError:
        return JsonResponse({"ready": False}, status=503)
    return JsonResponse({"ready": True})


@require_GET
def session(request):
    return session_data(request)


def session_data(request):
    authorized = personal(request.user)
    return JsonResponse({**({"production": True, "setup": request.setup_only} if settings.MODE == "production" else {}),
                         "csrf": get_token(request),
                         "user": request.user.username if authorized else None,
                         "account": accounts.mine(request.user.account) if authorized else None})


@sensitive_post_parameters()
@require_POST
@transaction.atomic
def sign_in(request):
    name = User.normalize_username(request.POST.get("username", "").strip())
    if len(name) > 150 or "\x00" in name:
        name = ""
    identity = User.objects.filter(username=name).values("username", "account__id").first()
    canonical = identity["username"] if identity else None
    password = request.POST.get("password", "")
    now = timezone.now()
    cutoff = now - timedelta(minutes=10)
    Attempt.objects.filter(start__lte=cutoff).delete()
    limits = [("address", request.META["REMOTE_ADDR"], 20),
              ("account", (canonical or name).casefold(), 5)]
    counters = []
    for kind, value, maximum in limits:
        key = salted_hmac(kind, value, algorithm="sha256").hexdigest()
        counter, _ = Attempt.objects.select_for_update().get_or_create(
            bucket=key, defaults={"start": now})
        if counter.failures >= maximum:
            return JsonResponse({"detail": "Try again in ten minutes."}, status=429)
        counters.append(counter)
    user = None
    if 0 < len(name) <= 150 and 0 < len(password) <= 1024:
        user = authenticate(request, username=name, password=password)
    if not personal(user):
        for counter in counters:
            counter.failures += 1
            counter.save(update_fields=["failures"])
        record_history(Event, action="login.denied", target=identity["account__id"] if identity else None)
        return JsonResponse({"detail": "Sign-in failed. Check your credentials."}, status=403)
    counters[1].delete()
    login(request, user)
    record_history(Event, action="login", actor=user.pk, target=user.account.pk)
    return session_data(request)


def _sign_out_device(request):
    data = None
    if request.content_type == "application/json":
        try:
            raw = request.body
            if 0 < len(raw) <= 4096:
                import json

                data = json.loads(raw)
        except (ValueError, UnicodeError):
            data = None
    if isinstance(data, dict) and set(data) <= {"subscription", "endpoint"}:
        return data.get("subscription"), data.get("endpoint")
    if data is None and request.method == "POST":
        return request.POST.get("subscription"), request.POST.get("endpoint")
    return None, None


@require_POST
@transaction.atomic
def sign_out(request):
    if request.user.is_authenticated:
        from notifications.push import sign_out_push

        subscription, endpoint = _sign_out_device(request)
        sign_out_push(
            request.user.account,
            subscription_id=subscription,
            endpoint=endpoint,
            actor=request.user,
        )
        record_history(Event, action="logout", actor=request.user.pk, target=request.user.account.pk)
        logout(request)
    return session_data(request)


from foundation.suggestions import suggest
from foundation.search import search as universal
from foundation.search_library import search_library
from foundation.overview import dashboard
from finance import api as finance_api
from foundation.reporting import report_endpoint, report_history_endpoint
from foundation.exporting import export_preview_endpoint, export_download_endpoint
from foundation.policy import BusinessAccess, personal, is_owner
from notifications.alerts import alerts_endpoint
from notifications.center import notifications_endpoint, notifications_summary
from notifications.preferences import notifications_preferences
from notifications.push import notifications_subscriptions
from . import accounts, integrations, connections
from .inbox import inbox
from .provider_sync import links
from .agreement_titles import agreements
from .billing_sync import workspace as provider_workspace
from rest_framework.decorators import permission_classes


@api_view(["GET"])
@permission_classes([BusinessAccess])
def overview(request):
    data = dashboard()
    if not is_owner(request.user):
        # New diagnostic fields stay private unless explicitly projected.
        business = ("service", "actions", "projects", "sales", "customers", "equipment", "today",
                    "fileCount", "dueCount", "due", "recent", "alerts", "alertCount", "actionCenter")
        data = {field: data[field] for field in business}
    return Response(data)


from projects.api import projects
from projects.previews import image as website_preview

from workflows.api import endpoint
from service.api import endpoint as service_endpoint
from configuration import api as configuration
from configuration import record_api
from core.platform import api as platform_api
from core.platform.maintenance import maintenance
from core.platform.release import development
from core.platform.recovery import recovery
from core.platform.destination import destination
urlpatterns = [
    path("api/admin/activate", activate),
    path("admin/network", index), path("api/admin/network", network),
    path("admin/development", index),
    path("api/admin/development", development),
    path("admin/recovery", index),
    path("api/admin/recovery", recovery),
    path("api/admin/destination", destination),
    path("admin/maintenance", index),
    path("api/admin/maintenance", maintenance),
    path("admin/audit", index),
    path("api/admin/platform", platform_api.diagnostics),
    path("api/admin/audit", platform_api.audit),
    path("correspondence", index),
    path("service", index),
    path("service/new", index),
    path("service/<uuid:record_id>", lambda request, record_id: index(request)),
    path("api/service", service_endpoint),
    path("api/inbox", inbox),
    path("api/customer-sync/<uuid:key>", provider_workspace),
    path("api/customer-agreements/<uuid:key>", agreements),
    path("api/provider-links/<str:name>/<uuid:key>", links),
    path("oauth/google", connections.callback),
    path("admin", index), path("profile", index),     path("notifications", index),
    path("notifications/settings", index),
    path("admin/integrations", index), path("api/admin/integrations", integrations.setup),
    path("api/admin/accounts", accounts.directory),
    path("api/admin/manage", accounts.manage),
    path("api/admin/history/<uuid:key>", accounts.history),
    path("api/profile", accounts.profile), path("api/password", accounts.password),
    path("api/photo/<uuid:key>", accounts.photo),
    path("business",index),path("api/workflows",endpoint),
    path("vault", index),
    path("search", index),
    path("work", index),
    path("api/search/library", search_library),
    path("reports", index),
    path("api/finance", finance_api.finance),
    path("api/finance/receipt", finance_api.upload),
    path("api/finance/receipt/<uuid:revision>", finance_api.receipt),
    path("api/reports", report_endpoint),
    path("api/reports/history", report_history_endpoint),
    path("api/exports/preview", export_preview_endpoint),
    path("api/exports/download", export_download_endpoint),
    path("business/settings", index),
    path("api/business/settings", configuration.settings_endpoint),
    path("api/business/settings/logo", configuration.logo_upload),
    path("api/business/settings/logo/<uuid:key>", configuration.logo_version),
    path("api/business/settings/history", configuration.history),
    path("api/business/settings/export", configuration.export),
    path("api/business/service-defaults", configuration.service_defaults),
    path("api/business/calendar", configuration.calendar_info),
    path("api/business/records/<str:scope>/<str:record_id>", record_api.record_values),
    path("manifest.webmanifest", icons.manifest),
    path("brand/icon/<str:key>.png", icons.icon),
    path("api/brand", configuration.brand),
    path("api/brand/logo", configuration.brand_logo),
    path("api/projects",projects),
    path("api/projects/preview/<uuid:key>/<int:revision>", website_preview),
    path("projects",index),
    path("websites", index),
    path("websites/new", index),
    path("websites/<uuid:key>", lambda request, key: index(request)),
    path("projects/websites", index),
    path("projects/websites/new", index),
    path("projects/websites/<uuid:key>", lambda request, key: index(request)),
    path("projects/<uuid:project_id>",lambda request,project_id:index(request)),
    path("api/suggest",suggest),
    path("api/search", universal),
    path("equipment", index),
    path("equipment/<uuid:key>", lambda request, key: index(request)),
    path("api/equipment", equipment), path("api/equipment/vault", vault),
    path("api/credentials", credentials_endpoint),
    path("api/credentials/options", credentials_options),
    path("files", index), path("forms", index),
    path("api/files", files.browse), path("api/files/<uuid:key>", files.browse),
    path("api/files/<uuid:key>/<int:number>/<str:mode>", files.content),
    path("api/files/upload", files.upload), path("api/files/change", files.change),
    path("api/files/storage", files.stats), path("api/files/package", files.package),
    path("opportunities", index), path("customers", index), path("customers/<uuid:customer_id>", lambda request, customer_id: index(request)),
    path("api/customers/search", search),
    path("api/people", people), path("api/customers", customers),
    path("api/customers/<uuid:customer_id>", customers),
    path("api/customers/<uuid:customer_id>/intelligence", intelligence),
    path("api/customers/<uuid:customer_id>/knowledge", knowledge),
    path("api/customers/<uuid:customer_id>/timeline", timeline),
    path("api/customers/<uuid:customer_id>/merge", merge),
    path("api/customers/<uuid:customer_id>/<str:group>", customers),
    path("api/customers/<uuid:customer_id>/<str:group>/<uuid:child_id>", customers),
    path("", index), path("system", index), path("healthz", health),
    path("api/session", session), path("api/login", sign_in),
    path("api/logout", sign_out), path("api/overview", overview),
    path("api/alerts", alerts_endpoint),
    path("api/notifications", notifications_endpoint),
    path("api/notifications/summary", notifications_summary),
    path("api/notifications/preferences", notifications_preferences),
    path("api/notifications/subscriptions", notifications_subscriptions),
]
