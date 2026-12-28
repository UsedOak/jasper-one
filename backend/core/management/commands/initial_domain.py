from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.hosts import domain_name
from core.network import save_revision, snapshot


class Command(BaseCommand):
    help = "Set the optional installation hostname before owner creation."

    def add_arguments(self, parser):
        parser.add_argument("domain")

    @transaction.atomic
    def handle(self, domain, **kwargs):
        try:
            name = domain_name(domain)
        except ValueError:
            raise CommandError("Expected a single exact DNS hostname.") from None
        if User.objects.exists() or snapshot()[0]:
            raise CommandError("Manage existing domains in Admin.")
        save_revision(0, [name])
