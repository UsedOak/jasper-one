"""Local observations only. GET requests never run checks."""

import re
import json
import subprocess
from datetime import timedelta
from time import monotonic

from django.conf import settings
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import Min, Max
from django.utils.timezone import now
from files import storage
from foundation import ledger
from foundation.policy import is_owner
from workflows.models import Signal

from ..models import (
    Observation,
    Operation,
    ProviderLink,
    DiscoveryScan,
    BillingSync,
    IntegrationSetting,
    MailSchedule,
)

WINDOW = {
    "scheduler": 3,
    "database": 15,
    "storage": 1500,
    "integrity": 1500,
    "gmail": 15,
    "inkvoice": 15,
    "docuseal": 15,
}


def observe(name, status, facts):
    values = dict(attempted=now(), status=status, facts=facts)
    if status == "verified":
        values.update(success=values["attempted"], reliable=facts)
    Observation.objects.update_or_create(name=name, defaults=values)


def build():
    return {
        "version": settings.VERSION,
        "build": settings.BUILD
        if re.fullmatch("[0-9a-f]{40}", settings.BUILD)
        else "unknown",
    }


def database():
    start = monotonic()
    with connection.cursor() as cur:
        cur.execute("SELECT pg_database_size(current_database())")
        size = cur.fetchone()[0]
    latency = round((monotonic() - start) * 1000, 2)
    executor = MigrationExecutor(connection)
    executor.loader.check_consistent_history(connection)
    pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return ("pending migrations" if pending else "verified"), dict(
        latency_ms=latency, database_bytes=size, pending=len(pending)
    )


def provider(name):
    if not IntegrationSetting.objects.filter(provider=name, version__gt=0).exists():
        return "unconfigured", {}
    groups = (
        [MailSchedule.objects.filter(enabled=True)]
        if name == "gmail"
        else [
            ProviderLink.objects.filter(active=True, stream__provider=name),
            DiscoveryScan.objects.filter(stream__provider=name),
            BillingSync.objects.filter(stream__provider=name),
        ]
    )
    pending = failures = held = total = 0
    latest, oldest = [], []
    for group in groups:
        total += group.count()
        due = group.filter(due__lte=now())
        pending += due.count()
        failures += group.filter(failures__gt=0).count()
        held += group.exclude(problem="").count()
        oldest.append(due.aggregate(t=Min("due"))["t"])
        latest.append(
            group.filter(failures=0, problem="").aggregate(t=Max("checked"))["t"]
        )
    last = max(filter(None, latest), default=None)
    first = min(filter(None, oldest), default=None)
    state = (
        "paused"
        if not total
        else "failed"
        if failures
        else "review"
        if held
        else "stalled"
        if first and now() - first > timedelta(minutes=10)
        else "unchecked"
        if not last
        else "stale"
        if now() - last > timedelta(days=1)
        else "verified"
    )
    return state, dict(
        pending=pending,
        failures=failures,
        review=held,
        oldest_due=first.isoformat() if first else None,
        last_sync=last.isoformat() if last else None,
    )


def journal_sample():
    # The owner installer measures the whole dedicated journal. Never read log entries here.
    try:
        path = settings.ROOT / "journal-size.json"
        if path.stat().st_size <= 256:
            raw = json.loads(path.read_text())
            if (
                type(raw["bytes"]) is int
                and 0 <= raw["bytes"] < 2**63
                and type(raw["epoch"]) is int
            ):
                from datetime import datetime, UTC

                stamp = datetime.fromtimestamp(raw["epoch"], UTC)
                if stamp <= now():
                    return {
                        "host_journal_bytes": raw["bytes"],
                        "journal_measured": stamp.isoformat(),
                    }
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        pass
    return {"host_journal_bytes": None}


def disk():
    storage.lock()
    with connection.cursor() as cur:
        cur.execute(
            "SELECT coalesce(sum(octet_length(encrypted)),0) FROM equipment_backup"
        )
        archives = int(cur.fetchone()[0])
    try:
        facts = storage.usage(verify=True, inspect_until=monotonic() + 15)
    except OSError:
        return "incomplete scan", {"configuration_logical_bytes": archives}
    assets = settings.ROOT / "frontend/dist"
    facts.update(
        generated_assets_bytes=sum(
            p.stat().st_size
            for p in assets.rglob("*")
            if not p.is_symlink() and p.is_file()
        )
        if assets.is_dir()
        else None,
        **journal_sample(),
        configuration_logical_bytes=archives,
        file_bytes=facts["disk"] - facts["thumbnails"] - facts["orphan"] - facts.get("branding_bytes", 0),
        used=facts["capacity"] - facts["free"],
    )
    return (
        "broken objects"
        if facts["corrupt"] or facts["missing"]
        else "low space"
        if facts["available"] < max(2**30, facts["capacity"] // 10)
        else "orphan objects"
        if facts["orphan_count"]
        else "verified"
    ), facts


def integrity():
    try:
        count, digest = ledger.verify()
    except ValueError:
        return "broken chain", {}
    return "verified", dict(position=count, checkpoint=digest)


def sample(name, probe):
    try:
        with transaction.atomic():
            with connection.cursor() as cur:
                cur.execute("SET LOCAL statement_timeout='5s'")
                cur.execute("SET LOCAL lock_timeout='1s'")
            status, facts = probe()
    except Exception:
        status, facts = "unavailable", {}
    observe(name, status, facts)
    return status


def current(row, minutes):
    return row and timedelta(0) <= now() - row.attempted < timedelta(minutes=minutes)


def check():
    job = (
        Operation.objects.filter(target="refresh", state="queued")
        .select_related("actor")
        .first()
    )
    if job and (
        not is_owner(job.actor) or job.actor.account.generation != job.generation
    ):
        finish(job, "denied")
        job = None
    states = []
    for name, minutes in WINDOW.items():
        if name == "scheduler":
            continue
        if not job and current(
            Observation.objects.filter(pk=name).first(), 1440 if minutes > 60 else 5
        ):
            continue
        probe = {"database": database, "storage": disk, "integrity": integrity}.get(
            name
        )
        states.append(sample(name, probe or (lambda: provider(name))))
    if job:
        finish(
            job,
            "incomplete" if set(states) - {"verified", "unconfigured"} else "verified",
        )


@transaction.atomic
def finish(job, state):
    job.state = state
    job.save(update_fields=["state", "updated"])
    ledger.platform_event(job.actor, job.pk, job.target, state)


def service_state(unit):
    if settings.BUILD == "working tree":
        return "unobserved"
    try:
        state = subprocess.check_output(
            ["/usr/bin/systemctl", "show", "-p", "ActiveState", "--value", unit],
            timeout=2,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if state in ("active", "inactive", "failed", "activating", "deactivating"):
            return state
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def renewal_facts():
    from projects.models import RenewalDecision
    active = RenewalDecision.objects.exclude(state="Resolved")
    failures = active.filter(failures__gt=0)
    retry = failures.aggregate(t=Min("retry_at"))["t"]
    success = RenewalDecision.objects.aggregate(t=Max("checked"))["t"]
    return dict(renewal_failures=failures.count(),
                renewal_next_retry=retry.isoformat() if retry else None,
                renewal_last_processed=success.isoformat() if success else None)


def pulse(done=False):
    oldest = Signal.objects.filter(processed=None).aggregate(t=Min("created"))["t"]
    age = max(0, int((now() - oldest).total_seconds())) if oldest else 0
    services = {}
    status = "running"
    if done:
        services = dict(
            web_service=service_state("jasper-one.service"),
            timer=service_state("jasper-workflows.timer"),
        )
        status = "stalled" if age > 600 else "verified"
        if set(services.values()) - {"active", "unobserved"}:
            status = "service needs review"
    observe(
        "scheduler",
        status,
        dict(
            **build(),
            **services,
            **renewal_facts(),
            oldest_seconds=age,
            next_due=(now() + timedelta(minutes=1)).isoformat() if done else None,
        ),
    )


def report():
    rows = {r.pk: r for r in Observation.objects.filter(pk__in=WINDOW)}
    checks = []
    for name, minutes in WINDOW.items():
        row = rows.get(name)
        state = (
            "unknown"
            if not row
            else "stale"
            if not current(row, minutes)
            else row.status
        )
        if (
            name == "scheduler"
            and row
            and row.facts.get("build")
            and row.facts.get("build") != build()["build"]
        ):
            state = "build mismatch"
        checks.append(
            dict(
                name=name,
                status=state,
                at=row and row.attempted,
                success=row and row.success,
                facts=row.facts if row else {},
                minutes=minutes,
            )
        )
    job = Operation.objects.filter(target="refresh").order_by("-created").first()
    return dict(
        web=build(),
        checks=checks,
        operation=job and dict(id=job.pk, state=job.state, created=job.created),
    )
