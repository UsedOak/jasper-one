"""Personal, source-free projections of inbox and outbox facts."""
from datetime import timedelta

from django.utils.timezone import now
from foundation.policy import is_owner
from .models import Notification, PushDelivery


def outcome(row, at):
    queued = row.status == "queued"
    label = {"sent":"Provider accepted", "cancelled":"Cancelled", "failed":"Failed"}.get(row.status,"Queued")
    if queued:
        if row.lease_expires and row.lease_expires > at:
            label = "Worker processing"
        elif row.attempts:
            label = "Scheduled retry"
        elif row.not_before and row.not_before > at:
            label = "Delayed by quiet hours"
        elif row.next_attempt and at-row.next_attempt > timedelta(seconds=150):
            label = "Waiting for worker · delayed"
    if row.failure == "expired":
        label = "Expired"
    if row.last_status in ("401","403"):
        label = "Provider rejected signing credentials"
    return dict(label=row.subscription.label, active=row.subscription.disabled_at is None,
                state=label, attempts=row.attempts, pending=queued, reason=row.failure,
                attempted=row.last_attempt, next=row.next_attempt if queued else None)


def result(notification):
    at = now()
    rows = notification.deliveries.filter(subscription__account=notification.account).select_related(
        "subscription").order_by("pk")
    return dict(id=str(notification.pk), created=notification.created,
                seconds=max(0,int((at-notification.created).total_seconds())),
                devices=[outcome(row,at) for row in rows])


def overview(account, placeholder):
    from core.models import Observation
    ordinary = Notification.objects.filter(account=account).exclude(kind="test").order_by("-created").first()
    reason = "No ordinary notification recorded"
    if ordinary:
        reason = ordinary.push_gate or "Unknown · check the next eligible event"
        if ordinary.resolved_at or ordinary.read_at or ordinary.dismissed_at:
            reason = "Resolved, read or dismissed"
        elif reason == "Eligible":
            reason = "No active registration at queue time"
        outcomes = {device["state"] for device in result(ordinary)["devices"]}
        if outcomes:
            reason = ", ".join(sorted(outcomes))
    data = dict(ordinary=reason)
    if is_owner(account.user):
        pulse = Observation.objects.filter(pk="push").first()
        oldest = PushDelivery.objects.filter(status="queued").order_by("next_attempt").first()
        data["worker"] = dict(last=pulse.success if pulse else None, placeholder=placeholder,
                              status=pulse.status if pulse else "Awaiting first pass",
                              delayed=not pulse or now()-pulse.attempted > timedelta(seconds=150),
                              oldest=oldest.next_attempt if oldest else None)
    return data
