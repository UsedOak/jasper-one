from concurrent.futures import ThreadPoolExecutor

from core import mail_sync, provider_sync, website_workflow
from core.connections import HOSTS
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

    def handle(self, **options):
        from core.platform import health
        from core.platform import maintenance
        from core.platform import recovery
        health.pulse()
        self.cycle()
        maintenance.run()
        health.check()
        recovery.tick()
        health.pulse(done=True)

    def cycle(self):
        drain()
        # Transactional callers must see their own uncommitted changes.
        if connection.in_atomic_block:
            for provider in HOSTS:
                provider_sync.run(provider)
            website_workflow.tick()
            mail_sync.tick()
            run_push_worker()
            return
        with ThreadPoolExecutor(max_workers=len(HOSTS)) as pool:
            jobs = [pool.submit(check, provider) for provider in HOSTS]
            mail_sync.tick()
            for job in jobs:
                job.result()
        website_workflow.tick()
        run_push_worker()
