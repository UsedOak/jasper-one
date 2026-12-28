from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.hosts import domain_name, provider_domain, validate_sites, PROVIDERS
from core.network import save_revision, snapshot


class Command(BaseCommand):
    help = "Set optional installation addresses before owner creation."

    def add_arguments(self, parser):
        parser.add_argument("domain", nargs="?", default="")
        for key in PROVIDERS:
            parser.add_argument("--" + key, default="")

    @transaction.atomic
    def handle(self, domain, **kwargs):
        try:
            names = [domain_name(domain)] if domain else []
            sites = {k: provider_domain(kwargs[k]) for k in PROVIDERS if kwargs[k]}
            validate_sites(names, sites)
        except ValueError:
            raise CommandError("Use separate exact DNS names for each service.") from None
        if User.objects.exists() or snapshot()[0]:
            raise CommandError("Manage existing addresses in Admin.")
        if names or sites:
            save_revision(0, names, providers=sites)
