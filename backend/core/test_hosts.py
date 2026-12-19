import logging
import secrets
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings

from .hosts import allowed_hosts

REMOTE = "one.jasperitfl.com"
LAN = "192.168.0.140"
BASE = LAN + ",jasper-one,localhost"
DEFAULT = Path(__file__).resolve().parents[2] / "scripts/extra-hosts"


@override_settings(ALLOWED_HOSTS=allowed_hosts(BASE, DEFAULT))
class HostTests(TestCase):
    def test_persistent_configuration(self):
        with TemporaryDirectory() as folder:
            extra = Path(folder) / "hosts"
            extra.write_text("# Test\n\nONE.jasperitfl.com\nlocalhost\nextra.example.test\n")
            self.assertEqual(allowed_hosts(BASE, extra), BASE.split(",") + [REMOTE, "extra.example.test"])
            for value in ("*", ".example.test", "*.example.test", "https://example.test",
                          "example.test:443", "example.test/path", "-bad.test", "a..b", "a,b"):
                extra.write_text(value)
                with self.assertRaises(RuntimeError):
                    allowed_hosts(BASE, extra)
            extra.unlink()
            with self.assertRaises(FileNotFoundError):
                allowed_hosts(BASE, extra)

    def test_host_boundaries(self):
        for host in (REMOTE, LAN + ":8443", "jasper-one:8443", "localhost"):
            self.assertEqual(self.client.get("/healthz", secure=True, HTTP_HOST=host).status_code, 200)
        for host in ("other.jasperitfl.com", "x." + REMOTE, REMOTE + ".invalid", "evil.test"):
            for path in ("/api/session", "/healthz", "/assets/test.js"):
                self.assertEqual(self.client.get(path, secure=True, HTTP_HOST=host,
                                 HTTP_X_FORWARDED_HOST=REMOTE).status_code, 400)
        self.assertEqual(self.client.get("/api/session", HTTP_HOST=REMOTE,
                         HTTP_X_FORWARDED_PROTO="https").status_code, 301)

    def test_invalid_host_log_is_redacted(self):
        handler = logging.getHandlerByName("console")
        output = StringIO()
        previous = handler.setStream(output)
        try:
            response = self.client.get("/healthz", secure=True, HTTP_HOST="unknown.example.test")
            logging.getLogger("django").warning("diagnostic %s", "preserved")
        finally:
            handler.setStream(previous)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(output.getvalue().splitlines(), [
            "Rejected invalid HTTP Host header", "diagnostic preserved"
        ])

    def test_external_login_session_and_csrf(self):
        password = secrets.token_urlsafe(32)
        User.objects.create_superuser("operator", password=password)
        origin = "https://" + REMOTE
        client = Client(enforce_csrf_checks=True, HTTP_HOST=REMOTE, HTTP_ORIGIN=origin)
        first = client.get("/api/session", secure=True)
        token = first.json()["csrf"]
        credentials = {"username": "OpErAtOr", "password": password}
        self.assertEqual(client.post("/api/login", credentials, secure=True).status_code, 403)
        for wrong in ("https://evil.test", "https://" + LAN + ":8443", "http://" + REMOTE):
            self.assertEqual(client.post("/api/login", credentials, secure=True,
                             HTTP_ORIGIN=wrong, HTTP_X_CSRFTOKEN=token).status_code, 403)
        response = client.post("/api/login", credentials, secure=True, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.json()["user"], "operator")
        for key in ("csrftoken", "sessionid"):
            cookie = response.cookies[key]
            self.assertTrue(cookie["secure"] and cookie["httponly"])
            self.assertEqual(cookie["samesite"], "Strict")
            self.assertFalse(cookie["domain"])
        self.assertNotEqual(first.cookies["csrftoken"].value, response.cookies["csrftoken"].value)
        self.assertEqual(client.get("/api/overview", secure=True).status_code, 200)
        self.assertEqual(client.post("/api/logout", secure=True, HTTP_X_CSRFTOKEN=token).status_code, 403)
        self.assertEqual(client.post("/api/logout", secure=True,
                         HTTP_X_CSRFTOKEN=response.json()["csrf"]).status_code, 200)
        self.assertEqual(client.get("/api/overview", secure=True).status_code, 403)
