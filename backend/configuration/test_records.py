import copy
import json

from core.models import Account
from customers.models import Customer, Merge, Opportunity
from django.contrib.auth.models import User
from django.test import Client, TestCase
from equipment.models import Asset
from projects.models import Project
from service.models import Event as ServiceEvent
from service.models import Record

from configuration import records as R
from configuration.models import RecordClassification, TypedFieldValue


def operator(name="Employee"):
    user = User.objects.create_user(name)
    Account.objects.create(user=user, display="Test operator")
    return user


class RecordValues(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("Principal")
        self.client.force_login(self.owner)
        self.employee = operator("Worker")
        self.other = Client()
        self.other.force_login(self.employee)

    def current_document(self):
        response = self.client.get("/api/business/settings", secure=True)
        self.assertEqual(response.status_code, 200)
        return copy.deepcopy(response.json()["document"])

    def save_document(self, document):
        base = self.client.get("/api/business/settings", secure=True).json()["version"]
        preview = self.client.post(
            "/api/business/settings",
            json.dumps(
                {"action": "preview", "document": document, "base_version": base}
            ),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(preview.status_code, 200, preview.content[:300])
        saved = self.client.post(
            "/api/business/settings",
            json.dumps(
                {
                    "action": "save",
                    "document": document,
                    "base_version": base,
                    "token": preview.json()["token"],
                    "confirmed": True,
                    "reason": "Configure managed record fields",
                }
            ),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(saved.status_code, 200, saved.content[:300])
        return saved.json()

    def configure(self):
        document = self.current_document()
        document["categories"] = [
            {"key": "vip", "scope": "customer", "label": "VIP", "archived": False}
        ]
        document["tags"] = [
            {
                "key": "priority",
                "scope": "customer",
                "label": "Priority customer",
                "archived": False,
            }
        ]
        document["fields"] = [
            {
                "key": "account_tier",
                "scope": "customer",
                "label": "Account tier",
                "type": "single_choice",
                "required": True,
                "archived": False,
                "constraints": {"choices": ["Gold", "Silver"]},
            },
            {
                "key": "seat_count",
                "scope": "customer",
                "label": "Seat count",
                "type": "number",
                "required": False,
                "archived": False,
                "constraints": {"min": 0, "max": 1000},
            },
            {
                "key": "renewal",
                "scope": "customer",
                "label": "Renewal",
                "type": "date",
                "required": False,
                "archived": False,
                "constraints": {},
            },
            {
                "key": "managed",
                "scope": "customer",
                "label": "Managed service",
                "type": "yes_no",
                "required": False,
                "archived": False,
                "constraints": {},
            },
            {
                "key": "note",
                "scope": "customer",
                "label": "Account note",
                "type": "short_text",
                "required": False,
                "archived": False,
                "constraints": {"max_length": 20},
            },
            {
                "key": "site_access",
                "scope": "service_ticket",
                "label": "Site access",
                "type": "short_text",
                "required": True,
                "archived": False,
                "constraints": {"max_length": 40},
            },
            {
                "key": "equipment_tag",
                "scope": "equipment",
                "label": "Managed tag",
                "type": "short_text",
                "required": False,
                "archived": False,
                "constraints": {"max_length": 40},
            },
            {
                "key": "project_note",
                "scope": "project",
                "label": "Project note",
                "type": "short_text",
                "required": False,
                "archived": False,
                "constraints": {"max_length": 40},
            },
            {
                "key": "stage_note",
                "scope": "opportunity",
                "label": "Stage note",
                "type": "short_text",
                "required": False,
                "archived": False,
                "constraints": {"max_length": 40},
            },
        ]
        return self.save_document(document)

    def post_values(self, client, scope, record_id, payload, code=200):
        response = client.post(
            f"/api/business/records/{scope}/{record_id}",
            json.dumps(payload),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, code, response.content[:300])
        return response.json() if response.status_code == 200 else None

    def customer(self, name="Fictional Customer"):
        return Customer.objects.create(name=name, kind="Business", status="Client")

    def test_round_trip_customer(self):
        saved = self.configure()
        record = self.customer()
        url = f"/api/business/records/customer/{record.pk}"
        loaded = self.client.get(url, secure=True)
        self.assertEqual(loaded.status_code, 200, loaded.content[:300])
        self.assertEqual(loaded.json()["version"], 1)
        self.assertEqual(
            [item["key"] for item in loaded.json()["fields"] if item["required"]],
            ["account_tier"],
        )
        body = self.post_values(
            self.client,
            "customer",
            record.pk,
            {
                "version": 1,
                "categories": ["vip"],
                "tags": ["priority"],
                "fields": {
                    "account_tier": "Gold",
                    "seat_count": 12,
                    "renewal": "2027-01-15",
                    "managed": True,
                },
                "reason": "Record managed account details",
            },
        )
        self.assertEqual(body["version"], 2)
        self.assertEqual(body["values"]["categories"], ["vip"])
        self.assertEqual(body["values"]["tags"], ["priority"])
        self.assertEqual(
            body["values"]["fields"],
            {
                "account_tier": "Gold",
                "seat_count": 12,
                "renewal": "2027-01-15",
                "managed": True,
            },
        )
        self.assertEqual(body["settings_version"], saved["version"])
        self.assertTrue(
            next(item for item in body["categories"] if item["key"] == "vip")[
                "selected"
            ]
        )
        record.refresh_from_db()
        self.assertEqual(record.version, 2)
        self.assertEqual(RecordClassification.objects.count(), 2)
        self.assertEqual(TypedFieldValue.objects.count(), 4)
        stored = TypedFieldValue.objects.get(field_key="account_tier")
        self.assertEqual(stored.label, "Account tier")
        self.assertEqual(stored.field_type, "single_choice")
        self.assertEqual(stored.definition_version, saved["version"])
        again = self.client.get(url, secure=True).json()
        self.assertEqual(again["values"], body["values"])
        self.assertEqual(again["version"], 2)

    def test_both_roles_and_anonymous_denial(self):
        self.configure()
        record = self.customer()
        url = f"/api/business/records/customer/{record.pk}"
        self.assertEqual(self.other.get(url, secure=True).status_code, 200)
        self.post_values(
            self.other,
            "customer",
            record.pk,
            {"version": 1, "categories": ["vip"], "fields": {"account_tier": "Gold"}},
        )
        anonymous = Client()
        self.assertEqual(anonymous.get(url, secure=True).status_code, 403)
        self.post_values(
            anonymous,
            "customer",
            record.pk,
            {"version": 1, "fields": {"account_tier": "Gold"}},
            code=403,
        )

    def test_stale_version_and_invalid_values(self):
        self.configure()
        record = self.customer()
        self.post_values(
            self.client,
            "customer",
            record.pk,
            {"version": 1, "fields": {"account_tier": "Gold"}},
        )
        self.post_values(
            self.client,
            "customer",
            record.pk,
            {"version": 1, "fields": {"account_tier": "Silver"}},
            code=409,
        )
        cases = [
            {"version": 2, "categories": ["missing"]},
            {"version": 2, "tags": ["missing"]},
            {"version": 2, "fields": {"unknown": "x"}},
            {"version": 2, "fields": {"account_tier": "Platinum"}},
            {"version": 2, "fields": {"seat_count": "12"}},
            {"version": 2, "fields": {"seat_count": True}},
            {"version": 2, "fields": {"seat_count": 1001}},
            {"version": 2, "fields": {"renewal": "2027-02-30"}},
            {"version": 2, "fields": {"managed": "yes"}},
            {"version": 2, "fields": {"note": "x" * 21}},
            {"version": 2, "extra": "no"},
        ]
        for payload in cases:
            self.post_values(self.client, "customer", record.pk, payload, code=400)
        bad_scope = self.client.get(
            f"/api/business/records/unknown/{record.pk}", secure=True
        )
        self.assertEqual(bad_scope.status_code, 400)

    def test_required_fields_for_creation_and_existing_records(self):
        self.configure()
        with self.assertRaisesMessage(ValueError, "Required field: Account tier"):
            R.validate("customer", {"fields": {}}, creating=True)
        self.assertEqual(
            R.validate("customer", {"fields": {}}, creating=False)["fields"], {}
        )
        clean = R.validate(
            "customer",
            {"fields": {"account_tier": "Gold"}},
            creating=True,
        )
        self.assertEqual(clean["fields"], {"account_tier": "Gold"})
        record = self.customer()
        self.post_values(self.client, "customer", record.pk, {"version": 1})
        with self.assertRaisesMessage(ValueError, "Required field: Site access"):
            R.validate("service_ticket", {"fields": {}}, creating=True)

    def test_archived_definitions_keep_stored_values(self):
        self.configure()
        record = self.customer()
        first = self.post_values(
            self.client,
            "customer",
            record.pk,
            {
                "version": 1,
                "categories": ["vip"],
                "fields": {"account_tier": "Gold", "seat_count": 12},
            },
        )
        document = self.current_document()
        for field in document["fields"]:
            if field["key"] == "seat_count":
                field["archived"] = True
        for category in document["categories"]:
            if category["key"] == "vip":
                category["archived"] = True
        self.save_document(document)
        loaded = self.client.get(
            f"/api/business/records/customer/{record.pk}", secure=True
        ).json()
        seat = next(item for item in loaded["fields"] if item["key"] == "seat_count")
        self.assertTrue(seat["archived"])
        self.assertEqual(seat["value"], 12)
        self.assertEqual(seat["stored_version"], first["settings_version"])
        vip = next(item for item in loaded["categories"] if item["key"] == "vip")
        self.assertTrue(vip["archived"])
        self.assertTrue(vip["selected"])
        self.post_values(
            self.client,
            "customer",
            record.pk,
            {
                "version": loaded["version"],
                "categories": ["vip"],
                "fields": {"account_tier": "Silver"},
            },
            code=400,
        )
        self.post_values(
            self.client,
            "customer",
            record.pk,
            {
                "version": loaded["version"],
                "fields": {"account_tier": "Silver", "seat_count": 5},
            },
            code=400,
        )
        updated = self.post_values(
            self.client,
            "customer",
            record.pk,
            {"version": loaded["version"], "fields": {"account_tier": "Silver"}},
        )
        self.assertEqual(updated["values"]["fields"]["account_tier"], "Silver")
        kept = self.client.get(
            f"/api/business/records/customer/{record.pk}", secure=True
        ).json()
        self.assertEqual(
            next(item for item in kept["fields"] if item["key"] == "seat_count")[
                "value"
            ],
            12,
        )
        self.assertTrue(
            next(item for item in kept["categories"] if item["key"] == "vip")[
                "selected"
            ]
        )

    def test_merged_customer_rejected(self):
        self.configure()
        target = self.customer("Surviving Customer")
        source = self.customer("Retired Customer")
        Merge.objects.create(
            source=source,
            target=target,
            actor=self.owner,
            reason="Duplicate",
            snapshot={},
        )
        url = f"/api/business/records/customer/{source.pk}"
        self.assertEqual(self.client.get(url, secure=True).status_code, 409)
        self.post_values(
            self.client,
            "customer",
            source.pk,
            {"version": 1, "fields": {"account_tier": "Gold"}},
            code=409,
        )

    def test_other_scopes_update_versions_and_history(self):
        self.configure()
        ticket = Record.objects.create(
            kind="ticket",
            number=901,
            title="Synthetic ticket",
            status="New",
            source="Manual",
            intent="managed:ticket",
            fingerprint="managed-ticket",
        )
        body = self.post_values(
            self.client,
            "service_ticket",
            ticket.pk,
            {"version": 1, "fields": {"site_access": "Gate code at office"}},
        )
        self.assertEqual(body["version"], 2)
        ticket.refresh_from_db()
        self.assertEqual(ticket.version, 2)
        self.assertTrue(
            ServiceEvent.objects.filter(
                record=ticket, action="managed_fields", version=2
            ).exists()
        )
        asset = Asset.objects.create(
            customer=self.customer("Equipment Customer"), name="Synthetic switch"
        )
        body = self.post_values(
            self.client,
            "equipment",
            asset.pk,
            {"version": 1, "fields": {"equipment_tag": "Rack 2"}},
        )
        self.assertEqual(body["version"], 2)
        asset.refresh_from_db()
        self.assertEqual(asset.version, 2)
        project = Project.objects.create(
            customer=self.customer("Project Customer"),
            name="Synthetic project",
            kind="Infrastructure",
        )
        body = self.post_values(
            self.client,
            "project",
            project.pk,
            {"version": 1, "fields": {"project_note": "Access after 9"}},
        )
        self.assertEqual(body["version"], 2)
        project.refresh_from_db()
        self.assertEqual(project.version, 2)
        customer = self.customer("Opportunity Customer")
        opportunity = Opportunity.objects.create(
            customer=customer, name="Synthetic opportunity", stage="New Inquiry"
        )
        body = self.post_values(
            self.client,
            "opportunity",
            opportunity.pk,
            {"version": 1, "fields": {"stage_note": "Waiting on survey"}},
        )
        self.assertEqual(body["version"], 2)
        customer.refresh_from_db()
        self.assertEqual(customer.version, 2)
