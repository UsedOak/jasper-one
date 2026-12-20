from django.core.management.base import BaseCommand
from workflows.engine import drain

class Command(BaseCommand):
    help = "Process a bounded batch of durable internal workflow work."
    def handle(self, **options):
        drain()
        from core.mail_sync import tick
        tick()
