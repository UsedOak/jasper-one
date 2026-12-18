from foundation.ledger import record_history
import getpass
import sys

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.models import Event


class Command(BaseCommand):
    help = "Create the development owner or explicitly reset the existing password"

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--reset", action="store_true")

    @transaction.atomic
    def handle(self, username, reset, **kwargs):
        if not sys.stdin.isatty():
            raise CommandError("Interactive terminal required")
        username = User.normalize_username(username.strip())
        if not username or len(username) > 150:
            raise CommandError("Invalid username")
        if reset:
            user = User.objects.filter(username=username, is_superuser=True).first()
            if not user:
                raise CommandError("Unknown owner")
        else:
            if User.objects.exists():
                raise CommandError("Already initialized")
            user = User(username=username, is_staff=True, is_superuser=True)
        password = getpass.getpass("New development password (14+ characters): ")
        if password != getpass.getpass("Confirm: ") or len(password) > 1024:
            raise CommandError("Passwords differ or exceed 1024 characters")
        try:
            validate_password(password, user)
            user.set_password(password)
            user.full_clean()
        except ValidationError as error:
            raise CommandError(str(error.messages)) from None
        user.save()
        record_history(Event, actor=user.pk, target=user.account.pk, action="owner.reset" if reset else "owner.setup")
        self.stdout.write("Owner saved.")
