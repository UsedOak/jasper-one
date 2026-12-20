"""A leased Gmail job run by the common workflow timer. Provider I/O holds no DB locks."""

from datetime import timedelta
from uuid import UUID, uuid4

from django.contrib.auth.models import User
from django.db import transaction
from django.utils.crypto import salted_hmac
from django.utils.timezone import now
from foundation.policy import is_owner
from rest_framework.exceptions import PermissionDenied

from . import connections
from .inbox import mail_batch
from .models import InboxStream, IntegrationSetting, MailSchedule
from .provider_contracts import ReviewRequired


def mailbox(payload):
    return UUID(
        salted_hmac(
            "gmail.account",
            payload["settings"]["mailbox"].casefold(),
            algorithm="sha256",
        ).hexdigest()[:32]
    )


def status(row):
    job = MailSchedule.objects.filter(setting=row).first()
    if not job:
        return None
    return {
        "enabled": job.enabled,
        "due": job.due,
        "checked": job.checked,
        "problem": job.problem,
        "imported": job.imported,
        "busy": bool(job.lease and job.due and job.due > now()),
    }


def configure(row, actor, enable, reset=False):
    if not is_owner(actor) or row.provider != "gmail":
        raise PermissionDenied()
    MailSchedule.objects.update_or_create(
        setting=row,
        defaults={
            "enabled": enable,
            "actor": actor,
            "lease": None,
            "due": now() if enable else None,
            **({"checked": None, "imported": 0} if reset else {}),
            "failures": 0,
            "problem": "",
        },
    )


@transaction.atomic
def claim():
    job = (
        MailSchedule.objects.select_for_update(skip_locked=True)
        .filter(enabled=True, due__lte=now(), setting__provider="gmail")
        .first()
    )
    if not job:
        return None
    job.lease = uuid4()
    job.due = now() + timedelta(minutes=3)
    job.save(update_fields=["lease", "due"])
    return job


def stop(job, message, retry=False, wait=0):
    current = (
        MailSchedule.objects.select_for_update()
        .filter(pk=job.pk, lease=job.lease)
        .first()
    )
    if current:
        current.failures += 1
        current.problem = message
        current.enabled = retry and current.failures < 2
        current.due = (
            now() + timedelta(seconds=max(120, wait)) if current.enabled else None
        )
        current.lease = None
        current.save(update_fields=["enabled", "due", "problem", "lease", "failures"])


def tick():
    from .integrations import persist, unseal

    job = claim()
    if not job:
        return
    try:
        actor = User.objects.get(pk=job.actor_id)
        if not is_owner(actor):
            raise PermissionDenied()
        row = IntegrationSetting.objects.get(pk=job.pk)
        payload = unseal(row)
        if (
            not payload.get("verified")
            or not payload.get("refresh")
            or payload.get("automation") != actor.pk
        ):
            raise PermissionDenied()
        stream = InboxStream.objects.get(provider="gmail", account=mailbox(payload))
        original = (payload["refresh"], payload.get("access"))
        headers, _ = connections.scheduled_google(payload)
        pages, messages = connections.additions(headers, stream.checkpoint)
        with transaction.atomic():
            actor = User.objects.select_for_update().get(pk=job.actor_id)
            if not is_owner(actor):
                raise PermissionDenied()
            current = IntegrationSetting.objects.select_for_update().get(pk=job.pk)
            locked = (
                MailSchedule.objects.select_for_update()
                .filter(pk=job.pk, enabled=True, lease=job.lease)
                .first()
            )
            if not locked:
                return
            if current.version == row.version:
                locked.imported = mail_batch(
                    stream,
                    actor,
                    stream.checkpoint,
                    pages,
                    messages,
                    scheduled=True,
                )
                if original != (payload["refresh"], payload.get("access")):
                    persist(
                        current,
                        payload,
                        actor,
                        "setup.refresh",
                        "Scheduled Google grant renewal",
                    )
                locked.checked = now()
                locked.failures = 0
                locked.problem = ""
            locked.lease = None
            locked.due = now() + timedelta(minutes=1)
            locked.save(
                update_fields=[
                    "due",
                    "lease",
                    "checked",
                    "imported",
                    "failures",
                    "problem",
                ]
            )
    except (connections.Unavailable, ReviewRequired) as exc:
        with transaction.atomic():
            stop(
                job,
                str(exc)[:160],
                isinstance(exc, connections.RetryLater),
                getattr(exc, "retry_after", 0),
            )
    except Exception:  # noqa: BLE001 - worker boundary must redact external failures
        # Never print provider exceptions, credentials or message content to journald.
        with transaction.atomic():
            stop(
                job,
                "Local synchronization failed. Check account access and protected storage.",
            )
