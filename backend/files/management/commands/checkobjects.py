from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from files.storage import usage, lock


class Command(BaseCommand):
    help = "Check file integrity. Clean unreferenced upload objects only on a consistent installation."

    def add_arguments(self, parser):
        parser.add_argument("--clean", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        lock()
        try:
            report = usage(verify=True)
            if options["clean"]:
                report = usage(clean=True)
        except OSError:
            raise CommandError("Private file integrity check failed. Review coordinated recovery.")
        self.stdout.write(str(report))
