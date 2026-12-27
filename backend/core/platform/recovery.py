"""Scheduler policy and safe projections. No repository credentials or paths in the web process."""

from datetime import datetime, timedelta, time, UTC
from uuid import UUID
from pathlib import Path

from configuration.calendar import zone
from django.db import transaction
from django.utils.timezone import now
from django.views.decorators.debug import sensitive_post_parameters
from foundation.ledger import platform_event
from foundation.policy import Administration, Conflict, is_owner
from notifications.center import emit
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from ..accounts import locked
from ..models import Observation, Operation, RecoveryPoint, Account
from . import maintenance, health

ENABLED = Path("/etc/jasper-one/independent.enabled")
SOURCE = UUID("11548f09-1099-4bc6-b807-50b5db543825")


MANAGED = Path("/var/lib/jasper-destination/active")


def configured():
    return ENABLED.is_file() or MANAGED.is_dir()


def first_run_pending(cutoff):
    # A new destination must not stop the web service for an earlier missed window.
    return MANAGED.is_dir() and MANAGED.stat().st_mtime > cutoff.timestamp()


def due(day, tz):
    wall = datetime.combine(day, time(2))
    for minutes in range(1440):
        local = wall + timedelta(minutes=minutes)
        utc = local.replace(tzinfo=tz, fold=0).astimezone(UTC)
        if utc.astimezone(tz).replace(tzinfo=None) == local:
            return utc
    raise ValueError("No local run time")


def schedule(at, tz):
    day = at.astimezone(tz).date()
    if at < due(day, tz):
        day -= timedelta(days=1)
    return day, due(day, tz), due(day + timedelta(days=1), tz)


def retain(points, tz):
    """Newest eligible point in each calendar bucket. Always preserve holds and last proven copy."""
    keep = {p.snapshot for p in points if p.held}
    ordered = sorted(points, key=lambda p: p.cutoff, reverse=True)
    for field in ("verified", "rehearsed"):
        good = [p for p in ordered if getattr(p, field)]
        if good:
            keep.add(good[0].snapshot)
    for count, fmt in ((7, "%F"), (4, "%G-%V"), (6, "%Y-%m")):
        seen = set()
        for p in ordered:
            key = p.cutoff.astimezone(tz).strftime(fmt)
            if key not in seen and len(seen) < count:
                seen.add(key)
                keep.add(p.snapshot)
    return keep


def alert(actor):
    emit(
        kind="backup_health",
        priority="High",
        source_type="platform",
        source_id=SOURCE,
        subject="Independent backup needs review",
        target="/admin/recovery",
        dedupe_key="backup:"
        + str(
            RecoveryPoint.objects.order_by("-cutoff")
            .values_list("id", flat=True)
            .first()
        ),
        accounts=[actor.account],
        actor=actor,
    )


@transaction.atomic
def tick():
    if not configured():
        return
    admin = (
        Account.objects.select_for_update(of=("self",))
        .select_related("user")
        .filter(user__is_superuser=True)
        .first()
    )
    if not admin or not is_owner(admin.user):
        return
    day, cutoff, _ = schedule(now(), zone())
    if first_run_pending(cutoff):
        return
    last = Observation.objects.filter(pk="backup-due").first()
    active = Operation.objects.filter(
        target="backup", state__in=["queued", "running", "uncertain"]
    ).first()
    if (
        now() > cutoff + timedelta(hours=2)
        and not RecoveryPoint.objects.filter(cutoff__gte=cutoff).exists()
    ):
        alert(admin.user)
    if active or (last and last.facts["day"] >= day.isoformat()):
        return
    if not last and now().astimezone(zone()).date() != day:
        return
    job = Operation.objects.create(
        actor=admin.user, generation=admin.generation, target="backup"
    )
    health.observe("backup-due", "queued", {"day": day.isoformat()})
    platform_event(admin.user, job.pk, "backup.scheduled", "queued")


def summary():
    day, cutoff, next_due = schedule(now(), zone())
    enabled = configured()
    last = Observation.objects.filter(pk="backup").first()
    points = RecoveryPoint.objects.order_by("-cutoff")
    point = points.first()
    jobs = Operation.objects.filter(target="backup").order_by("-created")
    state = (
        "transferred"
        if last and last.status == "verified"
        else last.status
        if last
        else "unknown"
    )
    if not enabled:
        state = "not configured"
    elif jobs.filter(state__in=["uncertain", "running"]).exists():
        state = "In progress or interrupted · verify locally"
    elif (
        not first_run_pending(cutoff)
        and now() > cutoff + timedelta(hours=2)
        and (not point or point.cutoff < cutoff)
    ):
        state = "overdue"
    history = list(points)
    protected = retain(history, zone())
    return dict(
        retention=dict(keep=len(protected), review=len(history) - len(protected)),
        enabled=enabled,
        status=state,
        attempted=last and last.attempted,
        next=next_due if enabled else None,
        success=point and point.transferred,
        size=point and point.size,
        cutoff=point and point.cutoff,
        repository=point and point.repository[:12],
        snapshot=point and point.snapshot[:12],
        verified=points.filter(verified__isnull=False)
        .order_by("-verified")
        .values("verified", "snapshot")
        .first(),
        rehearsal=points.filter(rehearsed__isnull=False)
        .order_by("-rehearsed")
        .values("rehearsed", "snapshot")
        .first(),
        runs=list(jobs.values("id", "state", "updated")[:8]),
    )


@sensitive_post_parameters()
@api_view(["GET", "POST"])
@permission_classes([Administration])
@transaction.atomic
def recovery(request):
    if request.method == "GET":
        return Response(summary())
    account = locked(request)
    if not is_owner(account.user):
        raise PermissionDenied()
    if not configured():
        raise Conflict("Independent destination not configured.")
    stamp = maintenance.evidence()
    if request.data == {"preview": "backup"}:
        return Response({"ticket": maintenance.ticket(account, "backup", stamp)})
    return maintenance.queue(account, request.data, "backup", stamp)
