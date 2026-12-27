"""Fixed operations. The web role never receives service control or command execution."""

import sys
import subprocess
import json
import re
from importlib import metadata
from pathlib import Path
from uuid import uuid4
from datetime import timedelta, datetime

from django.conf import settings
from django.core import signing
from django.db import connection, transaction, IntegrityError
from django.utils.timezone import now
from django.views.decorators.debug import sensitive_post_parameters
from foundation.ledger import platform_event
from foundation.policy import Administration, Conflict, is_owner
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from ..accounts import locked
from ..integrations import reauthenticate
from ..models import Observation, Operation
from . import health

TARGET = "database-retest"
FEED = Path("/etc/jasper-one/advisories.json")
SOURCES = {"debian": "DSA", "ubuntu": "USN", "python": "PYSEC", "npm": "GHSA"}
PACKAGES = ["postgresql-18", "openssl", "nodejs", "restic", "systemd", "python3.14"]


def inventory():
    items = []

    def add(group, name, pin, installed):
        items.append(dict(group=group, name=name, pin=pin, installed=installed))

    add("runtime", "Python", "3.14", sys.version.split()[0])
    with connection.cursor() as cursor:
        cursor.execute("SHOW server_version")
        add("runtime", "PostgreSQL", "18", cursor.fetchone()[0].split()[0])
    root = settings.ROOT
    for line in (root / "backend/requirements.txt").read_text().splitlines():
        if "==" not in line or line.startswith("#"):
            continue
        name, pin = line.split("==", 1)
        name = name.split("[")[0]
        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            installed = None
        add("python", name, pin.strip(), installed)
    lock = json.loads((root / "frontend/package-lock.json").read_text())["packages"]
    for key, package in lock.items():
        if key and "version" in package:
            add("npm", key.split("node_modules/")[-1], package["version"], None)
    try:
        data = subprocess.run(
            ["/usr/bin/dpkg-query", "-W", "-f=${Package} ${Version}\\n", *PACKAGES],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        ).stdout
        local = dict(line.split(" ", 1) for line in data.splitlines())
    except (OSError, subprocess.TimeoutExpired, ValueError):
        local = {}
    for name in PACKAGES:
        add("os", name, None, local.get(name))
    return items


def evaluate(items, feed):
    # Require an exact reviewed installed-version match. Never compare distro versions as upstream semver.
    by_key = {(r["group"], r["name"], r["installed"] or r["pin"]): r for r in items}
    for entry in feed:
        item = by_key.get((entry["group"], entry["name"], entry["version"]))
        source = entry["source"]
        candidate = entry["candidate"]
        if not item or source not in SOURCES or not entry["version"]:
            continue
        if source not in (
            ("debian", "ubuntu") if item["group"] == "os" else (item["group"],)
        ):
            continue
        if (
            entry["compatible"] is not True
            or entry["stable"] is not True
            or not re.fullmatch(r"[0-9][\w.+:~-]{0,70}", candidate)
            or re.search(r"alpha|beta|rc\d*|preview|dev|~|\d[ab]\d", candidate, re.I)
        ):
            continue
        if not re.fullmatch(SOURCES[source] + r"-[A-Za-z0-9-]{1,55}", entry["notice"]):
            continue
        if entry["severity"] not in ("critical", "high", "moderate", "low", "unknown"):
            continue
        item.update(
            candidate=candidate,
            notice=entry["notice"],
            severity=entry["severity"],
            source=source,
        )
    return items


def advisories():
    items = inventory()
    try:
        if FEED.stat().st_size > 1024 * 1024:
            raise ValueError
        feed = json.loads(FEED.read_text())
        observed = datetime.fromisoformat(feed["observed"])
        if not timedelta(0) <= now() - observed < timedelta(days=7):
            raise ValueError
        return "verified", dict(
            observed=observed.isoformat(), items=evaluate(items, feed["entries"])
        )
    except (OSError, KeyError, TypeError, ValueError):
        return "offline", dict(items=items)


def evidence():
    row = Observation.objects.filter(pk="database").first()
    if not health.current(row, 15):
        raise Conflict("Refresh system checks before confirmation.")
    return row.attempted.isoformat()


def queue(account, data, target, stamp):
    if (
        not isinstance(data, dict)
        or set(data) != {"confirmation", "ticket", "password"}
        or not all(isinstance(v, str) for v in data.values())
        or data["confirmation"] != target
    ):
        raise ValidationError("Confirm the exact operation.")
    try:
        claims = signing.loads(data["ticket"], salt="platform.confirm", max_age=120)
    except (signing.BadSignature, TypeError, AttributeError):
        raise Conflict("Review the operation again.") from None
    if claims[1:] != [str(account.pk), account.generation, target, stamp]:
        raise Conflict("Evidence changed.")
    rejected = reauthenticate(account.user, data["password"])
    if rejected is not None:
        return rejected
    try:
        job = Operation.objects.create(
            pk=claims[0],
            target=target,
            actor=account.user,
            generation=account.generation,
        )
    except IntegrityError:
        raise Conflict("Operation already requested.") from None
    platform_event(account.user, job.pk, target, "queued")
    return Response({"id": job.pk}, status=202)


def ticket(account, target, stamp):
    return signing.dumps(
        [str(uuid4()), str(account.pk), account.generation, target, stamp],
        salt="platform.confirm",
    )


@sensitive_post_parameters()
@api_view(["GET", "POST"])
@permission_classes([Administration])
@transaction.atomic
def maintenance(request):
    if request.method == "GET":
        row = Observation.objects.filter(name="packages").first()
        return Response(
            dict(
                at=row and row.attempted,
                success=row and row.success,
                status=row.status if health.current(row, 1500) else "unknown",
                inventory=row.facts if row else {},
                cached=row.reliable if row and row.status != "verified" else {},
                runs=list(
                    Operation.objects.filter(target=TARGET)
                    .order_by("-created")
                    .values("id", "updated", "state")[:8]
                ),
            )
        )
    account = locked(request)
    if not is_owner(account.user):
        raise PermissionDenied()
    if request.data == {"preview": TARGET}:
        stamp = evidence()
        return Response(dict(ticket=ticket(account, TARGET, stamp), at=stamp))
    return queue(account, request.data, TARGET, evidence())


@transaction.atomic
def claim(target):
    job = (
        Operation.objects.select_for_update()
        .filter(state="queued", target=target)
        .first()
    )
    if not job:
        return
    if (
        not is_owner(job.actor)
        or job.generation != job.actor.account.generation
        or now() - job.created > timedelta(minutes=5)
    ):
        health.finish(job, "denied")
        return
    job.state = "running"
    job.save(update_fields=["state", "updated"])
    platform_event(job.actor, job.pk, target, "running")
    return job


def retest():
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
        return cur.fetchone() == (1,)


def run():
    job = claim(TARGET)
    if job:
        try:
            state = (
                "verified"
                if retest() and health.sample("database", health.database) == "verified"
                else "failed"
            )
        except Exception:
            state = "uncertain"
        health.finish(job, state)
    if not health.current(Observation.objects.filter(pk="packages").first(), 1440):
        health.sample("packages", advisories)
