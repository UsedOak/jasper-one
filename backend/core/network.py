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
from .models import Event, NetworkRevision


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


def save_revision(revision, domains, account=None):
    event = record_history(Event, action="network.changed",
                           actor=account.user_id if account else None,
                           target=account.pk if account else None)
    NetworkRevision.objects.create(revision=revision + 1, domains=domains, event=event)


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
    revision, domains = snapshot()
    fixed = settings.ALLOWED_HOSTS[:]
    current, _ = split_domain_port(request.get_host())
    if request.method == "POST":
        data = request.data
        if not isinstance(data, dict) or data.get("action") not in ("add", "remove") or data.get("confirm") is not True:
            return Response({"detail": "Confirm the domain change."}, status=400)
        if type(data.get("revision")) is not int or data["revision"] != revision:
            return Response({"detail": "Domains changed. Reload and review the list."}, status=409)
        try:
            name = domain_name(data.get("domain"))
        except ValueError:
            return Response({"detail": "Use a hostname like office.example.com without a scheme, port or path."}, status=400)
        adding = data["action"] == "add"
        if name in fixed or name == current:
            return Response({"detail": "Keep server-managed addresses and the current sign-in address."}, status=400)
        if adding == (name in domains):
            return Response({"detail": "This domain is already allowed or no longer listed."}, status=409)
        updated = sorted(domains + [name]) if adding else [d for d in domains if d != name]
        save_revision(revision, updated, account)
        if not verify_change(name, adding):
            transaction.set_rollback(True)
            return Response({"detail": "Local health check failed. The previous list was kept."}, status=503)
        revision, domains = revision + 1, updated
    return Response(dict(revision=revision, domains=domains, fixed=fixed, current=current))
