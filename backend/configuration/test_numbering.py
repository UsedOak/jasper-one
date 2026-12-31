import copy
import json

from customers.models import Customer
from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from equipment.models import Asset
from projects.models import Project
from service.models import Record


class NumberedReferences(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("Operator")
        self.client.force_login(self.owner)

    def current_document(self):
        response = self.client.get("/api/business/settings", secure=True)
        self.assertEqual(response.status_code, 200)
        return copy.deepcopy(response.json()["document"])

    def save_document(self, document, reason="Change numbering"):
        base = self.client.get("/api/business/settings", secure=True).json()["version"]
        reviewed = self.post("preview", document=document, base_version=base, code=200)
        return self.post(
            "save",
            document=document,
            base_version=base,
            token=reviewed["token"],
            confirmed=True,
            reason=reason,
            code=200,
        )

    def post(self, action, code=200, **payload):
        response = self.client.post(
            "/api/business/settings",
            json.dumps({"action": action, **payload}),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(
            response.status_code,
            code,
            getattr(response, "data", response.content[:300]),
        )
        return response.json() if response.status_code == 200 else None

    def records(self):
        customer = Customer.objects.create(
            name="Existing Customer", kind="Business", status="Lead"
        )
        asset = Asset.objects.create(customer=customer, name="Existing Switch")
        project = Project.objects.create(
            customer=customer, name="Existing Project", kind="Infrastructure"
        )
        ticket = Record.objects.create(
            kind="ticket",
            number=101,
            title="Existing ticket",
            status="New",
            customer=customer,
            source="Manual",
            intent="numbering:ticket",
            fingerprint="numbering-ticket",
        )
        order = Record.objects.create(
            kind="order",
            number=102,
            title="Existing order",
            status="Draft",
            customer=customer,
            ticket=ticket,
            source=ticket.reference,
            intent="numbering:order",
            fingerprint="numbering-order",
        )
        intake = Record.objects.create(
            kind="intake",
            number=103,
            title="Existing request",
            status="Needs review",
            source="Website",
            intent="numbering:intake",
            fingerprint="numbering-intake",
        )
        return customer, asset, project, ticket, order, intake

    def test_seed_references_and_identity(self):
        customer, asset, project, ticket, order, intake = self.records()
        head = self.client.get("/api/business/settings", secure=True).json()
        revision = head["revision"]["id"]
        for row, prefix in (
            (customer, "CUS"),
            (asset, "EQ"),
            (project, "PRJ"),
            (ticket, "TKT"),
            (order, "WO"),
            (intake, "REQ"),
        ):
            self.assertRegex(row.reference, rf"^{prefix}-[0-9]{{6,}}$")
            self.assertEqual(str(row.numbering_revision), revision)
        self.assertEqual(customer.number, customer.reference)
        self.assertEqual(asset.code, asset.reference)
        self.assertEqual(project.code, project.reference)
        self.assertEqual(ticket.code, ticket.reference)
        self.assertEqual(order.code, order.reference)
        self.assertEqual(intake.code, intake.reference)
        self.assertNotEqual(ticket.reference, order.reference)
        self.assertEqual(Record.objects.get(pk=ticket.pk).number, 101)
        self.assertEqual(Customer.objects.get(pk=customer.pk).serial, customer.serial)

    def test_prefix_change_applies_to_new_records_only(self):
        customer, asset, project, ticket, order, intake = self.records()
        old = {
            "customer": customer.reference,
            "asset": asset.reference,
            "project": project.reference,
            "ticket": ticket.reference,
            "order": order.reference,
            "intake": intake.reference,
        }
        document = self.current_document()
        document["numbering"] = {
            "customer": {"prefix": "CLI", "min_width": 8},
            "equipment": {"prefix": "DEV", "min_width": 7},
            "project": {"prefix": "JOB", "min_width": 9},
            "service_ticket": {"prefix": "TIX", "min_width": 6},
            "service_order": {"prefix": "ORD", "min_width": 6},
            "service_intake": {"prefix": "RQT", "min_width": 6},
        }
        self.save_document(document)
        head = self.client.get("/api/business/settings", secure=True).json()
        for row, value in (
            (customer, old["customer"]),
            (asset, old["asset"]),
            (project, old["project"]),
            (ticket, old["ticket"]),
            (order, old["order"]),
            (intake, old["intake"]),
        ):
            row.refresh_from_db()
            self.assertEqual(row.reference, value)
        self.assertEqual(customer.number, old["customer"])
        self.assertEqual(ticket.code, old["ticket"])

        new_customer = Customer.objects.create(
            name="New Customer", kind="Business", status="Lead"
        )
        new_asset = Asset.objects.create(customer=new_customer, name="New Switch")
        new_project = Project.objects.create(
            customer=new_customer, name="New Project", kind="Infrastructure"
        )
        new_ticket = Record.objects.create(
            kind="ticket",
            number=201,
            title="New ticket",
            status="New",
            customer=new_customer,
            source="Manual",
            intent="numbering:new-ticket",
            fingerprint="numbering-new-ticket",
        )
        new_order = Record.objects.create(
            kind="order",
            number=202,
            title="New order",
            status="Draft",
            customer=new_customer,
            ticket=new_ticket,
            source=new_ticket.reference,
            intent="numbering:new-order",
            fingerprint="numbering-new-order",
        )
        new_intake = Record.objects.create(
            kind="intake",
            number=203,
            title="New request",
            status="Needs review",
            source="Website",
            intent="numbering:new-intake",
            fingerprint="numbering-new-intake",
        )
        self.assertEqual(new_customer.reference, f"CLI-{new_customer.serial:08d}")
        self.assertEqual(new_asset.reference, f"DEV-{new_asset.number:07d}")
        self.assertEqual(new_project.reference, f"JOB-{new_project.number:09d}")
        self.assertEqual(new_ticket.reference, f"TIX-{new_ticket.number:06d}")
        self.assertEqual(new_order.reference, f"ORD-{new_order.number:06d}")
        self.assertEqual(new_intake.reference, f"RQT-{new_intake.number:06d}")
        self.assertEqual(str(new_customer.numbering_revision), head["revision"]["id"])
        self.assertEqual(new_customer.number, new_customer.reference)

        for reference in (old["customer"], new_customer.reference):
            directory = self.client.get(
                "/api/customers", {"q": reference}, secure=True
            ).json()
            self.assertEqual(directory["count"], 1, reference)
            expected = (
                str(customer.id)
                if reference == old["customer"]
                else str(new_customer.id)
            )
            self.assertEqual(directory["items"][0]["id"], expected)

        equipment = self.client.post(
            "/api/equipment",
            json.dumps({"action": "list", "q": new_asset.reference, "all": True}),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(equipment.status_code, 200, equipment.content[:200])
        self.assertEqual(
            [item["id"] for item in equipment.json()["items"]],
            [str(new_asset.id)],
        )

        projects = self.client.post(
            "/api/projects",
            json.dumps({"action": "list", "q": new_project.reference}).encode(),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(projects.status_code, 200, projects.content[:200])
        self.assertEqual(
            [item["id"] for item in projects.json()["items"]],
            [str(new_project.id)],
        )

        service = self.client.get(
            "/api/service", {"q": new_ticket.reference}, secure=True
        )
        self.assertEqual(service.status_code, 200)
        self.assertEqual(
            [str(row["id"]) for row in service.json()["rows"]], [str(new_ticket.id)]
        )
        service = self.client.get(
            "/api/service", {"q": new_order.reference}, secure=True
        )
        self.assertEqual(
            [str(row["id"]) for row in service.json()["rows"]], [str(new_order.id)]
        )
        service = self.client.get("/api/service", {"q": old["ticket"]}, secure=True)
        self.assertEqual(
            [str(row["id"]) for row in service.json()["rows"]], [str(ticket.id)]
        )

        for reference, expected in (
            (old["customer"], customer.id),
            (new_customer.reference, new_customer.id),
            (new_asset.reference, new_asset.id),
            (new_project.reference, new_project.id),
        ):
            found = self.client.post(
                "/api/search",
                json.dumps({"q": reference}),
                content_type="application/json",
                secure=True,
            )
            self.assertEqual(found.status_code, 200, found.content[:200])
            ids = {item["id"] for group in found.json() for item in group["items"]}
            self.assertIn(str(expected), ids, reference)
        self.assertIn(
            str(new_ticket.id),
            {
                item["id"]
                for group in self.client.post(
                    "/api/search",
                    json.dumps({"q": new_ticket.reference}),
                    content_type="application/json",
                    secure=True,
                ).json()
                for item in group["items"]
            },
        )

    def test_merge_uses_stored_reference(self):
        target = Customer.objects.create(
            name="Primary Customer", kind="Business", status="Client"
        )
        document = self.current_document()
        document["numbering"]["customer"] = {"prefix": "CLI", "min_width": 8}
        self.save_document(document)
        source = Customer.objects.create(
            name="Duplicate Customer", kind="Business", status="Lead"
        )
        source.refresh_from_db()
        self.assertTrue(source.reference.startswith("CLI-"))
        response = self.client.post(
            f"/api/customers/{target.pk}/merge",
            json.dumps(
                {
                    "source": source.reference,
                    "action": "preview",
                    "version": target.version,
                }
            ),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        self.assertEqual(response.json()["retire"]["id"], str(source.pk))

    def test_reference_cannot_be_written(self):
        customer = Customer.objects.create(
            name="Protected Customer", kind="Business", status="Client"
        )
        old = customer.reference
        for data in (
            {"reference": "CUS-999999"},
            {"number": "CUS-999999"},
            {"numbering_revision": None},
        ):
            response = self.client.patch(
                f"/api/customers/{customer.pk}",
                json.dumps({"data": data, "version": customer.version}),
                content_type="application/json",
                secure=True,
            )
            self.assertEqual(response.status_code, 400, response.content[:200])
        customer.refresh_from_db()
        self.assertEqual(customer.reference, old)


class NumberingBackfill(TransactionTestCase):
    def test_existing_references_backfilled(self):
        # File location tags depend on the post-numbering customer schema.
        # Pin both sides of the graph to the pre-reference state together.
        owned = {"files", "customers", "equipment", "projects", "service", "credentials", "finance"}
        old = [
            ("files", "0002_identities"),
            ("customers", "0003_acceptance"),
            ("equipment", "0002_acceptance"),
            ("projects", "0003_cancelled"),
            ("service", "0003_routing"),
        ]
        executor = MigrationExecutor(connection)
        targets = [
            key for key in executor.loader.graph.leaf_nodes() if key[0] not in owned
        ] + old
        executor.migrate(targets)
        apps = executor.loader.project_state(targets).apps
        customer = apps.get_model("customers", "Customer").objects.create(
            name="Existing", kind="Business", status="Client"
        )
        asset = apps.get_model("equipment", "Asset").objects.create(
            customer_id=customer.pk, name="Existing"
        )
        project = apps.get_model("projects", "Project").objects.create(
            customer_id=customer.pk, name="Existing", kind="Infrastructure"
        )
        Record = apps.get_model("service", "Record")
        ticket = Record.objects.create(
            kind="ticket",
            number=5,
            title="Existing ticket",
            status="New",
            customer_id=customer.pk,
            source="Manual",
            intent="backfill:ticket",
            fingerprint="backfill-ticket",
        )
        order = Record.objects.create(
            kind="order",
            number=6,
            title="Existing order",
            status="Draft",
            customer_id=customer.pk,
            ticket=ticket,
            source="TKT-000005",
            intent="backfill:order",
            fingerprint="backfill-order",
        )
        intake = Record.objects.create(
            kind="intake",
            number=7,
            title="Existing request",
            status="Needs review",
            source="Website",
            intent="backfill:intake",
            fingerprint="backfill-intake",
        )
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        from customers.models import Customer as LiveCustomer
        from equipment.models import Asset as LiveAsset
        from projects.models import Project as LiveProject
        from service.models import Record as LiveRecord

        live_customer = LiveCustomer.objects.get(pk=customer.pk)
        live_asset = LiveAsset.objects.get(pk=asset.pk)
        live_project = LiveProject.objects.get(pk=project.pk)
        self.assertEqual(live_customer.serial, customer.serial)
        self.assertEqual(live_asset.number, asset.number)
        self.assertEqual(live_project.number, project.number)
        self.assertEqual(live_customer.reference, f"CUS-{customer.serial:06d}")
        self.assertEqual(live_asset.reference, f"EQ-{asset.number:06d}")
        self.assertEqual(live_project.reference, f"PRJ-{project.number:06d}")
        self.assertEqual(LiveRecord.objects.get(pk=ticket.pk).reference, "TKT-000005")
        self.assertEqual(LiveRecord.objects.get(pk=order.pk).reference, "WO-000006")
        self.assertEqual(LiveRecord.objects.get(pk=intake.pk).reference, "REQ-000007")
        self.assertIsNone(live_customer.numbering_revision)
