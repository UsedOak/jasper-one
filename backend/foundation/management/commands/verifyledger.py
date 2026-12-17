from django.core.management.base import BaseCommand, CommandError
from foundation.ledger import verify


class Command(BaseCommand):
    help = "Authenticate audit links and their associated business events"

    def handle(self, **kwargs):
        try:
            count, head = verify()
        except ValueError as exc:
            raise CommandError(str(exc))
        self.stdout.write(f"Verified {count} audit entries. Head {head}")
