from unittest.mock import patch

from customers.models import Contact, Customer, Opportunity, Person
from django.utils.timezone import now
from foundation.ledger import verify

from . import billing_sync as billing
from . import connections, discovery_jobs, test_provider_sync
from .models import BillingSync
from .test_connections import Protected


class Publishing(Protected):
    send = test_provider_sync.Monitoring.send
    enable = test_provider_sync.Monitoring.enable

    def setUp(self):
        super().setUp()
        self.user = {"id": 1, "email": "test@fixture.test"}
        self.me = {"success": True, "data": self.user}
        self.record = {}
        self.enable()
        self.rows = []
        self.writes = []
        self.lose = False
        self.enterContext(patch("core.connections.exchange", side_effect=self.exchange))

    def exchange(self, host, path, headers=None, customer=None):
        if path.endswith("/me"):
            return self.me
        if path.endswith("/config"):
            return {
                "success": True,
                "data": {"server": {"version": "0.7.1", "api_level": 1}},
            }
        if customer is not None:
            self.writes.append(path)
            if path.endswith("customers"):
                self.rows.append(
                    {
                        **dict.fromkeys(billing.EXTRA),
                        "id": "a" * 32,
                        "created_at": now().isoformat(),
                    }
                )
            self.rows[0].update(customer)
            if self.lose:
                raise connections.RetryLater("timeout")
        if "?" in path:
            return {
                "success": True,
                "data": {"page": 1, "items": self.rows, "total": len(self.rows)},
            }
        return {"success": True, "data": self.rows[0]}

    def create(self, name="New Studio", status="Onboarding", email="new@example.test"):
        response = self.client.post(
            "/api/customers",
            {
                "data": {
                    "name": name,
                    "kind": "Business",
                    "email": email,
                    "status": status,
                }
            },
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content[:120])
        return Customer.objects.get(pk=response.json()["id"])

    def update(self, c, **data):
        response = self.client.patch(
            "/api/customers/" + str(c.pk),
            {"version": c.version, "data": data},
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:120])
        c.refresh_from_db()

    def test_enrollment_updates_and_conflicts(self):
        old = self.create("Older", email="older@example.test")
        self.send("inkvoice", "publishCustomers", 3)
        self.update(old, phone="1234")
        c = self.create(status="Prospect")
        self.assertFalse(BillingSync.objects.exists())
        self.update(c, status="Onboarding")
        billing.run()
        self.assertTrue(BillingSync.objects.get().identity)
        self.update(c, status="Client")
        billing.run()
        self.assertEqual(len(self.writes), 1)
        self.update(c, phone="12345")
        billing.run()
        self.assertEqual(self.rows[0]["phone"], "12345")
        self.assertEqual(len(self.writes), 2)
        self.rows[0]["phone"] = "99999"
        self.update(c, phone="12121")
        billing.run()
        self.assertIn("changed", BillingSync.objects.get().problem)
        self.assertEqual(len(self.writes), 2)
        self.assertEqual(len(self.rows), 1)
        verify()

    def test_lost_response_is_reconciled(self):
        self.send("inkvoice", "publishCustomers", 3)
        self.create()
        self.lose = True
        billing.run()
        self.assertTrue(BillingSync.objects.get().pending)
        BillingSync.objects.update(due=now())
        billing.run()
        self.assertTrue(BillingSync.objects.get().checked)
        self.assertEqual(len(self.writes), 1)

    def test_pause_duplicate_retry_stale_and_restriction(self):
        self.send("inkvoice", "publishCustomers", 3)
        c = self.create()
        self.send("inkvoice", "stopPublishing", 4)
        billing.run()
        self.assertFalse(self.writes)
        self.send("inkvoice", "publishCustomers", 5)
        self.rows.append({"name": "New Studio", "id": "f" * 32})
        billing.run()
        job = BillingSync.objects.get()
        self.assertIn("Existing", job.problem)
        url = "/api/customer-sync/" + str(c.pk)
        body = {"retry": str(job.pk), "version": c.version, "revision": job.revision}
        for status in [200, 409]:
            self.assertEqual(
                self.client.post(
                    url, body, secure=True, content_type="application/json"
                ).status_code,
                status,
            )
        self.update(c, status="Archived")
        billing.run()
        self.assertEqual(self.client.get(url, secure=True).status_code, 403)
        self.assertFalse(self.writes)

    def test_contact_role_and_reference(self):
        self.enable("docuseal")
        c = self.create()
        job = Opportunity.objects.create(
            name="JO7-01 Website", customer=c, stage="New Inquiry"
        )
        person = Person.objects.create(name="Alex Example", email="alex@example.test")
        row = {
            "name": "JO7-01",
            "submitters": [
                {"role": person.name, "email": person.email, "name": person.name}
            ],
        }
        self.assertIsNone(discovery_jobs.assess("submission", row)[0])
        contact = Contact.objects.create(customer=c, person=person)
        self.assertEqual(discovery_jobs.assess("submission", row)[0], job)
        Opportunity.objects.create(
            name="JO7-01 Another", customer=c, stage="New Inquiry"
        )
        self.assertIsNone(discovery_jobs.assess("submission", row)[0])
        url = "/api/customer-sync/" + str(c.pk)
        body = {"contact": str(contact.pk), "role": "Buyer", "version": c.version}
        preview = self.client.post(
            url, body, secure=True, content_type="application/json"
        ).json()
        self.assertEqual(preview["email"], person.email)
        self.assertFalse(preview["send_email"] or preview["send_sms"])
        self.assertFalse(self.writes)

    def test_billing_fields_and_lost_create_without_evidence(self):
        from customers.models import Location

        self.send("inkvoice", "publishCustomers", 3)
        c = self.create()
        person = Person.objects.create(name="Billing", email="accounts@example.test")
        Contact.objects.create(customer=c, person=person, billing=True)
        Location.objects.create(
            customer=c,
            name="Office",
            billing=True,
            address="1 Example Way",
            country="USA",
        )
        self.lose = True
        billing.run()
        self.assertEqual(self.rows[0]["email"], person.email)
        self.assertEqual(self.rows[0]["country"], "US")
        self.rows.clear()
        BillingSync.objects.update(due=now())
        billing.run()
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(BillingSync.objects.get().problem, billing.UNCERTAIN)

    def test_denied_update_and_extra_fields(self):
        self.send("inkvoice", "publishCustomers", 3)
        c = self.create()
        billing.run()
        self.rows[0]["tax_id"] = "fixture"
        self.update(c, phone="123456")
        billing.run()
        self.assertIn("additional", BillingSync.objects.get().problem)
        self.assertEqual(len(self.writes), 1)
        self.rows[0]["tax_id"] = None
        self.update(c, phone="222222")

        def refuse(host, path, headers=None, customer=None):
            if customer:
                raise connections.CustomerDenied("Permission denied")
            return self.exchange(host, path, headers)

        with patch("core.connections.exchange", side_effect=refuse):
            billing.run()
        job = BillingSync.objects.get()
        self.assertFalse(job.pending)
        self.assertEqual(job.problem, "Permission denied")


class Transport(Protected):
    def test_fixed_origin_customer_json_only(self):
        conn = self.transport.return_value
        response = conn.getresponse.return_value
        response.headers.get_content_type.return_value = "application/json"
        response.read.return_value = b'{"success": true}'
        for method, path, status in [
            ("POST", "/api/v1/customers", 201),
            ("PUT", "/api/v1/customers/" + "a" * 32, 200),
        ]:
            response.status = status
            connections.exchange(
                connections.destination("inkvoice"), path, customer={"name": "Example"}
            )
            self.assertEqual(conn.request.call_args.args[0], method)
            self.assertEqual(
                conn.request.call_args.args[3]["Content-Type"], "application/json"
            )
        for host, path in [
            ("docuseal", "/api/v1/customers"),
            ("inkvoice", "/api/v1/invoices"),
        ]:
            with self.assertRaises(connections.Unavailable):
                connections.exchange(
                    connections.destination(host), path, customer={"name": "Example"}
                )
        self.assertEqual(conn.request.call_count, 2)
