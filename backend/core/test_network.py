from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from foundation.ledger import verify
from .hosts import HostList, admitted
from .models import Event, NetworkRevision
from .test_accounts import operator

URL = "/api/admin/network"
HOST = "desk.example.test"
BASE = HostList(["testserver", "localhost", "legacy.example.test"])


@override_settings(ALLOWED_HOSTS=BASE, MODE="production")
class NetworkTests(TestCase):
    def change(self, name=HOST, action="add", revision=0, host="testserver", confirm=True):
        return self.client.post(URL, dict(domain=name, action=action, revision=revision,
                                          confirm=confirm), content_type="application/json",
                                secure=True, HTTP_HOST=host)

    def status(self, host):
        return self.client.get("/healthz", secure=True, HTTP_HOST=host).status_code

    def test_setup_add_remove_rollback(self):
        self.client.force_login(User.objects.create_superuser("Owner"))
        self.assertEqual(self.status(HOST), 400)
        self.assertEqual(self.change(HOST.upper()).json()["domains"], [HOST])
        self.assertEqual(self.status(HOST + ":443"), 200)
        self.assertEqual(self.status("other." + HOST), 400)
        self.assertEqual(self.status("legacy.example.test"), 200)
        self.assertEqual(self.client.get(URL, secure=True, HTTP_HOST=HOST).json()["current"], HOST)
        self.assertIsNone(admitted.get())
        self.assertEqual(self.change("second.example.test").status_code, 409)
        self.assertEqual(self.change(HOST, "remove", 1, HOST).status_code, 400)
        with patch("core.platform.release.ready", side_effect=lambda **kw: not kw.get("probe")):
            self.assertEqual(self.change(HOST, "remove", 1).status_code, 503)
        self.assertEqual(self.status(HOST), 200)
        self.assertEqual(self.change(HOST, "remove", 1).status_code, 200)
        self.assertEqual(self.status(HOST), 400)
        self.assertEqual(self.status("testserver"), 200)
        self.assertEqual(NetworkRevision.objects.count(), 2)
        self.assertEqual(Event.objects.filter(action="network.changed").count(), 2)
        verify()

    def test_initial_domain(self):
        call_command("initial_domain", HOST)
        self.assertEqual(self.status(HOST), 200)
        with self.assertRaises(CommandError):
            call_command("initial_domain", "next.example.test")
        verify()

    def test_reject_invalid(self):
        self.client.force_login(User.objects.create_superuser("Owner"))
        for name in ("*", "a..b", ".example.test", "localhost", "legacy.example.test",
                     "x.y:443", "https://example.test", "foo.test\nbar.test", "a.b/",
                     "x@y.test", "127.0.0.1", "x"*64+".test", "tést.example", None):
            self.assertEqual(self.change(name).status_code, 400, name)
        self.assertEqual(self.change(confirm=False).status_code, 400)
        self.assertFalse(NetworkRevision.objects.exists())

    def test_permissions(self):
        self.assertEqual(self.change().status_code, 403)
        self.client.force_login(operator())
        self.assertEqual(self.client.get(URL, secure=True).status_code, 403)
        self.assertEqual(self.change().status_code, 403)
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(User.objects.create_superuser("Owner"))
        self.assertEqual(self.change().status_code, 403)
        self.assertFalse(NetworkRevision.objects.exists())
