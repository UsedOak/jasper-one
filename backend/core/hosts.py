"""Exact server hosts. Shared by service startup and installer preflight."""
from contextvars import ContextVar
import logging
import re
import sys
from pathlib import Path

LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


class HostSafeFormatter(logging.Formatter):
    """Keep a rejection count without emitting the supplied host or traceback."""

    def format(self, record):
        if record.name == "django.security.DisallowedHost":
            return "Rejected invalid HTTP Host header"
        return super().format(record)


def allowed_hosts(base, extra_file=None):
    entries = base.split(",")
    if extra_file:
        entries.extend(line for line in Path(extra_file).read_text(encoding="ascii").splitlines()
                       if line.strip() and not line.lstrip().startswith("#"))
    result = []
    for value in entries:
        host = value.strip().lower()
        if len(host) > 253 or not all(LABEL.fullmatch(label) for label in host.split(".")):
            raise RuntimeError("Expected explicit hostnames without schemes, ports or wildcards.")
        if host not in result:
            result.append(host)
    return result


if __name__ == "__main__":
    allowed_hosts(*sys.argv[1:])


def domain_name(value):
    """One fully qualified ASCII hostname, never a pattern, port, IP or URL."""
    if not isinstance(value, str) or not value.isascii() or any(c.isspace() for c in value):
        raise ValueError
    name = value.lower()
    parts = name.split(".")
    if (len(name) > 253 or len(parts) < 2 or not parts[-1][0:1].isalpha()
            or any(not LABEL.fullmatch(part) for part in parts)):
        raise ValueError
    return name


admitted = ContextVar("request_domain", default=None)


class HostList(list):
    """Keep permanent entries immutable during requests. Never mutate global settings."""
    def __iter__(self):
        yield from super().__iter__()
        extra = admitted.get()
        if extra:
            yield extra


PROVIDERS = ("inkvoice", "docuseal")


def provider_domain(value):
    if not isinstance(value, str) or not value.isascii():
        raise ValueError
    address = value.lower()
    if address.startswith("https://"):
        address = address[8:].removesuffix("/")
    name = domain_name(address)
    if name.endswith((".localhost",)) or name in (
        "gmail.googleapis.com", "oauth2.googleapis.com", "accounts.google.com",
    ):
        raise ValueError
    return name


def validate_sites(domains, sites):
    assigned = set(domains)
    for key in PROVIDERS:
        host = sites.get(key)
        if host is None:
            continue
        if host != provider_domain(host) or host in assigned:
            raise ValueError
        assigned.add(host)
