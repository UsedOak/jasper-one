"""Stage 8.2 chunk 5 push devices, endpoint safety, encryption and delivery worker.

Synthetic data only. No live DNS or push service is contacted.
"""

import base64
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID, uuid4

from core.models import Account, Attempt, Event
from core.test_accounts import operator
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase
from django.utils.crypto import salted_hmac
from django.utils.timezone import now
from foundation.ledger import verify
from foundation.models import Audit

from . import push
from .models import Notification, NotificationLog, PushDelivery, PushSubscription

SAFE_LEDGER_KEYS = {
    "alert",
    "source_type",
    "source_id",
    "fingerprint",
    "kind",
    "priority",
    "status",
}


def b64url(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def expected_public(raw):
    key = ec.derive_private_key(int.from_bytes(raw, "big"), ec.SECP256R1()).public_key()
    return b64url(
        key.public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
    )


def browser_keys():
    private = ec.generate_private_key(ec.SECP256R1())
    public = private.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    auth = os.urandom(16)
    return b64url(public), b64url(auth)


def default_prefs(**changes):
    prefs = {
        "push_enabled": True,
        "categories": {
            "task_ready": True,
            "reminders": True,
            "overdue": True,
            "escalations": True,
            "service_followups": True,
            "correspondence": True,
        },
        "priorities": {
            "Critical": True,
            "High": True,
            "Standard": True,
            "Informational": True,
        },
        "reminders": [1440, 60],
        "quiet_hours": {"enabled": False, "start": "22:00", "end": "07:00"},
        "escalations": True,
    }
    prefs.update(changes)
    return prefs


class PushBase:
    def setUpPush(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.push_raw = os.urandom(32)
        Path(self.temp.name, "vault.key").write_bytes(os.urandom(32))
        Path(self.temp.name, "push.key").write_bytes(self.push_raw)
        env = patch.dict(os.environ, {"CREDENTIALS_DIRECTORY": self.temp.name})
        env.start()
        self.addCleanup(env.stop)
        self.public_resolver = lambda host, port: ["93.184.216.34"]
        resolver = patch.object(push, "DEFAULT_RESOLVER", self.public_resolver)
        resolver.start()
        self.addCleanup(resolver.stop)

    def sub_body(
        self, endpoint="https://push.example.test/device", label="Synthetic browser"
    ):
        p256dh, auth = browser_keys()
        return {
            "action": "subscribe",
            "endpoint": endpoint,
            "keys": {"p256dh": p256dh, "auth": auth},
            "label": label,
        }

    def post_sub(self, client, body):
        return client.post(
            "/api/notifications/subscriptions",
            json.dumps(body),
            secure=True,
            content_type="application/json",
        )

    def subscribe(
        self,
        client,
        endpoint="https://push.example.test/device",
        label="Synthetic browser",
    ):
        body = self.sub_body(endpoint, label)
        response = self.post_sub(client, body)
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()["subscriptionId"], body, response.json()

    def set_prefs(self, account, **changes):
        Account.objects.filter(pk=account.pk).update(
            notifications=default_prefs(**changes)
        )

    def queue_notification(
        self,
        account,
        subscription,
        *,
        kind="reminder",
        priority="High",
        subject="Synthetic safe notice",
        created=None,
        **delivery,
    ):
        notification = Notification.objects.create(
            account=account,
            kind=kind,
            priority=priority,
            source_type="test",
            source_id=uuid4(),
            subject=subject,
            reference="",
            target="",
            dedupe_key="synthetic:" + uuid4().hex,
        )
        if created is not None:
            Notification.objects.filter(pk=notification.pk).update(created=created)
            notification.refresh_from_db()
        values = {"status": "queued", "next_attempt": now()}
        values.update(delivery)
        row = PushDelivery.objects.create(
            notification=notification, subscription=subscription, **values
        )
        return notification, row


class PushSubscriptionApiTests(PushBase, TestCase):
    def setUp(self):
        super().setUp()
        self.setUpPush()
        self.owner = operator("SyntheticOwner")
        self.other = operator("SyntheticOther")
        self.client = Client()
        self.client.force_login(self.owner)
        self.other_client = Client()
        self.other_client.force_login(self.other)

    def test_selected_device_proof_and_idempotency(self):
        first,body,_=self.subscribe(self.client)
        second,_,_=self.subscribe(self.client,"https://push.example.test/phone")
        match=dict(body,action="match")
        self.assertEqual(self.post_sub(self.client,match).json()["subscriptionId"],first)
        self.assertIsNone(self.post_sub(self.other_client,match).json()["subscriptionId"])
        self.assertFalse(PushDelivery.objects.exists())
        request=dict(action="test",confirm=True,target=first,intent=str(uuid4()))
        self.assertEqual(self.post_sub(self.other_client,request).status_code,400)
        self.assertEqual(self.post_sub(self.client,dict(request,target="")).status_code,400)
        data=self.post_sub(self.client,request).json()
        self.assertEqual(data["queued"],1)
        self.assertEqual(self.post_sub(self.client,request).json()["test"]["id"],data["test"]["id"])
        self.assertEqual(self.post_sub(self.client,dict(request,target=second)).status_code,409)
        self.assertEqual(str(PushDelivery.objects.get().subscription_id),first)
        lookup=dict(action="result",id=data["test"]["id"])
        self.assertEqual(self.post_sub(self.other_client,lookup).status_code,404)
        push.run_push_worker(transport=lambda **k:push.PushReply(201))
        result=self.post_sub(self.client,lookup).json()["test"]
        self.assertEqual(result["devices"][0]["state"],"Provider accepted")
        self.assertNotIn(body["endpoint"],json.dumps(result))
        for status in (401,403):
            request.update(intent=str(uuid4()),target="all")
            self.assertEqual(self.post_sub(self.client,request).json()["queued"],2)
            push.run_push_worker(transport=lambda **k:push.PushReply(status))
            self.assertEqual(PushSubscription.objects.filter(disabled_at=None).count(),2)
        self.assertEqual(self.post_sub(self.client,dict(request,intent=str(uuid4()))).status_code,429)

    def test_public_key_validation_encryption_and_device_rules(self):
        listed = self.client.get("/api/notifications/subscriptions", secure=True)
        self.assertEqual(listed.status_code, 200, listed.content)
        data = listed.json()
        self.assertTrue(data["available"])
        self.assertEqual(data["publicKey"], expected_public(self.push_raw))
        self.assertNotIn("private", json.dumps(data).lower())
        self.assertEqual(len(data["publicKey"]), 87)
        self.assertEqual(data["devices"], [])
        self.assertEqual(data["maxDevices"], push.MAX_DEVICES)
        self.assertEqual(data["rateLimits"]["testPerTenMinutes"], 3)
        self.assertTrue(data["requirements"]["serviceWorker"])
        self.assertNotIn(self.push_raw.hex(), listed.content.decode())
        self.assertNotIn(self.push_raw, listed.content)

        # Malformed actions, labels and browser keys do not store rows.
        valid = self.sub_body()
        bad_bodies = [
            [],
            {},
            {"action": "bogus"},
            {**valid, "extra": True},
            {
                "action": "subscribe",
                "endpoint": valid["endpoint"],
                "keys": valid["keys"],
            },
            {**valid, "label": ""},
            {**valid, "label": "   "},
            {**valid, "label": "x" * 81},
            {**valid, "label": "bad\nlabel"},
            {**valid, "label": "bad\x00label"},
            {**valid, "keys": {"p256dh": valid["keys"]["p256dh"]}},
            {**valid, "keys": {**valid["keys"], "extra": "x"}},
            {**valid, "keys": {"p256dh": "short", "auth": valid["keys"]["auth"]}},
            {**valid, "keys": {"p256dh": "!" * 87, "auth": valid["keys"]["auth"]}},
            {
                **valid,
                "keys": {
                    "p256dh": b64url(b"\x04" + b"x" * 64),
                    "auth": valid["keys"]["auth"],
                },
            },
            {
                **valid,
                "keys": {
                    "p256dh": b64url(b"\x02" + b"x" * 32),
                    "auth": valid["keys"]["auth"],
                },
            },
            {
                **valid,
                "keys": {
                    "p256dh": valid["keys"]["p256dh"],
                    "auth": b64url(os.urandom(15)),
                },
            },
        ]
        for body in bad_bodies:
            response = self.post_sub(self.client, body)
            self.assertEqual(response.status_code, 400, body)
        self.assertEqual(PushSubscription.objects.count(), 0)

        # Invalid, non-HTTPS, private, userinfo, fragment, port and resolver cases.
        bad_endpoints = [
            "",
            "http://push.example.test/device",
            "ftp://push.example.test/device",
            "https://user:pass@push.example.test/device",
            "https://push.example.test/device#fragment",
            "https://push.example.test/device\\evil",
            "https://push.example.test:8443/device",
            "https://push.example.test:99999/device",
            "https://push.example.test/device with space",
            "https://push.example.test/device\x00",
            "https://" + "a" * 254 + ".test/device",
            "https://127.0.0.1/device",
            "https://10.0.0.1/device",
            "https://100.64.0.1/device",
            "https://169.254.1.1/device",
            "https://224.0.0.1/device",
            "https://[::1]/device",
            "https://[fe80::1]/device",
            "https://singlelabel/device",
            "https://push.example.test:443/" + "a" * (push.MAX_ENDPOINT_LENGTH + 1),
        ]
        for endpoint in bad_endpoints:
            response = self.post_sub(
                self.client, {**self.sub_body(), "endpoint": endpoint}
            )
            self.assertEqual(response.status_code, 400, endpoint)
        for answers in (
            ["127.0.0.1"],
            ["10.0.0.1"],
            ["93.184.216.34", "10.0.0.1"],
            ["::1"],
            [],
            ["not-an-address"],
        ):
            with patch.object(
                push, "DEFAULT_RESOLVER", lambda host, port, a=answers: a
            ):
                response = self.post_sub(self.client, self.sub_body())
            self.assertEqual(response.status_code, 400, answers)
        with patch.object(
            push, "DEFAULT_RESOLVER", side_effect=OSError("synthetic resolver failure")
        ):
            response = self.post_sub(self.client, self.sub_body())
        self.assertEqual(response.status_code, 400)
        self.assertEqual(PushSubscription.objects.count(), 0)

        with patch.object(push, "WRITE_LIMIT", 100):
            body = self.sub_body()
            created = self.post_sub(self.client, body)
            self.assertEqual(created.status_code, 200, created.content)
            payload = created.json()
            subscription_id = payload["subscriptionId"]
            self.assertEqual(len(payload["devices"]), 1)
            device = payload["devices"][0]
            self.assertEqual(device["id"], subscription_id)
            self.assertEqual(device["label"], "Synthetic browser")
            self.assertTrue(device["active"])
            self.assertEqual(device["failures"], 0)
            self.assertEqual(device["version"], 1)
            self.assertEqual(device["failure"], "")
            self.assertNotIn("push.example.test", created.content.decode())
            self.assertNotIn(body["keys"]["p256dh"], created.content.decode())
            self.assertNotIn(body["keys"]["auth"], created.content.decode())

            row = PushSubscription.objects.get(pk=subscription_id)
            expected_hash = salted_hmac(
                "push.endpoint", "https://push.example.test/device", algorithm="sha256"
            ).hexdigest()
            self.assertEqual(row.endpoint_hash, expected_hash)
            self.assertEqual(row.version, 1)
            self.assertEqual(row.generation, self.owner.account.generation)
            self.assertEqual(row.label, "Synthetic browser")
            self.assertEqual(row.last_seen, row.created)
            public_raw = push._decode_b64url(body["keys"]["p256dh"], "p256dh")
            auth_raw = push._decode_b64url(body["keys"]["auth"], "auth")
            self.assertNotIn(b"push.example.test", bytes(row.endpoint))
            self.assertNotIn(public_raw, bytes(row.p256dh))
            self.assertNotIn(auth_raw, bytes(row.auth))
            endpoint, sealed_public, sealed_auth = push.unseal_subscription(row)
            self.assertEqual(endpoint, "https://push.example.test/device")
            self.assertEqual(sealed_public, public_raw)
            self.assertEqual(sealed_auth, auth_raw)

            # Same account and endpoint is idempotent; rotated keys update the row.
            same = self.post_sub(self.client, body)
            self.assertEqual(same.status_code, 200)
            self.assertEqual(same.json()["subscriptionId"], subscription_id)
            row.refresh_from_db()
            self.assertEqual(row.version, 1)
            self.assertEqual(PushSubscription.objects.count(), 1)
            rotated = self.sub_body(
                "https://push.example.test/device", "Renamed browser"
            )
            changed = self.post_sub(self.client, rotated)
            self.assertEqual(changed.status_code, 200, changed.content)
            self.assertEqual(changed.json()["subscriptionId"], subscription_id)
            row.refresh_from_db()
            self.assertEqual(row.version, 2)
            self.assertEqual(row.label, "Renamed browser")
            endpoint, sealed_public, sealed_auth = push.unseal_subscription(row)
            self.assertEqual(endpoint, "https://push.example.test/device")
            self.assertEqual(
                sealed_public, push._decode_b64url(rotated["keys"]["p256dh"], "p256dh")
            )

            # Another account cannot claim the same active endpoint.
            other_body = self.sub_body("https://push.example.test/device", "Other")
            duplicate = self.post_sub(self.other_client, other_body)
            self.assertEqual(duplicate.status_code, 409)
            self.assertNotIn("Other", duplicate.content.decode())
            self.assertFalse(
                PushSubscription.objects.filter(account=self.other.account).exists()
            )

            # A disabled endpoint can be registered again as a new row.
            PushSubscription.objects.filter(pk=subscription_id).update(
                disabled_at=now(), failure="expired"
            )
            fresh = self.post_sub(self.client, self.sub_body())
            self.assertEqual(fresh.status_code, 200, fresh.content)
            self.assertNotEqual(fresh.json()["subscriptionId"], subscription_id)
            self.assertIsNotNone(
                PushSubscription.objects.get(pk=subscription_id).disabled_at
            )

            # Maximum ten active devices per account.
            for index in range(push.MAX_DEVICES - 1):
                response = self.post_sub(
                    self.client,
                    self.sub_body(f"https://push.example.test/device-{index}"),
                )
                self.assertEqual(response.status_code, 200, response.content)
            self.assertEqual(
                PushSubscription.objects.filter(
                    account=self.owner.account, disabled_at__isnull=True
                ).count(),
                push.MAX_DEVICES,
            )
            overflow = self.post_sub(
                self.client, self.sub_body("https://push.example.test/overflow")
            )
            self.assertEqual(overflow.status_code, 409)
            self.assertNotIn("overflow", overflow.content.decode())

            # Safe audit and log metadata only.
            created_logs = NotificationLog.objects.filter(
                action="push.subscription.created"
            )
            self.assertTrue(created_logs.exists())
            for created_log in created_logs:
                self.assertLessEqual(set(created_log.metadata), SAFE_LEDGER_KEYS)
                self.assertNotIn(
                    body["keys"]["p256dh"], json.dumps(created_log.metadata)
                )
                self.assertNotIn("push.example.test", json.dumps(created_log.metadata))
            for audit in Audit.objects.filter(source="notifications.notificationlog"):
                self.assertLessEqual(set(audit.metadata), SAFE_LEDGER_KEYS)
                self.assertNotIn("push.example.test", json.dumps(audit.metadata))
                self.assertNotIn(body["keys"]["p256dh"], json.dumps(audit.metadata))
            self.assertNotIn(
                self.push_raw.hex(), json.dumps(list(Audit.objects.values("metadata")))
            )
        verify()

    def test_missing_keys_fail_closed_redacted(self):
        Path(self.temp.name, "vault.key").unlink()
        body = self.sub_body()
        response = self.post_sub(self.client, body)
        self.assertEqual(response.status_code, 503)
        self.assertIn("unavailable", response.json()["detail"])
        self.assertNotIn(self.temp.name, response.content.decode())
        self.assertEqual(PushSubscription.objects.count(), 0)

        Path(self.temp.name, "push.key").unlink()
        listed = self.client.get("/api/notifications/subscriptions", secure=True)
        self.assertEqual(listed.status_code, 200)
        self.assertFalse(listed.json()["available"])
        self.assertEqual(listed.json()["publicKey"], "")
        self.assertIn("signing key is unavailable", listed.json()["reason"])
        self.assertNotIn(self.temp.name, listed.content.decode())
        self.assertEqual(self.post_sub(self.client, body).status_code, 503)

        # Restore both keys, register, then fail closed for test push.
        Path(self.temp.name, "vault.key").write_bytes(os.urandom(32))
        Path(self.temp.name, "push.key").write_bytes(self.push_raw)
        self.subscribe(self.client)
        Path(self.temp.name, "push.key").unlink()
        tested = self.post_sub(self.client, {"action": "test", "confirm": True})
        self.assertEqual(tested.status_code, 503)
        self.assertNotIn(self.temp.name, tested.content.decode())
        self.assertEqual(Notification.objects.filter(kind="test").count(), 0)

    def test_rename_remove_rate_limits_and_test_push_rules(self):
        subscription_id, _, _ = self.subscribe(self.client)
        other_id, _, _ = self.subscribe(
            self.other_client, "https://push.example.test/other"
        )

        renamed = self.post_sub(
            self.client,
            {"action": "rename", "id": subscription_id, "label": "Phone browser"},
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.json()["devices"][0]["label"], "Phone browser")
        self.assertEqual(
            PushSubscription.objects.get(pk=subscription_id).label, "Phone browser"
        )
        log = NotificationLog.objects.get(action="push.subscription.renamed")
        self.assertEqual(log.metadata, {"status": "active"})
        for bad in (
            {"action": "rename", "id": subscription_id, "label": ""},
            {"action": "rename", "id": subscription_id, "label": "x" * 81},
            {"action": "rename", "id": "bad", "label": "Valid"},
            {"action": "rename", "id": subscription_id, "label": "Valid", "extra": 1},
        ):
            self.assertEqual(self.post_sub(self.client, bad).status_code, 400, bad)
        foreign = self.post_sub(
            self.client,
            {"action": "rename", "id": other_id, "label": "Foreign rename"},
        )
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(
            PushSubscription.objects.get(pk=other_id).label, "Synthetic browser"
        )

        # Test push goes only to the caller's active devices and needs confirmation.
        tested = self.post_sub(self.client, {"action": "test", "confirm": True})
        self.assertEqual(tested.status_code, 200, tested.content)
        self.assertGreaterEqual(tested.json()["queued"], 1)
        test_notice = Notification.objects.get(kind="test")
        self.assertEqual(test_notice.subject, "Test notification")
        self.assertEqual(test_notice.account_id, self.owner.account.pk)
        self.assertEqual(
            set(
                PushDelivery.objects.filter(notification=test_notice).values_list(
                    "subscription_id", flat=True
                )
            ),
            {UUID(subscription_id)},
        )
        self.assertFalse(
            PushDelivery.objects.filter(
                notification=test_notice, subscription_id=other_id
            ).exists()
        )
        self.assertEqual(
            Notification.objects.filter(account=self.other.account).count(), 0
        )
        self.assertEqual(
            Event.objects.filter(action="notifications.push.test").count(), 1
        )

        # Confirmation must be exactly true and invalid calls create no notice.
        for body in (
            {"action": "test"},
            {"action": "test", "confirm": False},
            {"action": "test", "confirm": 1},
            {"action": "test", "confirm": True, "extra": 1},
        ):
            self.assertEqual(self.post_sub(self.client, body).status_code, 400, body)
        self.assertEqual(Notification.objects.filter(kind="test").count(), 1)

        # Rename and remove a device; remove is idempotent and cancels its queue only.
        second_id, _, _ = self.subscribe(
            self.client, "https://push.example.test/second", "Second"
        )
        second_test = self.post_sub(self.client, {"action": "test", "confirm": True})
        self.assertEqual(second_test.status_code, 200)
        latest = Notification.objects.filter(kind="test").order_by("-created").first()
        self.assertEqual(
            PushDelivery.objects.filter(notification=latest, status="queued").count(), 2
        )
        removed = self.post_sub(
            self.client, {"action": "remove", "id": subscription_id}
        )
        self.assertEqual(removed.status_code, 200, removed.content)
        removed_row = PushSubscription.objects.get(pk=subscription_id)
        self.assertIsNotNone(removed_row.disabled_at)
        self.assertEqual(removed_row.failure, "")
        self.assertTrue(
            all(
                not item["active"]
                for item in removed.json()["devices"]
                if item["id"] == subscription_id
            )
        )
        self.assertEqual(
            PushDelivery.objects.get(
                notification=latest, subscription_id=subscription_id
            ).status,
            "cancelled",
        )
        self.assertEqual(
            PushDelivery.objects.get(
                notification=latest, subscription_id=second_id
            ).status,
            "queued",
        )
        again = self.post_sub(self.client, {"action": "remove", "id": subscription_id})
        self.assertEqual(again.status_code, 200)
        self.assertEqual(
            NotificationLog.objects.filter(action="push.subscription.removed").count(),
            1,
        )
        foreign_remove = self.post_sub(
            self.client, {"action": "remove", "id": other_id}
        )
        self.assertEqual(foreign_remove.status_code, 404)
        self.assertIsNone(PushSubscription.objects.get(pk=other_id).disabled_at)
        self.assertEqual(
            self.post_sub(self.client, {"action": "remove", "id": "bad"}).status_code,
            400,
        )
        verify()

    def test_write_and_test_push_rate_limits_and_no_device(self):
        limited = operator("Limited")
        client = Client()
        client.force_login(limited)
        with patch.object(push, "WRITE_LIMIT", 2):
            first = self.subscribe(client, "https://push.example.test/limit-1")
            renamed = self.post_sub(
                client,
                {"action": "rename", "id": first[0], "label": "Limited browser"},
            )
            self.assertEqual(renamed.status_code, 200)
            third = self.post_sub(
                client,
                {"action": "rename", "id": first[0], "label": "Third label"},
            )
            self.assertEqual(third.status_code, 429)
            with patch.object(
                push, "now", return_value=datetime.now(UTC) + timedelta(minutes=11)
            ):
                after = self.post_sub(
                    client,
                    {"action": "rename", "id": first[0], "label": "Third label"},
                )
            self.assertEqual(after.status_code, 200, after.content)

        tester = operator("Tester")
        tester_client = Client()
        tester_client.force_login(tester)
        empty = self.post_sub(tester_client, {"action": "test", "confirm": True})
        self.assertEqual(empty.status_code, 400)
        self.subscribe(tester_client, "https://push.example.test/tester")
        for _ in range(push.TEST_PUSH_LIMIT):
            response = self.post_sub(tester_client, {"action": "test", "confirm": True})
            self.assertEqual(response.status_code, 200, response.content)
        blocked = self.post_sub(tester_client, {"action": "test", "confirm": True})
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("three per ten minutes", blocked.json()["detail"])
        self.assertEqual(
            Notification.objects.filter(account=tester.account, kind="test").count(), 3
        )
        with patch.object(push, "now", return_value=now() + timedelta(minutes=11)):
            reset = self.post_sub(tester_client, {"action": "test", "confirm": True})
        self.assertEqual(reset.status_code, 200, reset.content)
        self.assertEqual(
            Notification.objects.filter(account=tester.account, kind="test").count(), 4
        )
        self.assertEqual(
            set(
                NotificationLog.objects.filter(action="push.test.queued").values_list(
                    "metadata__kind", flat=True
                )
            ),
            {"test"},
        )
        verify()

    def test_account_isolation_and_serialized_test_notification(self):
        owner_id, _, _ = self.subscribe(self.client)
        self.set_prefs(
            self.owner.account,
            push_enabled=False,
            quiet_hours={"enabled": True, "start": "00:00", "end": "23:59"},
        )
        tested = self.post_sub(self.client, {"action": "test", "confirm": True})
        self.assertEqual(tested.status_code, 200, tested.content)
        notice = Notification.objects.get(kind="test")
        delivery = PushDelivery.objects.get(notification=notice)
        self.assertEqual(delivery.subscription_id, UUID(owner_id))
        self.assertEqual(delivery.status, "queued")
        self.assertEqual(delivery.not_before, delivery.next_attempt)
        self.assertIsNotNone(delivery.not_before)
        self.assertEqual(PushDelivery.objects.filter(notification=notice).count(), 1)
        listed = self.client.get("/api/notifications", secure=True).json()
        item = next(row for row in listed["items"] if row["id"] == str(notice.pk))
        self.assertEqual(item["kindLabel"], "Test notification")
        self.assertEqual(item["subject"], "Test notification")
        self.assertTrue(item["nextAction"]["blocked"])
        self.assertEqual(item["nextAction"]["url"], "")
        self.assertIn("test notification", item["nextAction"]["reason"].lower())
        self.assertEqual(
            self.other_client.get("/api/notifications", secure=True).json()["total"], 0
        )
        other_devices = self.other_client.get(
            "/api/notifications/subscriptions", secure=True
        ).json()["devices"]
        self.assertEqual(other_devices, [])
        owner_devices = self.client.get(
            "/api/notifications/subscriptions", secure=True
        ).json()["devices"]
        self.assertEqual(len(owner_devices), 1)
        self.assertNotIn("push.example.test", json.dumps(owner_devices))
        self.assertEqual(
            NotificationLog.objects.filter(action="push.test.queued").count(), 1
        )
        verify()


class EndpointSafetyTests(PushBase, TestCase):
    def setUp(self):
        super().setUp()
        self.setUpPush()

    def test_endpoint_validation_and_public_resolution(self):
        public = lambda host, port: ["93.184.216.34"]
        normalized, addresses = push.endpoint_targets(
            "https://PUSH.Example.TEST:443/a/b?x=1", resolver=public
        )
        self.assertEqual(normalized, "https://push.example.test/a/b?x=1")
        self.assertEqual(addresses, ("93.184.216.34",))
        normalized, _ = push.endpoint_targets(
            "https://push.example.test", resolver=public
        )
        self.assertEqual(normalized, "https://push.example.test/")
        for endpoint in (
            "http://push.example.test/x",
            "https://user@push.example.test/x",
            "https://push.example.test/x#frag",
            "https://push.example.test:444/x",
            "https://push.example.test\\x",
            "https://push.example.test/x y",
            "https://push.example.test/x\x00",
            "https://0.0.0.0/x",
            "https://10.1.2.3/x",
            "https://172.16.0.1/x",
            "https://192.168.1.1/x",
            "https://100.64.1.1/x",
            "https://127.0.0.1/x",
            "https://169.254.169.254/x",
            "https://224.0.0.1/x",
            "https://240.0.0.1/x",
            "https://[::1]/x",
            "https://[fc00::1]/x",
            "https://[fe80::1]/x",
            "https://[::ffff:127.0.0.1]/x",
        ):
            with self.assertRaises(push.EndpointError, msg=endpoint):
                push.endpoint_targets(endpoint, resolver=public)
        for answers in (
            ["10.0.0.1"],
            ["93.184.216.34", "10.0.0.1"],
            ["93.184.216.34", "127.0.0.1"],
            ["93.184.216.34", "100.64.0.1"],
            ["93.184.216.34", "224.0.0.1"],
            [],
            ["x"],
            [f"93.184.216.{index}" for index in range(20)],
        ):
            with self.assertRaises(push.EndpointError, msg=answers):
                push.endpoint_targets(
                    "https://push.example.test/x",
                    resolver=lambda host, port, a=answers: a,
                )

    def test_send_time_revalidation_blocks_transport_and_disables(self):
        owner = operator("Revalidated")
        client = Client()
        client.force_login(owner)
        self.set_prefs(owner.account)
        subscription_id, _, _ = self.subscribe(client)
        subscription = PushSubscription.objects.get(pk=subscription_id)
        first, first_delivery = self.queue_notification(owner.account, subscription)
        _second, second_delivery = self.queue_notification(owner.account, subscription)
        called = []
        with patch.object(
            push,
            "DEFAULT_RESOLVER",
            lambda host, port: ["10.0.0.1"],
        ):
            summary = push.run_push_worker(
                transport=lambda **kwargs: called.append(kwargs) or push.PushReply(201),
                vapid=push.load_vapid(),
                at=now() + timedelta(seconds=1),
            )
        self.assertEqual(called, [])
        self.assertGreaterEqual(summary["failed"], 1)
        first_delivery.refresh_from_db()
        second_delivery.refresh_from_db()
        subscription.refresh_from_db()
        self.assertEqual(first_delivery.status, "failed")
        self.assertEqual(first_delivery.failure, "rejected")
        self.assertEqual(second_delivery.status, "cancelled")
        self.assertIsNotNone(subscription.disabled_at)
        self.assertEqual(subscription.failure, "rejected")
        self.assertEqual(first.subject, "Synthetic safe notice")


class PushWorkerTests(PushBase, TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.setUpPush()
        self.owner = operator("WorkerOwner")
        self.client = Client()
        self.client.force_login(self.owner)
        self.set_prefs(self.owner.account)
        self.subscription_id, _, _ = self.subscribe(self.client)
        self.subscription = PushSubscription.objects.get(pk=self.subscription_id)

    def _transport(self, reply=None, error=None, calls=None):
        def send(**kwargs):
            if calls is not None:
                calls.append({"in_atomic": connection.in_atomic_block, **kwargs})
            if error is not None:
                raise error
            if callable(reply):
                return reply(len(calls) if calls is not None else 0, kwargs)
            return reply or push.PushReply(201)

        return send

    def test_dns_outage_and_worker_interruption_preserve_identity(self):
        _,delivery=self.queue_notification(self.owner.account,self.subscription)
        calls=[]
        blocked=push.run_push_worker(resolver=lambda *_:[],transport=self._transport(calls=calls))
        self.assertEqual(blocked["queued"],1)
        delivery.refresh_from_db()
        self.assertEqual(delivery.last_status,"dns")
        self.subscription.refresh_from_db()
        self.assertIsNone(self.subscription.disabled_at)
        start=delivery.next_attempt
        token,claimed=push._claim(start,1)
        self.assertEqual(claimed,[delivery.pk])
        self.assertFalse(push._claim(start,1)[1])
        later=start+timedelta(seconds=push.LEASE_SECONDS+1)
        retry,claimed=push._claim(later,1)
        for owner,result in ((token,"skipped"),(retry,"sent")):
            self.assertEqual(push._process_delivery(delivery.pk,owner,later,self._transport(calls=calls),
                self.public_resolver,push.load_vapid()),result)
        self.assertEqual(len(calls),1)

    def test_success_minimal_payload_and_transaction_boundary(self):
        notification, delivery = self.queue_notification(
            self.owner.account,
            self.subscription,
            priority="High",
            subject="Synthetic private subject",
        )
        fixed = now() + timedelta(seconds=1)
        calls = []
        summary = push.run_push_worker(
            transport=self._transport(push.PushReply(201), calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=fixed,
        )
        self.assertEqual(summary["claimed"], 1)
        self.assertEqual(summary["sent"], 1)
        self.assertEqual(len(calls), 1)
        call = calls[0]
        self.assertFalse(call["in_atomic"])
        self.assertEqual(call["endpoint"], "https://push.example.test/device")
        self.assertEqual(call["ip_address"], "93.184.216.34")
        self.assertEqual(call["timeout"], push.ATTEMPT_TIMEOUT)
        self.assertEqual(
            call["payload"],
            json.dumps(
                {
                    "v": 1,
                    "id": str(notification.pk),
                    "kind": notification.kind,
                    "priority": notification.priority,
                },
                separators=(",", ":"),
            ),
        )
        self.assertNotIn("Synthetic private subject", call["payload"])
        self.assertNotIn("push.example.test", call["payload"])
        self.assertEqual(len(call["p256dh"]), 65)
        self.assertEqual(len(call["auth"]), 16)
        delivery.refresh_from_db()
        self.subscription.refresh_from_db()
        self.assertEqual(delivery.status, "sent")
        self.assertEqual(delivery.attempts, 1)
        self.assertEqual(delivery.last_status, "2xx")
        self.assertEqual(delivery.sent_at, fixed)
        self.assertEqual(delivery.last_attempt, fixed)
        self.assertEqual(delivery.failure, "")
        self.assertIsNone(delivery.lease_owner)
        self.assertIsNone(delivery.lease_expires)
        self.assertEqual(self.subscription.last_success, fixed)
        self.assertEqual(self.subscription.failures, 0)
        self.assertEqual(self.subscription.failure, "")
        log = NotificationLog.objects.get(action="push.sent")
        self.assertLessEqual(set(log.metadata), SAFE_LEDGER_KEYS)
        self.assertNotIn("push.example.test", json.dumps(log.metadata))
        self.assertNotIn("Synthetic private subject", json.dumps(log.metadata))
        for audit in Audit.objects.filter(source="notifications.notificationlog"):
            self.assertLessEqual(set(audit.metadata), SAFE_LEDGER_KEYS)
            self.assertNotIn("push.example.test", json.dumps(audit.metadata))
        verify()

    def test_404_410_and_rejected_disable_and_cancel_siblings(self):
        for code, failure in (
            (404, "expired"),
            (410, "expired"),
            (400, "rejected"),
            (302, "rejected"),
        ):
            subscription_id, _, _ = self.subscribe(
                self.client,
                f"https://push.example.test/status-{code}",
                f"Status {code}",
            )
            subscription = PushSubscription.objects.get(pk=subscription_id)
            first, first_delivery = self.queue_notification(
                self.owner.account, subscription
            )
            second, second_delivery = self.queue_notification(
                self.owner.account, subscription
            )
            calls = []
            summary = push.run_push_worker(
                transport=self._transport(push.PushReply(code), calls=calls),
                resolver=self.public_resolver,
                vapid=push.load_vapid(),
                at=now() + timedelta(seconds=1),
            )
            self.assertEqual(summary["failed"], 1, code)
            self.assertEqual(len(calls), 1, code)
            first_delivery.refresh_from_db()
            second_delivery.refresh_from_db()
            subscription.refresh_from_db()
            self.assertEqual(first_delivery.status, "failed")
            self.assertEqual(first_delivery.failure, failure)
            self.assertEqual(first_delivery.attempts, 1)
            self.assertEqual(first_delivery.last_status, f"{code // 100}xx")
            self.assertEqual(second_delivery.status, "cancelled")
            self.assertIsNotNone(subscription.disabled_at)
            self.assertEqual(subscription.failure, failure)
            self.assertGreaterEqual(subscription.failures, 1)
            del first, second

    def test_retry_backoff_429_network_and_max_attempts(self):
        notification, delivery = self.queue_notification(
            self.owner.account, self.subscription, priority="Standard"
        )
        base = now() + timedelta(seconds=10)
        calls = []
        transport = self._transport(push.PushReply(500), calls=calls)
        expected_delays = [60, 300, 900, 3600]
        for index, delay in enumerate(expected_delays):
            at = base + timedelta(seconds=sum(expected_delays[:index]))
            push.run_push_worker(
                transport=transport,
                resolver=self.public_resolver,
                vapid=push.load_vapid(),
                at=at,
            )
            delivery.refresh_from_db()
            self.assertEqual(delivery.status, "queued")
            self.assertEqual(delivery.failure, "provider_error")
            self.assertEqual(delivery.attempts, index + 1)
            self.assertEqual(delivery.last_status, "5xx")
            self.assertEqual(delivery.next_attempt, at + timedelta(seconds=delay))
        at = base + timedelta(seconds=sum(expected_delays))
        push.run_push_worker(
            transport=transport,
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=at,
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, "failed")
        self.assertEqual(delivery.failure, "expired")
        self.assertEqual(delivery.attempts, 5)
        self.assertIsNone(delivery.next_attempt)
        self.assertEqual(len(calls), 5)
        push.run_push_worker(
            transport=transport,
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=at + timedelta(hours=1),
        )
        self.assertEqual(len(calls), 5)
        self.subscription.refresh_from_db()
        self.assertIsNone(self.subscription.disabled_at)
        self.assertEqual(self.subscription.failures, 5)
        self.assertEqual(notification.subject, "Synthetic safe notice")

        # 429 Retry-After is bounded; invalid headers fall back to backoff.
        sub2_id, _, _ = self.subscribe(
            self.client, "https://push.example.test/rate", "Rate"
        )
        sub2 = PushSubscription.objects.get(pk=sub2_id)
        _, d2 = self.queue_notification(self.owner.account, sub2)
        calls2 = []
        transport2 = self._transport(push.PushReply(429, "120"), calls=calls2)
        push.run_push_worker(
            transport=transport2,
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=base,
        )
        d2.refresh_from_db()
        self.assertEqual(d2.status, "queued")
        self.assertEqual(d2.failure, "rate_limited")
        self.assertEqual(d2.last_status, "4xx")
        self.assertEqual(d2.next_attempt, base + timedelta(seconds=120))
        transport3 = self._transport(push.PushReply(429, "999999"))
        push.run_push_worker(
            transport=transport3,
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=base + timedelta(seconds=120),
        )
        d2.refresh_from_db()
        self.assertEqual(d2.next_attempt, base + timedelta(seconds=120 + 3600))
        transport4 = self._transport(push.PushReply(429, "not-a-number"))
        push.run_push_worker(
            transport=transport4,
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=base + timedelta(seconds=120 + 3600),
        )
        d2.refresh_from_db()
        self.assertEqual(d2.attempts, 3)
        self.assertEqual(
            d2.next_attempt,
            base + timedelta(seconds=120 + 3600 + 900),
        )

        # Network timeout retries with a safe category and status marker.
        sub3_id, _, _ = self.subscribe(
            self.client, "https://push.example.test/timeout", "Timeout"
        )
        sub3 = PushSubscription.objects.get(pk=sub3_id)
        _, d3 = self.queue_notification(self.owner.account, sub3)
        push.run_push_worker(
            transport=self._transport(error=TimeoutError()),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=base,
        )
        d3.refresh_from_db()
        self.assertEqual(d3.status, "queued")
        self.assertEqual(d3.failure, "network")
        self.assertEqual(d3.last_status, "timeout")
        self.assertEqual(d3.next_attempt, base + timedelta(seconds=60))
        self.assertEqual(d3.attempts, 1)

    def test_quiet_hours_recheck_source_prefs_account_and_expiry(self):
        snapshot = {"timezone": "Europe/Berlin", "label": "Berlin"}
        fixed = datetime(2026, 1, 15, 22, 30, tzinfo=UTC)
        quiet_end = datetime(2026, 1, 16, 6, 0, tzinfo=UTC)
        self.set_prefs(
            self.owner.account,
            quiet_hours={"enabled": True, "start": "22:00", "end": "07:00"},
        )
        notification, delivery = self.queue_notification(
            self.owner.account,
            self.subscription,
            kind="reminder",
            priority="Standard",
            not_before=fixed,
            next_attempt=fixed,
        )
        calls = []
        with patch(
            "notifications.preferences.business_calendar.current",
            return_value=snapshot,
        ):
            summary = push.run_push_worker(
                transport=self._transport(calls=calls),
                resolver=self.public_resolver,
                vapid=push.load_vapid(),
                at=fixed,
            )
        self.assertEqual(calls, [])
        self.assertEqual(summary["queued"], 1)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, "queued")
        self.assertEqual(delivery.not_before, quiet_end)
        self.assertEqual(delivery.next_attempt, quiet_end)
        self.assertEqual(delivery.attempts, 0)
        self.assertIsNone(delivery.lease_owner)

        # A later send after the quiet window succeeds.
        with patch(
            "notifications.preferences.business_calendar.current",
            return_value=snapshot,
        ):
            push.run_push_worker(
                transport=self._transport(push.PushReply(201)),
                resolver=self.public_resolver,
                vapid=push.load_vapid(),
                at=quiet_end,
            )
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, "sent")

        # Preferences changed off cancel the queued delivery without sending.
        self.set_prefs(self.owner.account, push_enabled=False)
        _, d_pref = self.queue_notification(
            self.owner.account, self.subscription, kind="reminder"
        )
        calls = []
        push.run_push_worker(
            transport=self._transport(calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=now() + timedelta(seconds=2),
        )
        d_pref.refresh_from_db()
        self.assertEqual(calls, [])
        self.assertEqual(d_pref.status, "cancelled")

        # Resolved, dismissed and read notifications cancel without sending.
        self.set_prefs(self.owner.account)
        for field in ("read_at", "dismissed_at", "resolved_at"):
            notice, row = self.queue_notification(
                self.owner.account, self.subscription, kind="reminder"
            )
            changes = {field: now()}
            if field == "resolved_at":
                changes["resolution"] = "source_closed"
            Notification.objects.filter(pk=notice.pk).update(**changes)
            calls = []
            push.run_push_worker(
                transport=self._transport(calls=calls),
                resolver=self.public_resolver,
                vapid=push.load_vapid(),
                at=now() + timedelta(seconds=2),
            )
            row.refresh_from_db()
            self.assertEqual(calls, [], field)
            self.assertEqual(row.status, "cancelled", field)

        # Account generation changes cancel and disable the subscription.
        other_id, _, _ = self.subscribe(
            self.client, "https://push.example.test/expired", "Expired"
        )
        other = PushSubscription.objects.get(pk=other_id)
        _, generation_row = self.queue_notification(
            self.owner.account, self.subscription, kind="reminder"
        )
        new_generation = self.owner.account.generation + 1
        Account.objects.filter(pk=self.owner.account.pk).update(
            generation=new_generation
        )
        PushSubscription.objects.filter(pk=other_id).update(generation=new_generation)
        calls = []
        push.run_push_worker(
            transport=self._transport(calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=now() + timedelta(seconds=2),
        )
        generation_row.refresh_from_db()
        self.subscription.refresh_from_db()
        self.assertEqual(calls, [])
        self.assertEqual(generation_row.status, "cancelled")
        self.assertIsNotNone(self.subscription.disabled_at)
        self.assertEqual(self.subscription.failure, "expired")

        # 24 hour expiry fails without contacting the transport.
        old = now() - push.DELIVERY_EXPIRY - timedelta(seconds=5)
        _, expired_row = self.queue_notification(
            self.owner.account,
            other,
            kind="test",
            priority="Standard",
            created=old,
            next_attempt=now() - timedelta(seconds=1),
        )
        calls = []
        push.run_push_worker(
            transport=self._transport(calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=now(),
        )
        expired_row.refresh_from_db()
        self.assertEqual(calls, [])
        self.assertEqual(expired_row.status, "failed")
        self.assertEqual(expired_row.failure, "expired")
        self.assertEqual(expired_row.attempts, 0)
        del notification

    def test_source_resolution_and_account_eligibility_cancel(self):
        self.set_prefs(self.owner.account)
        missing = Notification.objects.create(
            account=self.owner.account,
            kind="reminder",
            priority="Standard",
            source_type="task",
            source_id=uuid4(),
            subject="Synthetic missing source",
            reference="",
            target="/projects/" + str(uuid4()),
            dedupe_key="synthetic:" + uuid4().hex,
        )
        row = PushDelivery.objects.create(
            notification=missing,
            subscription=self.subscription,
            status="queued",
            next_attempt=now(),
        )
        calls = []
        push.run_push_worker(
            transport=self._transport(calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=now() + timedelta(seconds=1),
        )
        row.refresh_from_db()
        self.assertEqual(calls, [])
        self.assertEqual(row.status, "cancelled")

        Account.objects.filter(pk=self.owner.account.pk).update(required=True)
        _, required_row = self.queue_notification(
            self.owner.account, self.subscription, kind="test", priority="Standard"
        )
        calls = []
        push.run_push_worker(
            transport=self._transport(calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=now() + timedelta(seconds=2),
        )
        required_row.refresh_from_db()
        self.assertEqual(calls, [])
        self.assertEqual(required_row.status, "cancelled")
        Account.objects.filter(pk=self.owner.account.pk).update(required=False)
        User.objects.filter(pk=self.owner.pk).update(is_active=False)
        _, inactive_row = self.queue_notification(
            self.owner.account, self.subscription, kind="test", priority="Standard"
        )
        calls = []
        push.run_push_worker(
            transport=self._transport(calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=now() + timedelta(seconds=3),
        )
        inactive_row.refresh_from_db()
        self.assertEqual(calls, [])
        self.assertEqual(inactive_row.status, "cancelled")

    def test_batch_limit_lease_skip_and_missing_keys(self):
        notices = []
        for _ in range(25):
            notice = Notification.objects.create(
                account=self.owner.account,
                kind="test",
                priority="Standard",
                source_type="test",
                source_id=uuid4(),
                subject="Test notification",
                reference="",
                target="",
                dedupe_key="batch:" + uuid4().hex,
            )
            PushDelivery.objects.create(
                notification=notice,
                subscription=self.subscription,
                status="queued",
                next_attempt=now(),
            )
            notices.append(notice)
        calls = []
        fixed = now() + timedelta(seconds=1)
        first = push.run_push_worker(
            transport=self._transport(push.PushReply(201), calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=fixed,
            limit=100,
        )
        self.assertEqual(first["claimed"], 20)
        self.assertEqual(first["sent"], 20)
        self.assertEqual(len(calls), 20)
        self.assertEqual(PushDelivery.objects.filter(status="queued").count(), 5)
        second = push.run_push_worker(
            transport=self._transport(push.PushReply(201), calls=calls),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=fixed + timedelta(seconds=1),
            limit=20,
        )
        self.assertEqual(second["claimed"], 5)
        self.assertEqual(second["sent"], 5)
        self.assertEqual(PushDelivery.objects.filter(status="sent").count(), 25)

        # A live lease prevents another worker from claiming the row.
        lease_notice = Notification.objects.create(
            account=self.owner.account,
            kind="test",
            priority="Standard",
            source_type="test",
            source_id=uuid4(),
            subject="Test notification",
            reference="",
            target="",
            dedupe_key="lease:" + uuid4().hex,
        )
        lease_row = PushDelivery.objects.create(
            notification=lease_notice,
            subscription=self.subscription,
            status="queued",
            next_attempt=fixed,
            lease_owner=uuid4(),
            lease_expires=fixed + timedelta(seconds=60),
        )
        skipped = push.run_push_worker(
            transport=self._transport(push.PushReply(201)),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=fixed + timedelta(seconds=2),
        )
        self.assertEqual(skipped["claimed"], 0)
        lease_row.refresh_from_db()
        self.assertEqual(lease_row.status, "queued")
        lease_row.lease_expires = fixed - timedelta(seconds=1)
        lease_row.save(update_fields=["lease_expires"])
        reclaimed = push.run_push_worker(
            transport=self._transport(push.PushReply(201)),
            resolver=self.public_resolver,
            vapid=push.load_vapid(),
            at=fixed + timedelta(seconds=3),
        )
        self.assertEqual(reclaimed["sent"], 1)

        # Missing signing key or storage key fails closed without sending or consuming rows.
        leftover = Notification.objects.create(
            account=self.owner.account,
            kind="test",
            priority="Standard",
            source_type="test",
            source_id=uuid4(),
            subject="Test notification",
            reference="",
            target="",
            dedupe_key="missing:" + uuid4().hex,
        )
        missing_row = PushDelivery.objects.create(
            notification=leftover,
            subscription=self.subscription,
            status="queued",
            next_attempt=now(),
        )
        push_path = Path(self.temp.name, "push.key")
        push_bytes = push_path.read_bytes()
        push_path.unlink()
        calls = []
        skipped_key = push.run_push_worker(
            transport=self._transport(calls=calls),
            resolver=self.public_resolver,
            at=now() + timedelta(seconds=4),
        )
        self.assertEqual(skipped_key["skipped"], "key_unavailable")
        self.assertEqual(calls, [])
        missing_row.refresh_from_db()
        self.assertEqual(missing_row.status, "queued")
        self.assertEqual(missing_row.attempts, 0)
        unavailable = self.client.get(
            "/api/notifications/subscriptions", secure=True
        ).json()
        self.assertFalse(unavailable["available"])
        self.assertNotIn(self.temp.name, json.dumps(unavailable))
        push_path.write_bytes(b"invalid-key")
        self.assertEqual(self.post_sub(self.client, self.sub_body()).status_code, 503)
        push_path.write_bytes(push_bytes)
        vault_path = Path(self.temp.name, "vault.key")
        vault_bytes = vault_path.read_bytes()
        vault_path.unlink()
        skipped_storage = push.run_push_worker(
            transport=self._transport(calls=calls),
            resolver=self.public_resolver,
            at=now() + timedelta(seconds=5),
        )
        self.assertEqual(skipped_storage["skipped"], "storage_key_unavailable")
        missing_row.refresh_from_db()
        self.assertEqual(missing_row.status, "queued")
        vault_path.write_bytes(vault_bytes)

    def test_process_workflows_calls_bounded_push_worker(self):
        with (
            patch(
                "workflows.management.commands.process_workflows.drain"
            ) as drain_mock,
            patch("workflows.management.commands.process_workflows.provider_sync.run"),
            patch(
                "workflows.management.commands.process_workflows.website_workflow.tick"
            ),
            patch("workflows.management.commands.process_workflows.mail_sync.tick"),
            patch(
                "workflows.management.commands.process_workflows.run_push_worker"
            ) as push_mock,
        ):
            call_command("process_workflows")
        drain_mock.assert_called_once()
        push_mock.assert_called_once_with()

    def test_vapid_raw_and_pem_and_public_key(self):
        raw_vapid = push.load_vapid()
        self.assertEqual(push.public_key(raw_vapid), expected_public(self.push_raw))
        pem = ec.derive_private_key(
            int.from_bytes(self.push_raw, "big"), ec.SECP256R1()
        ).private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        Path(self.temp.name, "push.key").write_bytes(pem)
        pem_vapid = push.load_vapid()
        self.assertEqual(push.public_key(pem_vapid), expected_public(self.push_raw))
        # A different raw key must produce a different public key.
        Path(self.temp.name, "push.key").write_bytes(os.urandom(32))
        self.assertNotEqual(
            push.public_key(push.load_vapid()), expected_public(self.push_raw)
        )
        # Reject unsupported lengths and malformed PEM.
        for value in (
            b"",
            b"short",
            b"-----BEGIN PRIVATE KEY-----\ninvalid\n-----END PRIVATE KEY-----\n",
        ):
            Path(self.temp.name, "push.key").write_bytes(value)
            with self.assertRaises(push.PushUnavailable):
                push.load_vapid()


class PushLifecycleTests(PushBase, TestCase):
    def setUp(self):
        super().setUp()
        self.setUpPush()
        self.owner = operator("LifecycleOwner")
        self.password = "Synthetic-Password-2026!"
        self.target = operator("LifecycleTarget", password=self.password)
        self.admin = User.objects.create_superuser("LifecycleAdmin")
        self.admin_client = Client()
        self.admin_client.force_login(self.admin)
        self.client = Client()
        self.client.force_login(self.owner)

    def test_password_change_revokes_devices_and_queued_deliveries(self):
        client = Client()
        client.force_login(self.target)
        body = self.sub_body("https://push.example.test/password", "Password device")
        response = self.post_sub(client, body)
        self.assertEqual(response.status_code, 200, response.content)
        subscription = PushSubscription.objects.get(
            pk=response.json()["subscriptionId"]
        )
        _, delivery = self.queue_notification(self.target.account, subscription)
        changed = client.post(
            "/api/password",
            {
                "current": self.password,
                "password": "Synthetic-Replacement-2026!",
            },
            secure=True,
        )
        self.assertEqual(changed.status_code, 200, changed.content)
        subscription.refresh_from_db()
        delivery.refresh_from_db()
        self.assertIsNotNone(subscription.disabled_at)
        self.assertEqual(subscription.failure, "expired")
        self.assertEqual(delivery.status, "cancelled")
        self.assertIsNone(delivery.next_attempt)
        self.assertTrue(
            NotificationLog.objects.filter(
                action="push.subscription.revoked", subject=subscription.pk
            ).exists()
        )
        verify()

    def test_admin_operations_revoke_devices_and_deliveries(self):
        for op in ("reset", "require", "disable", "revoke", "retire"):
            target = operator("Target" + op, password="Synthetic-Target-Password-2026!")
            client = Client()
            client.force_login(target)
            response = self.post_sub(
                client,
                self.sub_body(f"https://push.example.test/{op}", f"Device {op}"),
            )
            self.assertEqual(response.status_code, 200, response.content)
            subscription = PushSubscription.objects.get(
                pk=response.json()["subscriptionId"]
            )
            _, delivery = self.queue_notification(target.account, subscription)
            target.account.refresh_from_db()
            body = {
                "action": op,
                "id": str(target.account.pk),
                "version": target.account.version,
                "confirm": "yes",
            }
            if op == "reset":
                body["password"] = "Synthetic-Reset-Password-2026!"
            result = self.admin_client.post("/api/admin/manage", body, secure=True)
            self.assertEqual(result.status_code, 200, (op, result.content))
            subscription.refresh_from_db()
            delivery.refresh_from_db()
            self.assertIsNotNone(subscription.disabled_at, op)
            self.assertEqual(subscription.failure, "expired", op)
            self.assertEqual(delivery.status, "cancelled", op)
            if op == "disable":
                target.account.refresh_from_db()
                reactivated = self.admin_client.post(
                    "/api/admin/manage",
                    {
                        "action": "reactivate",
                        "id": str(target.account.pk),
                        "version": target.account.version,
                        "confirm": "yes",
                    },
                    secure=True,
                )
                self.assertEqual(reactivated.status_code, 200, reactivated.content)
                subscription.refresh_from_db()
                self.assertIsNotNone(subscription.disabled_at)
        verify()

    def test_sign_out_revokes_supplied_device_and_cancels_queued(self):
        client = Client()
        client.force_login(self.target)
        first_id, _, _ = self.subscribe(
            client, "https://push.example.test/logout-1", "Logout one"
        )
        second_id, _, _ = self.subscribe(
            client, "https://push.example.test/logout-2", "Logout two"
        )
        first = PushSubscription.objects.get(pk=first_id)
        second = PushSubscription.objects.get(pk=second_id)
        _, first_delivery = self.queue_notification(self.target.account, first)
        _, second_delivery = self.queue_notification(self.target.account, second)
        # A foreign subscription id never revokes another account's device.
        foreign = self.client.post(
            "/api/logout",
            json.dumps({"subscription": second_id}),
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(foreign.status_code, 200)
        second.refresh_from_db()
        self.assertIsNone(second.disabled_at)

        client.force_login(self.target)
        signed_out = client.post(
            "/api/logout",
            json.dumps({"subscription": first_id}),
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(signed_out.status_code, 200)
        first.refresh_from_db()
        second.refresh_from_db()
        first_delivery.refresh_from_db()
        second_delivery.refresh_from_db()
        self.assertIsNotNone(first.disabled_at)
        self.assertEqual(first.failure, "expired")
        self.assertIsNone(second.disabled_at)
        self.assertEqual(first_delivery.status, "cancelled")
        self.assertEqual(second_delivery.status, "cancelled")
        self.assertEqual(
            NotificationLog.objects.filter(
                action="push.subscription.revoked", subject=first.pk
            ).count(),
            1,
        )
        verify()

    def test_endpoint_sign_out_variant_and_no_body(self):
        client = Client()
        client.force_login(self.target)
        endpoint = "https://push.example.test/signout-endpoint"
        id_from_body, _, _ = self.subscribe(client, endpoint)
        subscription = PushSubscription.objects.get(pk=id_from_body)
        _, delivery = self.queue_notification(self.target.account, subscription)
        signed_out = client.post(
            "/api/logout",
            json.dumps({"endpoint": endpoint}),
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(signed_out.status_code, 200)
        subscription.refresh_from_db()
        delivery.refresh_from_db()
        self.assertIsNotNone(subscription.disabled_at)
        self.assertEqual(delivery.status, "cancelled")
        # No body cancels queued deliveries while leaving device rows active.
        client.force_login(self.target)
        new_id, _, _ = self.subscribe(
            client, "https://push.example.test/no-body", "No body"
        )
        new_sub = PushSubscription.objects.get(pk=new_id)
        _, new_delivery = self.queue_notification(self.target.account, new_sub)
        plain = client.post("/api/logout", secure=True)
        self.assertEqual(plain.status_code, 200)
        new_sub.refresh_from_db()
        new_delivery.refresh_from_db()
        self.assertIsNone(new_sub.disabled_at)
        self.assertEqual(new_delivery.status, "cancelled")
        verify()

    def test_account_isolation_and_runtime_attempts(self):
        self.assertEqual(Attempt.objects.count(), 0)
        self.subscribe(self.client, "https://push.example.test/iso-a", "Iso A")
        self.assertGreater(Attempt.objects.count(), 0)
        self.assertEqual(
            PushSubscription.objects.filter(account=self.owner.account).count(), 1
        )
        self.assertEqual(
            PushSubscription.objects.filter(account=self.target.account).count(), 0
        )
        devices = self.client.get(
            "/api/notifications/subscriptions", secure=True
        ).json()["devices"]
        self.assertEqual([item["label"] for item in devices], ["Iso A"])
        target_client = Client()
        target_client.force_login(self.target)
        self.assertEqual(
            target_client.get("/api/notifications/subscriptions", secure=True).json()[
                "devices"
            ],
            [],
        )
        verify()
