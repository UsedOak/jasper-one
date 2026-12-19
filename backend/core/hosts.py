"""Exact development hosts. Shared by service startup and installer preflight."""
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
