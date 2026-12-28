"""Exact host admission, scoped to one request across all Gunicorn workers."""

from django.conf import settings
from django.db import DatabaseError, transaction
from django.http.request import split_domain_port
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from foundation.ledger import record_history
from foundation.policy import Administration, is_owner
from .accounts import locked
from .hosts import domain_name, HostList, admitted
from .models import Event, NetworkRevision, IntegrationSetting
from .hosts import PROVIDERS, provider_domain, validate_sites
from .endpoints import approved, matches


def snapshot():
    row = NetworkRevision.objects.order_by("-revision").first()
    return (row.revision, row.domains) if row else (0, [])


def authorized(domain):
    try:
        name = domain_name(domain)
        _, names = snapshot()
        return isinstance(names, list) and name in names
    except (ValueError, DatabaseError):
        return False


class NetworkAccess:
    """Django still validates the original Host, including on redirects and static files."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        domain, _ = split_domain_port(request.META.get("HTTP_HOST", ""))
        extra = None
        if (isinstance(settings.ALLOWED_HOSTS, HostList)
                and domain and domain not in settings.ALLOWED_HOSTS and authorized(domain)):
            extra = domain
        token = admitted.set(extra)
        try:
            return self.get_response(request)
        finally:
            admitted.reset(token)


def save_revision(revision, domains, account=None, *, providers=None):
    event = record_history(Event, action="network.changed",
                           actor=account.user_id if account else None,
                           target=account.pk if account else None)
    NetworkRevision.objects.create(revision=revision + 1, domains=domains, providers=providers or {}, event=event)


def verify_change(domain, adding):
    from .urls import health
    from django.http import HttpRequest
    from django.core.exceptions import DisallowedHost
    probe = HttpRequest()
    probe.method = "GET"
    probe.META["HTTP_HOST"] = domain
    def check(request):
        request.get_host()
        return health(request).status_code == 200
    try:
        passed = NetworkAccess(check)(probe)
        if not adding or not passed:
            return False
    except DisallowedHost:
        if adding:
            return False
    probe.META["HTTP_HOST"] = settings.ALLOWED_HOSTS[0]
    return NetworkAccess(check)(probe)


@api_view(["GET", "POST"])
@permission_classes([Administration])
@transaction.atomic
def network(request):
    if request.method == "POST":
        account = locked(request)
        if not is_owner(account.user):
            raise PermissionDenied()
    row = NetworkRevision.objects.order_by("-revision").first()
    revision, domains, sites = (row.revision, row.domains, dict(row.providers)) if row else (0, [], {})
    fixed = settings.ALLOWED_HOSTS[:]
    current, _ = split_domain_port(request.get_host())
    if request.method == "POST":
        data = request.data
        if not isinstance(data, dict) or data.get("action") not in ("add", "remove") or data.get("confirm") is not True:
            return Response({"detail": "Confirm the domain change."}, status=400)
        if type(data.get("revision")) is not int or data["revision"] != revision:
            return Response({"detail": "Domains changed. Reload and review the list."}, status=409)
        adding = data["action"] == "add"
        key = data.get("provider")
        updated = domains
        if "provider" in data:
            if key not in PROVIDERS:
                return Response({"detail": "Unknown provider."}, status=400)
            try:
                name = provider_domain(data.get("domain"))
            except ValueError:
                return Response({"detail": "Enter an exact HTTPS hostname without a port, credentials or path."}, status=400)
            previous = approved(sites, key)
            if (adding and name == previous) or (not adding and name != previous):
                return Response({"detail": "Review the current provider address."}, status=409)
            saved = IntegrationSetting.objects.filter(provider=key).first()
            if saved and saved.version:
                from .integrations import unseal
                from cryptography.exceptions import InvalidTag
                try:
                    profile = unseal(saved)
                    values = profile["settings"]
                except (InvalidTag, KeyError, ValueError, OSError, TypeError):
                    return Response({"detail": "Recover protected settings before changing this address."}, status=409)
                if values:
                    # Upgrades can explicitly reclaim the exact previously verified origin.
                    if previous or not adding or not matches(values, "https://" + name):
                        return Response({"detail": "Clear this provider's saved credentials in Integrations before changing its address."}, status=409)
                    if profile.get("verified") or profile.get("monitor"):
                        sites.setdefault("legacy", {}).setdefault(key, name)
            if adding:
                sites[key] = name
            else:
                sites.pop(key, None)
        else:
            try:
                name = domain_name(data.get("domain"))
            except ValueError:
                return Response({"detail": "Use a hostname like office.example.com without a scheme, port or path."}, status=400)
            if name in fixed or name == current:
                return Response({"detail": "Keep server-managed addresses and the current sign-in address."}, status=400)
            if adding == (name in domains):
                return Response({"detail": "This domain is already allowed or no longer listed."}, status=409)
            updated = sorted(domains + [name]) if adding else [d for d in domains if d != name]
        try:
            validate_sites(fixed + updated, sites)
        except ValueError:
            return Response({"detail": "Use separate hostnames for Jasper One, Inkvoice and DocuSeal."}, status=400)
        save_revision(revision, updated, account, providers=sites)
        if not (verify_change(fixed[0], True) if key else verify_change(name, adding)):
            transaction.set_rollback(True)
            return Response({"detail": "Local health check failed. The previous list was kept."}, status=503)
        revision, domains = revision + 1, updated
    return Response(dict(revision=revision, domains=domains, fixed=fixed, current=current,
                         providers={k: approved(sites, k) for k in PROVIDERS}))
