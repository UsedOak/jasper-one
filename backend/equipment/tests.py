import base64
import os
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

from customers.models import Customer, Location
from django.contrib.auth.models import User
from django.db import DatabaseError, transaction
from django.test import Client, TestCase, override_settings

from .api import period
from .models import Asset, Backup, Event, Label, Warranty


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class EquipmentTests(TestCase):
    def setUp(self):
        self.password = os.urandom(20).hex()
        self.owner = User.objects.create_superuser("operator", password=self.password)
        self.client.force_login(self.owner)
        self.c, self.other = [
            Customer.objects.create(name=n, kind="Business", status="Client")
            for n in ("QA Field", "QA Office")
        ]
        self.a = Asset.objects.create(customer=self.c, name="Synthetic switch")
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.key = Path(root.name) / "vault.key"
        self.key.write_bytes(os.urandom(32))
        env = patch.dict(os.environ, CREDENTIALS_DIRECTORY=root.name)
        env.start()
        self.addCleanup(env.stop)

    def send(self, action, status=200, vault=False, **d):
        self.a.refresh_from_db()
        payload = dict(id=self.a.id, version=self.a.version, action=action)
        payload.update(d)
        r = self.client.post(
            "/api/equipment" + ("/vault" if vault else ""),
            payload,
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(r.status_code, status, r.content[:180])
        return r

    def test_registry_relocate_and_retire(self):
        site = Location.objects.create(
            customer=self.other, name="Bench", address="Example"
        )
        self.send("edit", 404, name="Switch", customer=self.c.pk, location=site.pk)
        self.send("edit", 400, name="Switch", customer=self.other.pk, location=site.pk)
        self.send(
            "edit",
            name="Access",
            customer=self.other.pk,
            location=site.pk,
            mac="abcdef012345",
            reason="QA move",
            confirmed=True,
        )
        self.send("edit", 409, version=1)
        self.assertEqual(
            self.send("list", q="acces").json()["items"][0]["mac"], "AB:CD:EF:01:23:45"
        )
        self.send("retire", reason="QA retired")
        self.send("note", 403, reason="blocked")
        self.assertEqual(self.send("list").json()["count"], 0)
        self.assertEqual(len(self.send("detail").json()["events"]), 2)
        with self.assertRaises(DatabaseError), transaction.atomic():
            Asset.objects.filter(pk=self.a.id).update(number=900)

    def test_customer_merge(self):
        site = Location.objects.create(customer=self.c, name="Annex", address="Sample")
        self.a.location = site
        self.a.save()
        self.send("assign", payload="lobby", version=0, customer=self.c.id,
                  purpose="Entrance", confirmed=True)
        def merge(**data):
            return self.client.post(f"/api/customers/{self.other.id}/merge",
                {"source": self.c.number, "version": self.other.version, **data},
                secure=True, content_type="application/json")
        preview = merge(action="preview").json()
        self.assertEqual(preview["move"]["equipment"], [str(self.a.id)])
        self.assertEqual(len(preview["move"]["labels"]), 1)
        r = merge(action="confirm", token=preview["token"], confirmed=True, reason="Synthetic merge",
                  choices={key:"keep" for key in preview["conflicts"]})
        self.assertEqual(r.status_code, 200)
        self.a.refresh_from_db()
        self.assertEqual(self.a.customer, self.other)
        self.assertEqual(self.a.location.customer, self.other)
        self.assertEqual(Label.objects.get().customer, self.other)
        self.send("create", 403, customer=self.c.id, name="Retired customer")

    def test_dates(self):
        w = Warranty()
        today = date(2028, 2, 29)
        self.assertEqual(period(w, today), ("Unknown", None))
        w.expires = date(2028, 3, 1)
        self.assertEqual(period(w, today), ("Expiring", 1))
        w.warning = 0
        self.assertEqual(period(w, today), ("Active", 1))
        w.warning = 1
        self.assertEqual(period(w, today), ("Expiring", 1))
        self.assertEqual(period(w, w.expires), ("Expiring", 0))
        self.assertEqual(period(w, date(2028, 3, 2)), ("Expired", 0))
        w.start = w.expires
        self.assertEqual(period(w, today), ("Upcoming", None))
        self.send(
            "warranty",
            400,
            kind="Manufacturer",
            start="2028-03-01",
            expires="2028-02-29",
        )
        self.send("warranty", kind="Manufacturer", expires="2028-02-29", warning=10)
        self.send("warranty", kind="Manufacturer", expires=None)
        self.assertEqual(self.send("detail").json()["coverage"][0]["status"], "Unknown")

    def test_qr(self):
        payload = " https://example.invalid/<script> "
        data = dict(
            payload=payload,
            confirmed=True,
            version=0,
            asset=self.a.pk,
            purpose="Chassis",
        )
        self.send("assign", **data)
        self.send("assign", 409, **data)
        self.assertEqual(Label.objects.get().payload, payload)
        detail = self.send("lookup", payload=payload).json()
        self.assertTrue(detail["url"].startswith("/equipment/"))
        data.pop("asset")
        data.update(label=detail["label"], version=1, customer=self.other.pk)
        from core.test_accounts import operator
        self.client.force_login(operator("QR reviewer"))
        self.send("assign", 400, **data)
        self.client.force_login(self.owner)
        self.send("assign", reason="QA new owner", **data)
        self.send("retireCode", 409, reason="Stale", **data)
        data.update(version=2)
        self.send("retireCode", reason="Label damaged", **data)
        self.assertEqual(len(self.send("lookup", payload=payload).json()["history"]), 4)
        self.assertFalse(
            Event.objects.filter(reason__contains="example.invalid").exists()
        )

    def test_restricted(self):
        for status in ("Archived", "Do Not Engage"):
            self.c.status = status
            self.c.save()
            self.send("create", 403, customer=self.c.id, name="Test")
            self.send(
                "assign",
                403,
                payload="sample",
                asset=self.a.id,
                version=0,
                confirmed=True,
                purpose="Label",
            )
            self.send("detail")
            self.send("note", 403, reason="Test")
        self.client.force_login(User.objects.create_user("user", is_staff=True))
        self.send("detail", 403)
        self.send("unlock", 403, True, password=self.password)
        self.client.logout()
        self.send("list", 403)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post("/api/equipment", {}, secure=True).status_code, 403)

    def test_power_vault(self):
        from core.test_accounts import operator
        self.client.force_login(operator(password=self.password))
        self.test_vault()

    def test_vault(self):
        self.send("history", 403, True)
        self.send("unlock", 403, True, password="wrong")
        self.send("unlock", 200, True, password=self.password)
        for value in (b"synthetic config\nA", b"synthetic config\nB"):
            self.send(
                "upload",
                200,
                True,
                filename="qa.cfg",
                notes="private revision",
                compatibility="test",
                content=base64.b64encode(value).decode(),
            )
        first, last = Backup.objects.order_by("revision")
        self.assertNotIn(b"synthetic", first.encrypted)
        self.assertNotIn(b"private revision", first.encrypted)
        self.assertEqual(
            self.send("history", 200, True).json()["items"][0]["revision"], 2
        )
        self.assertEqual(
            self.send("compare", 200, True, backup=first.pk, other=last.pk).json()[
                "added"
            ],
            1,
        )
        r = self.send("download", 200, True, backup=first.id)
        self.assertEqual(r.content, b"synthetic config\nA")
        self.assertEqual(r["Cache-Control"], "no-store")
        self.assertTrue(
            Event.objects.filter(action="Configuration downloaded").exists()
        )
        self.send(
            "history",
            403,
            True,
            id=Asset.objects.create(customer=self.c, name="Second").id,
        )
        with self.assertRaises(DatabaseError),transaction.atomic():
            Backup.objects.filter(pk=first.pk).update(encrypted=last.encrypted)
        from .vault import unpack
        from cryptography.exceptions import InvalidTag
        first.encrypted = last.encrypted
        with self.assertRaises(InvalidTag):
            unpack(first)
        self.key.write_bytes(os.urandom(32))
        self.send("download", 422, True, backup=last.id)
        self.send("upload",422,True,filename="qa.cfg",notes="key change",compatibility="sample",content="YQ==")
        self.assertEqual(Backup.objects.count(),2)
        session = self.client.session
        session["vault"] = [str(self.a.id), 0]
        session.save()
        self.send("download", 403, True, backup=last.id)

    def test_qr_exact_and_customer_boundary(self):
        self.send("assign",payload="opaque",confirmed=True,customer=self.c.id,purpose="Lobby",version=0)
        self.assertEqual(self.send("lookup",payload="OPAQUE").json(), {"version":0})
        self.send("assign",409,payload="opaque",version=1,confirmed=True,asset=self.a.id,
                  purpose="Sample",reason="Missing label reference")
        self.send("assign",400,payload="abc",confirmed=True,asset=self.a.id,
                  customer=self.c.id,version=0,purpose="Invalid")
        self.assertEqual(Label.objects.count(), 1)

    def test_throttle(self):
        for _ in range(5):
            self.send("unlock", 403, True, password="bad")
        self.send("unlock", 429, True, password=self.password)
