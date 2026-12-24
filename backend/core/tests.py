import secrets
from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.db import DatabaseError
from django.core.management import call_command, CommandError
from .models import Event


@override_settings(ALLOWED_HOSTS=["testserver"])
class OwnerTests(TestCase):
    @patch("sys.stdin.isatty", return_value=True)
    @patch("getpass.getpass")
    def test_create_and_recover(self, prompt, terminal):
        prompt.return_value = secrets.token_urlsafe(30)
        call_command("owner", "operator")
        self.assertTrue(self.client.login(username="operator", password=prompt.return_value))
        with self.assertRaises(CommandError):
            call_command("owner", "other")
        prompt.return_value = secrets.token_urlsafe(30)
        call_command("owner", "operator", "--reset")
        self.assertIsNone(self.client.get("/api/session", secure=True).json()["user"])
        self.assertTrue(self.client.login(username="operator", password=prompt.return_value))
        self.assertEqual(Event.objects.count(), 2)


@override_settings(ALLOWED_HOSTS=["testserver"])
class AccessTests(TestCase):
    def setUp(self):
        self.password = secrets.token_urlsafe(32)
        self.owner = User.objects.create_superuser("operator", password=self.password)
        self.client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
        self.csrf = self.client.get("/api/session", secure=True).json()["csrf"]

    def sign_in(self, password=None):
        return self.client.post("/api/login", {"username": "operator",
                                "password": password or self.password},
                                secure=True, HTTP_X_CSRFTOKEN=self.csrf)

    def test_session(self):
        self.assertEqual(self.client.get("/api/overview", secure=True).status_code, 403)
        response = self.sign_in()
        self.assertEqual(response.json()["user"], "operator")
        self.assertTrue(response.cookies["sessionid"]["secure"])
        self.assertTrue(response.cookies["sessionid"]["httponly"])
        clone = Client()
        clone.cookies["sessionid"] = response.cookies["sessionid"].value
        self.assertIn("customers", clone.get("/api/overview", secure=True).json())
        self.assertEqual(self.client.post("/api/logout", secure=True).status_code, 403)
        self.client.post("/api/logout", secure=True, HTTP_X_CSRFTOKEN=response.json()["csrf"])
        self.assertEqual(clone.get("/api/overview", secure=True).status_code, 403)
        self.assertCountEqual(Event.objects.values_list("action", flat=True), ["login", "logout"])

    def test_csrf(self):
        self.assertEqual(self.client.post("/api/login", secure=True).status_code, 403)
        self.assertEqual(self.client.get("/api/login", secure=True).status_code, 405)

    def test_reset_revokes(self):
        self.sign_in()
        self.owner.set_password(secrets.token_urlsafe())
        self.owner.save()
        self.assertIsNone(self.client.get("/api/session", secure=True).json()["user"])

    def test_denied(self):
        from django.db import transaction
        with self.assertRaises(DatabaseError), transaction.atomic():
            User.objects.filter(pk=self.owner.pk).update(is_superuser=False)
        self.client.force_login(User.objects.create_user("unprovisioned"))
        self.assertEqual(self.client.get("/api/overview", secure=True).status_code, 403)

    def test_limit(self):
        for _ in range(5):
            self.assertEqual(self.sign_in(secrets.token_hex()).status_code, 403)
        self.assertEqual(self.sign_in().status_code, 429)
        self.assertEqual(Event.objects.filter(action="login.denied").count(), 5)

    def test_health(self):
        response = self.client.get("/healthz", secure=True)
        self.assertTrue(response.json()["ready"])
        self.assertIn("worker-src 'self'", response["Content-Security-Policy"])
        with patch.object(Event.objects, "exists", side_effect=DatabaseError):
            self.assertEqual(self.client.get("/healthz", secure=True).status_code, 503)
        self.assertEqual(self.client.get("/").status_code, 301)
