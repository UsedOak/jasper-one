import secrets
from unittest.mock import patch

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command, CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings


@override_settings(ALLOWED_HOSTS=["testserver"])
class UsernameTests(TestCase):
    def setUp(self):
        self.password = "Aa" + secrets.token_urlsafe(25)
        self.owner = User.objects.create_superuser("Jarrett", password=self.password)

    def test_login_preserves_case_and_password(self):
        for spelling in ["jarrett", "Jarrett", "JARRETT"]:
            self.assertEqual(authenticate(username=spelling, password=self.password), self.owner)
            response = self.client.post("/api/login", {"username": spelling,
                                        "password": self.password}, secure=True)
            self.assertEqual(response.json()["user"], "Jarrett")
            self.client.logout()
        self.assertIsNone(authenticate(username="Jarrett", password=self.password.swapcase()))

    def test_validation_and_database(self):
        with self.assertRaises(ValidationError) as error:
            User(username="JARRETT", password=self.owner.password).full_clean()
        self.assertIn("username", error.exception.message_dict)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([User(username="jarrett")])
        other = User.objects.create_user("Other")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=other.pk).update(username="JaRrEtT")
        self.owner.full_clean()

    def test_shared_throttle(self):
        for spelling in ["jarrett", "Jarrett", "JARRETT", "JaRRett", "jArrett"]:
            self.assertEqual(self.client.post("/api/login", {"username": spelling,
                             "password": self.password.swapcase()}, secure=True).status_code, 403)
        self.assertEqual(self.client.post("/api/login", {"username":"jarrett",
                         "password": self.password}, secure=True).status_code, 429)

    @patch("sys.stdin.isatty", return_value=True)
    @patch("getpass.getpass")
    def test_cli(self, prompt, tty):
        prompt.return_value = secrets.token_urlsafe(30)
        with self.assertRaises(CommandError):
            call_command("owner", "JARRETT")
        prompt.assert_not_called()
        call_command("owner", "jarrett", "--reset")
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.username, "Jarrett")
        self.assertTrue(self.owner.check_password(prompt.return_value))
        self.assertEqual(User.objects.count(), 1)
