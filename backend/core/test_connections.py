import os
import secrets
from base64 import urlsafe_b64encode
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from customers.models import Customer
from django.contrib.auth.models import User
from django.db import DatabaseError, transaction
from django.test import TestCase, override_settings
from django.utils.timezone import now
from foundation.ledger import verify
from foundation.models import Audit, Business
from foundation.policy import Conflict
from service.models import Record
from service.tests import synthetic

from .connections import Unavailable, exchange
from .network import save_revision
from .inbox import mail_batch, reconcile
from .models import InboxChange, InboxItem, InboxStream, IntegrationSetting
from .provider_contracts import GMAIL_READ_SCOPE, ReviewRequired
from .test_accounts import operator

URL = "/api/admin/integrations"
HOSTS = {"inkvoice":"billing.example.test", "docuseal":"sign.example.test"}


def page(end, *ids):
    return {
        "historyId": str(end),
        "history": [
            {"id": str(end), "messagesAdded": [{"message": {"id": mid}} for mid in ids]}
        ],
    }


def metadata(mid):
    return {"id": mid, "threadId": "thread", "sizeEstimate": 128}


def message(
    mid, raw=b"From: studio@fixture.test\nSubject: Test studio\n\nPrivate body"
):
    return {"id": mid, "threadId": "thread", "raw": urlsafe_b64encode(raw).decode()}


class Protected(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, CREDENTIALS_DIRECTORY=root))
        (Path(root) / "vault.key").write_bytes(os.urandom(32))
        self.secret = secrets.token_urlsafe()
        self.password = secrets.token_urlsafe()
        self.owner = User.objects.create_superuser("Operator", password=self.password)
        self.client.force_login(self.owner)
        self.transport = self.enterContext(patch("core.connections.HTTPSConnection"))
        self.enterContext(patch("core.connections.ProviderHTTPS", self.transport))
        save_revision(0, [], providers=HOSTS)


class Connections(Protected):
    def send(self, provider, action, version, settings=None, status=200):
        result = self.client.post(
            URL,
            {
                "provider": provider,
                "action": action,
                "version": version,
                "reason": "Synthetic test",
                "settings": settings or {},
                "current": self.password if action != "callback" else "",
            },
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(result.status_code, status)
        self.assertNotIn(self.secret.encode(), result.content)
        return result.json()

    def test_account_checks(self):
        for provider, host in HOSTS.items():
            profile = {"base": "https://" + host, "secret": self.secret}
            self.send(provider, "save", 0, profile)
            self.transport.assert_not_called()
            user = {"id": 1, "email": "test@fixture.test"}
            payload = (
                {"success": True, "data": user} if provider == "inkvoice" else user
            )
            with patch("core.connections.exchange", return_value=payload) as call:
                result = self.send(provider, "connect", 1)
                self.assertTrue(result["verified"])
                self.assertEqual(
                    call.call_args.args[:2],
                    (
                        host,
                        "/api/user" if provider == "docuseal" else "/api/v1/auth/me",
                    ),
                )
                self.send(provider, "check", 1, status=409)
                self.assertEqual(call.call_count, 1)
            with patch(
                "core.connections.exchange", side_effect=Unavailable("Check access.")
            ):
                result = self.send(provider, "check", 2)
                self.assertFalse(result["verified"])
                self.assertTrue(result["failure"])
            self.send(provider, "disconnect", 3)
            self.send(
                provider, "save", 4, {**profile, "base": "https://other.fixture.test"}, status=400
            )
            self.transport.assert_not_called()
        self.assertFalse(InboxItem.objects.exists())
        self.assertGreater(verify()[0], 0)

    def test_inkvoice_read_failure_classification(self):
        import ssl

        from .connections import RetryLater, read_retry_delay

        connection = self.transport.return_value
        response = connection.getresponse.return_value
        for status, header, expected in (
            (503, "", 3600),
            (429, "7200", 7200),
            (503, "Sun, 06 Nov 1994 08:49:37 GMT", 3600),
            (429, "invalid", None),
            (403, "", None),
        ):
            response.status = status
            response.getheader.return_value = header
            with self.assertRaises(Unavailable) as caught:
                exchange(HOSTS["inkvoice"], "/api/v1/auth/me")
            retry = getattr(caught.exception, "retry_after", None)
            self.assertEqual(read_retry_delay("inkvoice", 32767, retry), expected)
        connection.request.side_effect = ssl.SSLCertVerificationError()
        with self.assertRaises(Unavailable) as caught:
            exchange(HOSTS["inkvoice"], "/api/v1/auth/me")
        self.assertNotIsInstance(caught.exception, RetryLater)

    def test_redirects_and_wrong_hosts(self):
        with self.assertRaises(Unavailable):
            exchange("unknown.fixture.test", "/")
        self.transport.assert_not_called()
        connection = self.transport.return_value
        connection.getresponse.return_value.status = 302
        with self.assertRaises(Unavailable):
            exchange(HOSTS["inkvoice"], "/api/v1/auth/me")
        connection.request.assert_called_once()
        connection.close.assert_called_once()

    def start(self, origin="https://testserver"):
        self.send(
            "gmail",
            "save",
            0,
            {"secret": self.secret, "client": "test", "mailbox": "studio@fixture.test"},
        )
        url = urlsplit(self.send("gmail", "connect", 1)["redirect"])
        self.assertEqual(url.hostname, "accounts.google.com")
        params = parse_qs(url.query)
        self.assertEqual(params["redirect_uri"], [origin + "/oauth/google"])
        self.assertEqual(params["code_challenge_method"], ["S256"])
        self.assertEqual(params["scope"], [GMAIL_READ_SCOPE])
        self.transport.assert_not_called()
        return {"state": params["state"][0], "code": secrets.token_urlsafe()}

    @override_settings(ALLOWED_HOSTS=["office.example.test", "other.example.test"])
    def test_google_callback_bound_to_initiating_origin(self):
        self.client.defaults["HTTP_HOST"] = "office.example.test:8443"
        callback = self.start("https://office.example.test:8443")
        self.client.defaults["HTTP_HOST"] = "other.example.test"
        self.send("gmail", "callback", 0, callback, 400)
        self.transport.assert_not_called()

    def test_google_session_and_expiry(self):
        callback = self.start()
        with patch("core.integrations.time.time", return_value=9999999999):
            self.send("gmail", "callback", 0, callback, 400)
        self.client.logout()
        self.client.force_login(self.owner)
        self.send("gmail", "callback", 0, callback, 400)
        self.transport.assert_not_called()

    def test_wrong_mailbox(self):
        callback = self.start()
        with patch(
            "core.connections.exchange",
            side_effect=[
                {
                    "access_token": self.secret,
                    "refresh_token": self.secret,
                    "scope": GMAIL_READ_SCOPE,
                },
                {"emailAddress": "someone@fixture.test", "historyId": "9"},
            ],
        ):
            self.assertTrue(self.send("gmail", "callback", 0, callback)["failure"])
        self.assertFalse(InboxStream.objects.exists())

    def test_switch_preserves_grant_and_checkpoint(self):
        from .integrations import unseal

        callback = self.start()
        tokens = {
            "access_token": self.secret,
            "refresh_token": secrets.token_urlsafe(),
            "scope": GMAIL_READ_SCOPE,
        }
        profile = {"emailAddress": "studio@fixture.test", "historyId": "12"}
        with patch("core.connections.exchange", side_effect=[tokens, profile]):
            self.send("gmail", "callback", 0, callback)
        replacement = {"client": "next", "secret": secrets.token_urlsafe()}
        for version, mailbox in [
            (3, "wrong@fixture.test"),
            (5, profile["emailAddress"]),
        ]:
            result = self.send("gmail", "switch", version, replacement)
            params = parse_qs(urlsplit(result["redirect"]).query)
            self.assertEqual(params["client_id"], ["next"])
            self.assertNotIn(replacement["secret"], str(result))
            response = {"state": params["state"][0], "code": secrets.token_urlsafe()}
            fresh = {**tokens, "refresh_token": secrets.token_urlsafe()}
            with patch(
                "core.connections.exchange",
                side_effect=[fresh, {"emailAddress": mailbox, "historyId": "42"}],
            ) as exchange:
                saved = self.send("gmail", "callback", 0, response)
                self.assertEqual(
                    exchange.call_args_list[0].kwargs["form"]["client_id"], "next"
                )
            content = unseal(IntegrationSetting.objects.get())
            self.assertNotIn("pending", content)
            self.assertTrue(saved["verified"])
            self.assertEqual(
                content["settings"]["client"], "test" if version == 3 else "next"
            )
            self.assertEqual(
                content["refresh"], (tokens if version == 3 else fresh)["refresh_token"]
            )
            self.assertEqual(InboxStream.objects.get().checkpoint, "12")
        renewal = self.send("gmail", "connect", 7)
        state = parse_qs(urlsplit(renewal["redirect"]).query)["state"][0]
        with patch(
            "core.connections.exchange",
            side_effect=[tokens, {**profile, "historyId": "66"}],
        ):
            self.send("gmail", "callback", 0, {"state": state, "code": "synthetic"})
        self.assertEqual(InboxStream.objects.get().checkpoint, "12")

    def test_google_checkpoint(self):
        callback = self.start()
        self.send("gmail", "callback", 0, {**callback, "state": "wrong"}, 400)
        tokens = {
            "access_token": self.secret,
            "refresh_token": self.secret,
            "scope": GMAIL_READ_SCOPE,
        }
        info = {"emailAddress": "studio@fixture.test", "historyId": "9"}
        with patch("core.connections.exchange", side_effect=[tokens, info]) as calls:
            self.assertTrue(self.send("gmail", "callback", 0, callback)["verified"])
            self.send("gmail", "callback", 0, callback, 400)
            self.assertEqual(calls.call_count, 2)
        with patch(
            "core.connections.exchange",
            side_effect=[tokens, info, page(10, "a"), metadata("a"), message("a")],
        ):
            self.assertTrue(self.send("gmail", "sync", 3)["synced"])
        self.assertEqual(InboxStream.objects.get().checkpoint, "10")
        self.assertEqual(InboxItem.objects.get().status, "Unmatched")
        self.assertFalse(Customer.objects.exists())
        self.assertFalse(self.send("gmail", "disconnect", 4)["verified"])
        self.send("gmail", "sync", 5, status=400)
        self.assertNotIn(
            self.secret.encode(), bytes(IntegrationSetting.objects.get().sealed)
        )


class Inbox(Protected):
    def setUp(self):
        super().setUp()
        self.stream = InboxStream.objects.create(provider="gmail", account=uuid4())
        self.worker = operator()
        self.client.force_login(self.worker)

    def batch(self, start, end, records, **kwargs):
        mail_batch(
            self.stream,
            self.owner,
            str(start),
            [page(end, *records)],
            records,
            **kwargs,
        )

    def test_atomic_replay_and_conflicts(self):
        with self.assertRaises(ReviewRequired):
            self.batch(0, 1, {"a": message("a"), "b": message("wrong")})
        self.assertFalse(InboxItem.objects.exists())
        self.batch(0, 1, {"a": message("a")})
        with self.assertRaises(Conflict):
            self.batch(0, 1, {"a": message("a")})
        self.batch(1, 2, {"a": message("a")})
        self.assertEqual(InboxItem.objects.count(), 1)
        self.batch(2, 3, {"a": message("a", b"Changed")})
        self.assertEqual(InboxItem.objects.get(kind="Conflict").status, "Review")
        with self.assertRaises(DatabaseError), transaction.atomic():
            InboxChange.objects.update(action="changed")
        with self.assertRaises(DatabaseError), transaction.atomic():
            InboxItem.objects.update(original=b"changed")
        self.assertGreater(verify()[0], 0)

    def test_fixture_route(self):
        raw = synthetic(uuid4(), channel="Project")
        self.batch(
            0,
            2,
            {"a": message("a", raw), "b": message("b", raw)},
            fixtures={"a": {"verified": True}, "b": {"verified": True}},
        )
        self.assertEqual(Record.objects.get().status, "Routed")
        self.assertEqual(Customer.objects.get().status, "Prospect")
        self.assertEqual(InboxItem.objects.filter(status="Routed").count(), 2)

    def test_corrections(self):
        self.client.force_login(self.owner)
        self.batch(0, 1, {"a": message("a")})
        item = InboxItem.objects.get()
        self.assertNotIn(b"studio", bytes(item.original))
        r = self.client.get("/api/inbox", secure=True)
        self.assertContains(r, "Test studio")
        self.assertNotContains(r, "Private body")

        def change(action, version, target=None, status=200, **extra):
            response = self.client.post(
                "/api/inbox",
                {
                    "id": str(item.pk),
                    "version": version,
                    "action": action,
                    "reason": "Manual confirmation",
                    "customer": str(target.pk) if target else None,
                    **extra,
                },
                content_type="application/json",
                secure=True,
            )
            self.assertEqual(response.status_code, status)

        blocked = Customer.objects.create(
            name="Blocked", kind="Business", status="Do Not Engage"
        )
        active = Customer.objects.create(
            name="Active", kind="Business", status="Client"
        )
        change("link", 1, blocked, 403)
        change("link", 1, active, 400, reason=42)
        change("link", 1, active, 400, actor="owner")
        change("link", 1, active)
        self.client.force_login(self.worker)
        url = f"/api/customers/{active.pk}"
        activity = self.client.get(url, secure=True).json()["activity"]
        self.assertEqual(len(activity), 1)
        self.assertEqual(activity[0]["action"], "Email linked")
        for private in (
            "Test studio",
            "Private body",
            "studio@fixture.test",
            "Manual confirmation",
        ):
            self.assertNotIn(private, str(activity))
        single = self.client.get(
            "/api/inbox",
            {"group": "linked", "message": activity[0]["subject"]},
            secure=True,
        )
        self.assertEqual(single.json()["items"][0]["id"], str(item.pk))
        change("unlink", 1, status=409)
        change("unlink", 2)
        self.assertContains(self.client.get("/api/inbox", secure=True), "Test studio")
        change("link", 3, active, 400, reason="")
        change("link", 3, active)
        change("unlink", 4)
        self.client.force_login(self.owner)
        self.assertFalse(self.client.get(url, secure=True).json()["activity"])
        change("dismiss", 5)
        change("reopen", 6)
        self.assertEqual(InboxChange.objects.count(), 7)
        self.assertNotIn("Manual confirmation", str(list(Audit.objects.values())))
        self.assertFalse(Business.objects.filter(subject=item.pk).exists())
        self.client.logout()
        self.assertEqual(self.client.get("/api/inbox", secure=True).status_code, 403)
        self.assertGreater(verify()[0], 0)

    def test_merge_binding(self):
        self.client.force_login(self.owner)
        self.batch(0, 1, {"a": message("a")})
        item = InboxItem.objects.get()
        source = Customer.objects.create(
            name="Studio", kind="Business", status="Client"
        )
        target = Customer.objects.create(name="Other", kind="Business", status="Client")
        url = f"/api/customers/{target.pk}/merge"

        def post(path, data, status=200):
            response = self.client.post(
                path, data, content_type="application/json", secure=True
            )
            self.assertEqual(response.status_code, status)
            return response.json()

        preview = {"action": "preview", "version": 1, "source": source.number}
        first = post(url, preview)
        post(
            "/api/inbox",
            {
                "id": str(item.pk),
                "version": 1,
                "customer": str(source.pk),
                "reason": "Manual association",
                "action": "link",
            },
        )
        confirm = {
            **preview,
            "action": "confirm",
            "token": first["token"],
            "choices": {"name": "keep"},
            "reason": "Duplicate",
            "confirmed": True,
        }
        post(url, confirm, 409)
        second = post(url, preview)
        self.assertEqual(second["move"]["correspondence"], [str(item.pk)])
        post(url, {**confirm, "token": second["token"]})
        item.refresh_from_db()
        self.assertEqual(item.customer_id, target.pk)
        self.assertEqual(item.version, 3)
        events = self.client.get(f"/api/customers/{target.pk}", secure=True).json()[
            "activity"
        ]
        self.assertEqual(
            [e["action"] for e in events if e.get("correspondence")],
            ["Email link transferred"],
        )
        self.assertTrue(item.inboxchange_set.filter(action="customer_merged").exists())
        self.assertGreater(verify()[0], 0)

    def test_reconcile(self):
        cutoff = now()
        ticket = receive_fixture(self.owner)
        for provider, kind, reference in [
            ("inkvoice", "invoice", "fixture7"),
            ("docuseal", "submission.completed", 7),
        ]:
            stream = InboxStream.objects.create(
                provider=provider, activation=cutoff, account=uuid4()
            )
            with self.assertRaises(DatabaseError), transaction.atomic():
                InboxStream.objects.filter(pk=stream.pk).update(activation=now())

            def deliver(key, kind=kind, reference=reference, stream=stream, **changes):
                facts = {
                    "event_id": key,
                    "kind": kind,
                    "reference": reference,
                    "created": cutoff,
                    "authenticated": True,
                    "trusted_creation": True,
                    "order_id": ticket.pk,
                    "customer_id": ticket.customer_id,
                    "revision": ticket.revision,
                }
                return reconcile(stream, self.owner, **{**facts, **changes})

            self.assertIsNone(deliver("old", created=cutoff - timedelta(seconds=1)))
            self.assertIsNone(deliver("wrong", revision=99).record_id)
            self.assertIsNone(deliver("unknown", trusted_creation=False).record_id)
            self.assertEqual(deliver("eligible").pk, deliver("eligible").pk)
            self.assertEqual(deliver("eligible").record_id, ticket.pk)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, "Closed")
        self.assertEqual(ticket.details["billing"], "Pending invoice")


def receive_fixture(actor):
    from service.intake import receive

    ticket = receive(synthetic(uuid4()), actor, verified=True).ticket
    return Record.objects.create(
        kind="order",
        number=50,
        title="Fixture",
        status="Closed",
        customer=ticket.customer,
        ticket=ticket,
        source=ticket.code,
        intent="fixture:order",
        fingerprint="fixture",
        details={"billing": "Pending invoice"},
    )
