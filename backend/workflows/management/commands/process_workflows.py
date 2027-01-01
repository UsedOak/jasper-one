from concurrent.futures import ThreadPoolExecutor

from core import mail_sync, provider_sync, website_workflow
from core.connections import PROVIDERS
from django.core.management.base import BaseCommand
from django.db import connection, connections

from notifications.push import run_push_worker
from workflows.engine import drain


def check(provider):
    try:
        provider_sync.run(provider)
    finally:
        connections.close_all()


class Command(BaseCommand):
    help = "Process bounded workflow and provider jobs."

    def add_arguments(self, parser):
        parser.add_argument("--verify-build")

    def handle(self, **options):
        from core.platform.release import ready, read
        from django.conf import settings

        if options.get("verify_build") is not None:
            from django.core.management.base import CommandError

            installed = read("installation.json") or {}
            if (
                installed.get("build") != settings.BUILD
                or installed.get("version") != settings.VERSION
                or settings.BUILD != options["verify_build"]
            ):
                raise CommandError("Worker build mismatch.")
            return
        if not ready():
            # The timer can fire immediately on enable. Probe identity without processing work.
            phase = read("activation.json") or {}
            if (
                phase.get("phase") == "activating"
                and phase.get("build") == settings.BUILD
            ):
                return
            raise RuntimeError("Activation incomplete")
        from core.platform import health
        from core.platform import maintenance
        from core.platform import recovery

        health.pulse()
        from core.activation import pending
        if not pending():
            self.cycle()
            from projects import previews
            previews.tick()
        maintenance.run()
        health.check()
        recovery.tick()
        health.pulse(done=True)

    def cycle(self):
        drain()
        from finance.writes import periods
        periods()
        # Transactional callers must see their own uncommitted changes.
        if connection.in_atomic_block:
            for provider in PROVIDERS:
                provider_sync.run(provider)
            website_workflow.tick()
            mail_sync.tick()
            run_push_worker()
            return
        with ThreadPoolExecutor(max_workers=len(PROVIDERS)) as pool:
            jobs = [pool.submit(check, provider) for provider in PROVIDERS]
            mail_sync.tick()
            for job in jobs:
                job.result()
        website_workflow.tick()
        run_push_worker()
