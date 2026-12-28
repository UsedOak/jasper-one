import os
import secrets
import socket
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from foundation.ledger import verify

from . import connections, endpoints, provider_sync
from .hosts import HostList
from .integrations import persist
from .models import NetworkRevision, IntegrationSetting
from .provider_https import dial
from .test_accounts import operator

NETWORK = "/api/admin/network"
SETUP = "/api/admin/integrations"
INK = "billing.example.test"
DOC = "sign.example.test"


@override_settings(ALLOWED_HOSTS=HostList(["testserver", "jasper-one", "localhost"]))
class Destinations(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, CREDENTIALS_DIRECTORY=root))
        (Path(root) / "vault.key").write_bytes(os.urandom(32))
        self.password = secrets.token_urlsafe()
        self.secret = secrets.token_urlsafe()
        self.owner = User.objects.create_superuser("Owner", password=self.password)
        self.client.force_login(self.owner)
        self.transport = self.enterContext(patch("core.connections.ProviderHTTPS"))

    def change(self, key, name, rev=0, action="add"):
        return self.client.post(NETWORK, dict(provider=key, domain=name, revision=rev,
                                action=action, confirm=True), content_type="application/json", secure=True)

    def setup_request(self, key, action, base=None, version=0):
        r = self.client.post(SETUP, dict(provider=key, action=action, version=version,
            current=self.password, reason="Synthetic", settings=(
                {"base":"https://" + base, "secret":self.secret} if base else {}
            )), content_type="application/json", secure=True)
        self.assertNotIn(self.secret.encode(), r.content)
        return r

    def test_missing_or_wrong_origin_blocks_credentials_and_io(self):
        for key in ("inkvoice", "docuseal"):
            self.assertEqual(self.setup_request(key, "save", INK).status_code, 400)
            self.assertEqual(self.setup_request(key, "connect").status_code, 400)
            self.assertIsNone(provider_sync.configuration(key))
            with self.assertRaises(connections.Unavailable):
                connections.probe(key, {"base":"https://" + INK, "secret":self.secret})
        self.assertEqual(self.change("inkvoice", "https://BILLING.example.test/").status_code, 200)
        self.assertEqual(self.setup_request("docuseal", "save", DOC).status_code, 400)
        self.assertEqual(self.setup_request("inkvoice", "save", DOC).status_code, 400)
        self.assertFalse(IntegrationSetting.objects.exists())
        self.assertEqual(self.setup_request("inkvoice", "save", INK).status_code, 200)
        self.assertEqual(self.change("inkvoice", DOC, 1).status_code, 409)
        self.assertEqual(self.change("inkvoice", INK, 1, "remove").status_code, 409)
        self.assertEqual(self.setup_request("inkvoice", "clear", version=1).status_code, 200)
        before = provider_sync.account_key("inkvoice","1")
        self.assertEqual(self.change("inkvoice", DOC, 1).status_code, 200)
        self.assertNotEqual(before, provider_sync.account_key("inkvoice","1"))
        with self.assertRaises(connections.Unavailable):
            connections.probe("inkvoice", {"base":"https://" + INK, "secret":self.secret})
        self.transport.assert_not_called()
        verify()

    def test_upgrade_is_paused_until_matching_approval(self):
        row = IntegrationSetting(provider="docuseal")
        persist(row, {"settings":{"base":"https://" + DOC,"secret":self.secret},
                      "verified":"2026-01-01T00:00:00+00:00"}, self.owner,"setup.saved","Fixture")
        self.assertEqual(self.setup_request("docuseal","check",version=1).status_code,400)
        self.assertEqual(self.change("docuseal", INK).status_code,409)
        self.assertEqual(self.change("docuseal", DOC).status_code,200)
        self.assertEqual(endpoints.configured()["legacy"]["docuseal"], DOC)
        self.transport.assert_not_called()

    @override_settings(MODE="production")
    def test_setup_privileges_and_inbound_separation(self):
        self.client.force_login(operator())
        self.assertEqual(self.change("docuseal", DOC).status_code,403)
        self.client.force_login(self.owner)
        for value in ("*.example.com","http://site.example","https://user@site.example",
                      "localhost","x.example:443","example.test/api","127.0.0.1","a.test?x",
                      "a.test#x","a.test\nx.test","gmail.googleapis.com"):
            self.assertEqual(self.change("docuseal",value).status_code,400,value)
        self.assertEqual(self.change("docuseal", DOC).status_code,200)
        self.assertEqual(self.change("inkvoice", INK).status_code,409)
        self.assertEqual(self.change("inkvoice", DOC,1).status_code,400)
        self.assertEqual(self.client.get("/healthz",HTTP_HOST=DOC,secure=True).status_code,400)
        def add(host):
            return self.client.post(NETWORK, dict(action="add", domain=host, revision=1,
                confirm=True),content_type="application/json",secure=True)
        self.assertEqual(add(DOC).status_code,400)
        self.assertEqual(add("desk.example.test").status_code,200)
        self.assertEqual(endpoints.origin("docuseal"),"https://" + DOC)
        self.assertEqual(self.change("inkvoice","desk.example.test",2).status_code,400)
        with patch("core.network.verify_change",return_value=False):
            self.assertEqual(self.change("inkvoice", INK,2).status_code,503)
        self.assertEqual(NetworkRevision.objects.count(),2)
        self.transport.assert_not_called()


class Installation(TestCase):
    def test_initial_sites(self):
        with self.assertRaises(CommandError):
            call_command("initial_domain", INK, inkvoice=INK)
        call_command("initial_domain", "", inkvoice=INK)
        self.assertEqual(endpoints.origin("inkvoice"),"https://" + INK)
        self.assertEqual(endpoints.origin("docuseal"),"")
        self.assertEqual(NetworkRevision.objects.get().domains, [])

    @patch("core.provider_https.socket.socket")
    @patch("core.provider_https.socket.getaddrinfo")
    def test_resolution_is_checked_and_pinned(self, resolve, create):
        def answer(ip):
            return (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip,443))
        for addr in ("127.0.0.1","169.254.169.254","::1","::ffff:127.0.0.1","0.0.0.0"):
            resolve.return_value=[answer("192.168.1.2"),answer(addr)]
            with self.assertRaises(OSError):
                dial((INK,443),6)
        create.assert_not_called()
        resolve.return_value=[answer("192.168.1.2")]
        dial((INK,443),6)
        create.return_value.connect.assert_called_once_with(("192.168.1.2",443))
