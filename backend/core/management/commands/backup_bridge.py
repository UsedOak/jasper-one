"""Unprivileged database side of the fixed independent backup unit."""

import json, sys
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.timezone import now
from configuration.calendar import zone
from foundation.ledger import verify
from core.platform import health, maintenance, recovery
from core.models import Operation, RecoveryPoint


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("mode", choices=["claim", "checkpoint", "record"])

    def handle(self, mode, **kwargs):
        if mode == "claim":
            job = maintenance.claim("backup")
            return json.dumps(str(job.pk) if job else None)
        if mode == "checkpoint":
            from django.db.migrations.recorder import MigrationRecorder
            from django.db import connection
            from files.models import Revision
            from credentials.models import Entry
            from workflows.models import Task
            from customers.models import Customer

            latest = (
                RecoveryPoint.objects.filter(verified__isnull=False)
                .order_by("-verified")
                .first()
            )
            day = now().astimezone(zone()).date()
            weekly = not latest or latest.verified.astimezone(
                zone()
            ).date() < day - timedelta(days=day.weekday())
            return json.dumps(
                dict(
                    **health.build(),
                    cutoff=now().isoformat(),
                    weekly=weekly,
                    migrations=sorted(
                        MigrationRecorder(connection).applied_migrations()
                    ),
                    head=verify(),
                    counts={
                        model._meta.label: model.objects.count()
                        for model in [Revision, Entry, Task, Customer]
                    },
                )
            )
        data = json.load(sys.stdin)
        with transaction.atomic():
            job = Operation.objects.select_for_update().get(
                pk=data["id"], state="running", target="backup"
            )
            if data.get("point"):
                RecoveryPoint.objects.create(**data["point"])
                health.observe("backup", "verified", {})
                health.finish(job, "verified")
            else:
                health.observe("backup", data["state"], {})
                health.finish(job, data["state"])
                recovery.alert(job.actor)
