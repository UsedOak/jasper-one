from datetime import timedelta
from django.contrib.auth.models import User
from django.db import DatabaseError, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from customers.models import Activity, Customer, Contact, Person
from equipment.models import Asset, Backup, Label, Warranty, Event
from files.models import Node
from .ledger import publish, record_history, replay, verify
from .models import Audit, Business
from .search import providers, results


class FoundationTests(TestCase):
    def setUp(self):
        self.actor = User.objects.create_superuser("owner")
        self.client.force_login(self.actor)
        self.c = Customer.objects.create(
            name="Tideglass", kind="Business", status="Client"
        )
        self.a = Asset.objects.create(
            customer=self.c,
            name="Router",
            manufacturer="Nebula",
            serial="QX779",
            model="Astro",
            mac="AA:BB:CC:11:22:33",
        )

    def log(self):
        return record_history(
            Activity,
            customer=self.c,
            actor=self.actor,
            subject=self.c.pk,
            action="Relationship changed",
            version=2,
            reason="private written justification",
            changes={"status": ["Lead", "Client"], "notes": "excluded"},
        )

    def test_chain_replay_and_idempotency(self):
        row = self.log()
        publish(row)
        record_history(
            Event,
            actor=self.actor,
            customer=self.c,
            asset=self.a,
            action="Equipment assigned",
        )
        self.assertEqual(verify()[0], 2)
        self.assertEqual(
            [r.action for r in replay()],
            ["customer.status_changed", "equipment.created"],
        )
        self.assertEqual(replay(1)[0].schema, 1)
        self.assertEqual(
            replay()[0].metadata, {"status": ["Lead", "Client"], "version": 2}
        )
        self.assertNotIn("private", str(Audit.objects.first().metadata))
        with override_settings(SECRET_KEY="different"), self.assertRaises(ValueError):
            verify()
        for model in (Audit, Business, Activity):
            with self.assertRaises(DatabaseError), transaction.atomic():
                model.objects.update(action="altered")
            with self.assertRaises(DatabaseError), transaction.atomic():
                model.objects.all().delete()
        self.assertEqual(verify()[0], 2)

    def test_correct_by_append(self):
        from uuid import uuid4
        from .ledger import correct

        self.log()
        record_history(
            Activity,
            customer=self.c,
            actor=self.actor,
            subject=self.c.pk,
            action="Customer updated",
            version=3,
            reason="Corrected entry",
        )
        a, b = Audit.objects.order_by("position")
        key = uuid4()
        self.assertEqual(correct(a, b, self.actor, key), correct(a, b, self.actor, key))
        self.assertEqual(verify()[0], 3)
        self.assertEqual(Business.objects.count(), 2)

    def test_wrong_location_blocked_by_database(self):
        from django.db import connection
        from customers.models import Location

        other = Customer.objects.create(name="Other", kind="Business", status="Client")
        place = Location.objects.create(customer=other, name="Bench", address="Example")
        with self.assertRaises(DatabaseError), transaction.atomic():
            Asset.objects.filter(pk=self.a.pk).update(location=place)
            with connection.cursor() as cur:
                cur.execute("SET CONSTRAINTS jo_asset_owner IMMEDIATE")

    def test_rollback(self):
        with transaction.atomic():
            self.log()
            transaction.set_rollback(True)
        self.assertFalse(Business.objects.exists())
        self.assertFalse(Audit.objects.exists())
        self.assertFalse(Activity.objects.exists())

    def test_search_scope(self):
        Contact.objects.create(
            person=Person.objects.create(name="Quill"), customer=self.c, archived=True
        )
        Label.objects.create(
            payload="https://invalid.test/UniqueCode", asset=self.a, purpose="Label"
        )
        Node.objects.create(name="Checklist.pdf", form=True, state="archive")
        Node.objects.create(name="Receipt.png")
        Node.objects.create(name="Hidden.bin", state="trash")
        Backup.objects.create(
            customer=self.c,
            asset=self.a,
            actor=self.actor,
            revision=1,
            encrypted=b"ZyxSecret",
        )
        for q, group in [
            (self.c.number, "Customers"),
            ("Tideglas", "Customers"),
            ("Quill", "Contacts"),
            ("UniqueCode", "QR"),
            ("AA-BB-CC-11-22-33", "Equipment"),
            ("QX779", "Equipment"),
            ("Astro", "Equipment"),
            ("Nebula", "Equipment"),
            (self.a.code, "Equipment"),
            ("Checklist", "Forms"),
            ("Receipt", "Documents"),
        ]:
            r = self.client.post(
                "/api/search", {"q": q}, content_type="application/json", secure=True
            )
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()[0]["category"], group, q)
            self.assertNotIn(b"invalid.test", r.content)
        self.assertEqual(results("ZyxSecret"), [])
        self.assertEqual(results("Hidden.bin"), [])
        self.assertIn("Archived", results("Quill")[0]["items"][0]["status"])
        self.client.force_login(User.objects.create_user("limited", is_staff=True))
        self.assertEqual(
            self.client.post("/api/search", {"q": "Router"}, secure=True).status_code,
            403,
        )
        self.assertEqual(self.client.get("/api/overview", secure=True).status_code, 403)

    def test_status_concurrency_and_overview(self):
        self.log()
        Warranty.objects.create(
            asset=self.a,
            kind="Manufacturer",
            expires=timezone.now().date() + timedelta(days=7),
        )
        d = self.client.get("/api/overview", secure=True).json()
        self.assertEqual(d["dueCount"], 1)
        self.assertEqual(d["recent"][0]["customer"], self.c.name)
        self.assertEqual(
            self.client.patch(
                "/api/customers/" + str(self.c.pk),
                {"version": 55, "data": {"name": "Stale"}},
                secure=True,
                content_type="application/json",
            ).status_code,
            409,
        )
        self.assertEqual(verify()[0], 1)

    def test_bounded(self):
        Customer.objects.bulk_create(
            [
                Customer(name=f"Tideglass {i}", kind="Business", status="Client")
                for i in range(30)
            ]
        )
        self.assertTrue({"Projects","Websites"}.issubset(providers))
        for category in providers:
            with self.subTest(category=category), self.assertNumQueries(1):
                results("Tideglass", category)
        with self.assertNumQueries(len(providers)):
            group = results("Tideglass")[0]
        self.assertTrue(group["more"])
        self.assertEqual(len(group["items"]), 8)
        self.assertEqual(group["items"][0]["name"], "Tideglass")


class ConcurrentWrites(TransactionTestCase):
    def test_two_devices_one_commit(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections

        owner = User.objects.create_superuser("owner")
        c = Customer.objects.create(name="Initial", kind="Business", status="Client")
        from core.test_accounts import operator
        power = operator()
        barrier = Barrier(2)

        def submit(name):
            try:
                client = Client()
                client.force_login(owner if name == "First" else power)
                barrier.wait(timeout=10)
                return client.patch(
                    "/api/customers/" + str(c.id),
                    {"version": 1, "data": {"name": name}},
                    content_type="application/json",
                    secure=True,
                ).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(submit, ["First", "Second"])), [200, 409])
        self.assertEqual(verify()[0], 1)
        self.assertEqual(Business.objects.count(), 1)
