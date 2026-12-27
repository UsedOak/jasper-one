"""Check a paused installation using the restricted service identity."""

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from core.platform import health, release
from core.models import Operation
from notifications.push import unseal_subscription
from notifications.models import PushSubscription
from equipment.models import Backup
from equipment.vault import unpack
from credentials.models import Entry
from credentials.crypto import unseal


class Command(BaseCommand):
    def handle(self, **kwargs):
        installed = release.read("installation.json")
        if (
            not installed
            or installed.get("build") != settings.BUILD
            or installed.get("version") != settings.VERSION
        ):
            raise CommandError("Release identity mismatch.")
        if Operation.objects.filter(state__in=["running", "uncertain"]).exists():
            raise CommandError("Reconcile pending maintenance.")
        try:
            for row in Backup.objects.iterator():
                unpack(row)
            for entry in Entry.objects.iterator():
                unseal(entry)
            for sub in PushSubscription.objects.iterator():
                unseal_subscription(sub)
        except Exception:
            raise CommandError("Protected storage verification failed.") from None
        for name, check in (
            ("database", health.database),
            ("storage", health.disk),
            ("integrity", health.integrity),
        ):
            state = health.sample(name, check)
            if state not in ("verified", "orphan objects"):
                raise CommandError(f"{name} needs verification ({state}).")
        self.stdout.write("Schema, build, storage and journal verified.")
