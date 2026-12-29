"""Provider and customer decisions use separate clocks within the workflow pass."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Q, Prefetch
from django.utils import timezone

from configuration.calendar import zone
from notifications.alerts import customer_restriction, fingerprint_for, key_for
from notifications.models import Notification
from .models import Coverage, RenewalDecision, RenewalCheckpoint

BANDS = (90, 60, 30, 7, 0, -1)


def provider_deadline(*dates):
    return min((day for day in dates if day is not None), default=None)


def coverage_gap(expires, promised):
    if expires and promised:
        return max(0, (promised - expires).days)


def checkpoint(due, today):
    days = (due - today).days
    if days < 0:
        return -1
    return min((band for band in BANDS if days <= band), default=None)


def decisions():
    active = Coverage.objects.filter(ended=None).select_related("site__customer__retirement")
    return RenewalDecision.objects.select_related("service").prefetch_related(
        Prefetch("service__coverage_set", queryset=active, to_attr="active_sites")
    ).exclude(state="Resolved").filter(service__state="Active")


def projection(row, today):
    service = row.service
    links = [c for c in service.active_sites if not row.coverage_id or c.pk == row.coverage_id]
    if not links:
        return None
    site = min(links, key=lambda c: (c.created,c.pk)).site
    shared = len(links) > 1
    restricted = any(customer_restriction(c.site.customer) for c in links)
    band = checkpoint(row.due, today)
    overdue = band == -1
    priority = "Critical" if overdue and service.renewer == "Jasper" else (
        "High" if band is not None and band <= 30 else "Standard")
    reason = "Restricted customer" if restricted else ""
    lane = "blocked" if restricted or row.state == "On hold" else (
        "waiting" if row.state == "Waiting" else "actionable")
    target = f"/websites/{site.pk}?decision={row.pk}"

    purpose = "Customer coverage" if row.coverage_id else service.category
    timing = ("Overdue" if overdue else "Due today" if band == 0 else "Due") + " · " + row.due.isoformat()
    reminder = row.follow_up or row.followed_on
    if reminder and not restricted:
        if reminder <= today:
            label = ("Follow-up due · on hold" if row.state == "On hold" else
                     "Follow up today" if reminder == today else "Follow-up due")
            timing = f"{label} · {reminder} · {timing}"
        else:
            timing += " · Follow-up " + reminder.isoformat()
    return dict(
        key=str(key_for("renewal", row.pk, "renewal_review")),
        sourceType="renewal", sourceId=str(row.pk), condition="renewal_review",
        summary=purpose if shared or restricted else f"{site.name} · {purpose}",
        reference="Website renewal", priority=priority, urgency=timing, timing=timing,
        deadline=None, state=row.state, lane=lane, reason=reason, version=row.version,
        escalated=None, fingerprint=fingerprint_for(version=row.version, due=row.due.isoformat(), band=band),
        nextAction=dict(label="Review renewal", url="" if restricted else target,
                        blocked=restricted, reason=reason),
    )


def stream_alerts(at):
    today = at.astimezone(zone()).date()
    rows = decisions().filter(Q(due__lte=today + timedelta(days=90)) |
                              Q(follow_up__lte=today) | Q(followed_on__lte=today)).order_by("due","pk")
    for row in rows.iterator(chunk_size=200):
        if item := projection(row, today):
            yield item


def alerts(at):
    return list(stream_alerts(at))


def delivery_state(notification, at):
    today = at.astimezone(zone()).date()
    row = decisions().filter(pk=notification.source_id).first()
    item = projection(row, today) if row else None
    if (not item or item["lane"] == "blocked" or (item["lane"] == "waiting" and not row.followed_on) or notification.source_version != row.version
            or notification.target != item["nextAction"]["url"]
            or notification.dedupe_key != token(row, checkpoint(row.due, today))):
        return dict(resolution="condition_cleared", reason="", state="Review changed",
                    timing="", urgency="", nextAction=dict(label="Unavailable", url="", blocked=True, reason=""))
    return dict(resolution="", **{k:item[k] for k in ("reason","state","timing","urgency","nextAction")})


def token(row, band):
    if row.followed_on and row.state == "Waiting":
        return f"renewal:{row.pk}:follow:{row.followed_on}:v{row.version}"
    base = f"renewal:{row.pk}:{row.due}:{band}"
    return base if row.version == 1 else f"{base}:v{row.version}"


def process(row, at, today):
    from notifications.center import emit, _resolve_rows

    band = checkpoint(row.due, today)
    item = projection(row, today)
    if not item:
        raise ValueError("Missing coverage")
    if band is not None and row.state == "Upcoming":
        row.state = "Ready"
    wake = row.follow_up and row.follow_up <= today and item["lane"] != "blocked"
    if wake:
        row.followed_on = row.follow_up
        row.follow_up = None
        row.version += 1
    if wake or (band is not None and item["lane"] == "actionable"):
        fresh = False
        if band is not None and item["lane"] == "actionable":
            _, fresh = RenewalCheckpoint.objects.get_or_create(decision=row, due=row.due, band=band)
        if fresh or wake or row.version > 1:
            key = token(row, band)
            _resolve_rows(Notification.objects.filter(source_type="renewal", source_id=row.pk,
                          resolved_at=None).exclude(dedupe_key=key), "deadline_changed", at=at)
            emit(kind="overdue" if band == -1 else "reminder", priority=item["priority"],
                 source_type="renewal", source_id=row.pk, source_version=row.version,
                 subject=("Follow up on waiting renewal" if row.state == "Waiting" else
                          "Follow up on website renewal" if wake else "Review website renewal"), reference="Website renewal",
                 target=item["nextAction"]["url"], dedupe_key=key, internal_only=not (fresh or wake))
    dates = [row.due-timedelta(days=b) for b in BANDS]
    if row.follow_up:
        dates.append(row.follow_up)
    row.next_check = min((d for d in dates if d > today), default=None)
    row.checked, row.failures, row.retry_at = at, 0, None
    row.save()


@transaction.atomic
def run(at=None, limit=100):
    at = at or timezone.now()
    today = at.astimezone(zone()).date()
    rows = decisions().filter(next_check__lte=today).filter(
        Q(retry_at=None) | Q(retry_at__lte=at)
    ).order_by("next_check","pk").select_for_update(of=("self",), skip_locked=True)
    for row in rows[:limit]:
        try:
            with transaction.atomic():
                process(row, at, today)
        except Exception:
            row.failures += 1
            row.retry_at = at + timedelta(minutes=2**min(row.failures, 9))
            row.save(update_fields=["failures","retry_at"])
