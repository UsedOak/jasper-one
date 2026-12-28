"""Provider destinations are independent of Django's inbound host list."""
from .hosts import PROVIDERS, provider_domain
from .models import NetworkRevision


def configured():
    row = NetworkRevision.objects.order_by("-revision").values_list("providers", flat=True).first()
    return row or {}


def approved(sites, key):
    if key not in PROVIDERS:
        return ""
    host = sites.get(key)
    try:
        return host if host == provider_domain(host) else ""
    except ValueError:
        return ""


def origin(provider):
    host = approved(configured(), provider)
    return "https://" + host if host else ""


def matches(values, site):
    return bool(site and isinstance(values, dict) and values.get("base") in (site, site + "/"))
