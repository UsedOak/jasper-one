from django.conf import settings
import copy
import json
import secrets
from unittest.mock import patch
from uuid import uuid4

from core.models import Account
from customers.models import Customer
from django.contrib.auth.models import User
from django.db import DatabaseError, connection, transaction
from django.test import Client, TestCase, TransactionTestCase
from foundation.ledger import verify
from foundation.models import Audit, Business

from configuration import schema as S
from configuration.models import (
    CategoryDefinition,
    FieldDefinition,
    SettingsLog,
    SettingsRevision,
    TypedFieldValue,
)


def operator(name="Employee", password=None):
    user = User.objects.create_user(name, password=password)
    Account.objects.create(user=user, display="Test operator")
    return user


class SettingsFoundation(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("Principal")
        self.client.force_login(self.owner)
        self.other = Client()
        self.employee = operator("Worker")
        self.other.force_login(self.employee)
        self.secret = secrets.token_urlsafe(30)

    def post(self, client, action, code=200, **payload):
        response = client.post(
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

    def preview(self, client, document, base=None):
        if base is None:
            base = SettingsRevision.objects.order_by("-version").first().version
        return self.post(client, "preview", document=document, base_version=base)

    def save(self, client, document, reason="Update business settings", base=None):
        if base is None:
            base = SettingsRevision.objects.order_by("-version").first().version
        reviewed = self.preview(client, document, base)
        return self.post(
            client,
            "save",
            document=document,
            base_version=base,
            token=reviewed["token"],
            confirmed=True,
            reason=reason,
        )

    def current_document(self):
        return copy.deepcopy(
            SettingsRevision.objects.order_by("-version").first().document
        )

    def test_seed_and_public_brand(self):
        head = SettingsRevision.objects.get()
        self.assertEqual(head.version, 1)
        self.assertEqual(head.source, "seed")
        self.assertEqual(head.digest, S.digest(S.seed_document()))
        self.assertEqual(head.document, S.seed_document())
        for client in (self.client,):
            response = client.get("/api/business/settings", secure=True)
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["document"], S.seed_document())
            self.assertEqual(
                {a["key"] for a in data["catalog"]["accents"]}, set(S.ACCENTS)
            )
            self.assertEqual(data["catalog"]["numberingTypes"][0]["prefix"], "CUS")
        anonymous = Client()
        self.assertEqual(
            anonymous.get("/api/business/settings", secure=True).status_code, 403
        )
        brand = anonymous.get("/api/brand", secure=True)
        self.assertEqual(brand.status_code, 200)
        self.assertEqual(
            brand.json(),
            {
                "display_name": "Jasper IT Solutions",
                "accent": "default",
                "accent_colors": {"light": "#155de0", "dark": "#86b6ff"},
                "logo": None,
                "version": settings.VERSION,
            },
        )
        self.assertNotIn("email", brand.content.decode().lower())
        self.assertNotIn("terms", brand.content.decode().lower())

    def test_personal_and_admin_separation(self):
        self.assertEqual(
            self.other.get("/api/business/settings", secure=True).status_code, 200
        )
        for path in (
            "/admin",
            "/system",
            "/api/admin/accounts",
            "/api/admin/integrations",
        ):
            self.assertEqual(self.other.get(path, secure=True).status_code, 403)
        self.assertEqual(
            self.client.get("/api/admin/accounts", secure=True).status_code, 200
        )
        before = Account.objects.get(user=self.employee)
        document = self.current_document()
        document["business"]["display_name"] = "Changed Name"
        for path in ("/api/business/settings/history", "/api/business/settings/export"):
            self.assertEqual(self.other.get(path, secure=True).status_code, 200)
        for client in (Client(),):
            for path in ("/api/business/settings", "/api/business/settings/history", "/api/business/settings/export"):
                self.assertEqual(client.get(path, secure=True).status_code, 403)
            for action in ("preview", "save", "restore_preview", "restore", "import_preview", "import_apply"):
                self.post(client, action, document=document, base_version=1, code=403)
        self.assertEqual(SettingsRevision.objects.count(), 1)
        self.assertEqual(self.other.get("/api/business/service-defaults", secure=True).status_code, 200)
        self.save(self.client, document, reason="")
        self.assertEqual(SettingsRevision.objects.get(version=2).reason, "Action performed by Administrator")
        after = Account.objects.get(user=self.employee)
        self.assertEqual(
            (after.theme, after.landing, after.activity),
            (before.theme, before.landing, before.activity),
        )
        version = SettingsRevision.objects.order_by("-version").first().version
        self.assertEqual(
            self.other.post("/api/profile", {"theme": "dark"}, secure=True).status_code,
            200,
        )
        self.assertEqual(
            SettingsRevision.objects.order_by("-version").first().version, version
        )
        self.assertEqual(
            self.current_document()["business"]["display_name"], "Changed Name"
        )

    def test_preview_save_history_and_audit_metadata(self):
        document = self.current_document()
        document["business"]["display_name"] = self.secret
        document["defaults"]["terms"] = "Private owner terms " + self.secret
        reviewed = self.preview(self.client, document)
        self.assertEqual(reviewed["base_version"], 1)
        self.assertEqual(reviewed["changed"], ["business", "defaults"])
        self.assertTrue(reviewed["token"])
        self.assertEqual(reviewed["numbering_examples"]["customer"], "CUS-000001")
        self.assertEqual(SettingsRevision.objects.count(), 1)
        self.assertEqual(CategoryDefinition.objects.count(), 0)
        saved = self.post(
            self.client,
            "save",
            document=document,
            base_version=1,
            token=reviewed["token"],
            confirmed=True,
            reason="Rename the business",
        )
        self.assertEqual(saved["version"], 2)
        self.assertEqual(saved["document"]["business"]["display_name"], self.secret)
        head = SettingsRevision.objects.order_by("-version").first()
        self.assertEqual(head.actor, self.owner)
        self.assertEqual(head.source, "edit")
        self.assertEqual(head.reason, "Rename the business")
        history = self.client.get("/api/business/settings/history", secure=True)
        self.assertEqual(history.status_code, 200)
        rows = history.json()
        self.assertEqual([r["version"] for r in rows], [2, 1])
        self.assertEqual(rows[0]["actor"], "Principal")
        self.assertEqual(rows[0]["source"], "edit")
        self.assertEqual(rows[0]["changed"], ["business", "defaults"])
        self.assertEqual(rows[1]["source"], "seed")
        self.assertNotIn(self.secret, history.content.decode())
        self.assertNotIn("Private owner terms", history.content.decode())
        log = SettingsLog.objects.get()
        self.assertEqual(log.revision, head)
        self.assertEqual(log.changes["sections"], ["business", "defaults"])
        business = Business.objects.get(action="settings.saved")
        metadata = business.metadata
        self.assertEqual(metadata["revision"], str(head.id))
        self.assertEqual(metadata["version"], 2)
        self.assertEqual(metadata["source"], "edit")
        self.assertEqual(metadata["digest"], head.digest)
        self.assertEqual(metadata["sections"], ["business", "defaults"])
        self.assertTrue(metadata["keys"])
        dumped = json.dumps(metadata)
        self.assertNotIn(self.secret, dumped)
        self.assertNotIn("Private owner terms", dumped)
        self.assertNotIn("Rename the business", dumped)
        self.assertNotIn("reason", metadata)
        self.assertIsInstance(verify(), tuple)
        audit = Audit.objects.get(source="configuration.settingslog")
        self.assertEqual(audit.entity, "settings")
        with self.assertRaises(DatabaseError), transaction.atomic():
            SettingsRevision.objects.filter(pk=head.pk).update(reason="tampered")
        with self.assertRaises(DatabaseError), transaction.atomic():
            SettingsRevision.objects.filter(pk=head.pk).delete()
        with self.assertRaises(DatabaseError), transaction.atomic():
            SettingsLog.objects.filter(pk=log.pk).delete()

    def test_preview_token_confirmation_reason_and_staleness(self):
        document = self.current_document()
        document["business"]["display_name"] = "Token Test"
        reviewed = self.preview(self.client, document)
        self.post(
            self.client,
            "save",
            document=document,
            base_version=1,
            token=reviewed["token"],
            confirmed=True,
            reason="x"*501,
            code=400,
        )
        self.post(
            self.client,
            "save",
            document=document,
            base_version=1,
            token=reviewed["token"],
            confirmed="yes",
            reason="Reason",
            code=400,
        )
        self.post(
            self.client,
            "save",
            document=document,
            base_version=1,
            token=reviewed["token"] + "x",
            confirmed=True,
            reason="Reason",
            code=400,
        )
        with patch("configuration.services.PREVIEW_MAX_AGE", -1):
            self.post(
                self.client,
                "save",
                document=document,
                base_version=1,
                token=reviewed["token"],
                confirmed=True,
                reason="Reason",
                code=400,
            )
        self.post(
            self.client,
            "save",
            document=document,
            base_version=1,
            token=reviewed["token"],
            confirmed=True,
            reason="Reason " + "x" * 500,
            code=400,
        )
        self.assertEqual(SettingsRevision.objects.count(), 1)
        # A preview from one account cannot be applied by another account.
        self.post(
            self.other,
            "save",
            document=document,
            base_version=1,
            token=reviewed["token"],
            confirmed=True,
            reason="Reason",
            code=400,
        )
        self.assertEqual(SettingsRevision.objects.count(), 1)
        # Two previews at the same base: the first save wins, the second is stale.
        second = self.preview(self.client, document)
        self.post(
            self.client,
            "save",
            document=document,
            base_version=1,
            token=reviewed["token"],
            confirmed=True,
            reason="First save",
        )
        self.assertEqual(SettingsRevision.objects.count(), 2)
        self.post(
            self.client,
            "save",
            document=document,
            base_version=1,
            token=second["token"],
            confirmed=True,
            reason="Second save",
            code=409,
        )
        self.assertEqual(SettingsRevision.objects.count(), 2)
        self.assertEqual(
            SettingsRevision.objects.order_by("-version").first().version, 2
        )

    def test_restore_creates_new_revision(self):
        original = self.current_document()
        changed = copy.deepcopy(original)
        changed["business"]["display_name"] = "Second Version"
        self.save(self.client, changed, reason="Second version")
        first = SettingsRevision.objects.get(version=1)
        second = SettingsRevision.objects.get(version=2)
        reviewed = self.post(
            self.client, "restore_preview", restore=str(first.id), base_version=2
        )
        self.assertEqual(reviewed["operation"], "restore")
        self.assertEqual(reviewed["restore"]["version"], 1)
        self.post(
            self.client,
            "restore",
            restore=str(first.id),
            base_version=2,
            token=reviewed["token"],
            confirmed=True,
            reason="Revert display name",
        )
        third = SettingsRevision.objects.get(version=3)
        self.assertEqual(third.source, "restore")
        self.assertEqual(third.restored_from, first)
        self.assertEqual(third.document["business"], original["business"])
        self.assertEqual(third.actor, self.owner)
        second.refresh_from_db()
        self.assertEqual(second.document["business"]["display_name"], "Second Version")
        self.assertEqual(SettingsRevision.objects.count(), 3)

    def test_definitions_archive_and_typed_field_rules(self):
        document = self.current_document()
        document["categories"] = [
            {
                "key": "priority",
                "scope": "service_ticket",
                "label": "Priority",
                "archived": False,
            },
            {
                "key": "standard",
                "scope": "service_ticket",
                "label": "Standard",
                "archived": False,
            },
        ]
        document["tags"] = [
            {"key": "vip", "scope": "customer", "label": "VIP", "archived": False}
        ]
        document["fields"] = [
            {
                "key": "site_notes",
                "scope": "customer",
                "label": "Site notes",
                "type": "short_text",
                "required": False,
                "archived": False,
                "constraints": {"max_length": 240},
            }
        ]
        document["defaults"]["service"]["category"] = "priority"
        self.save(self.client, document)
        category = CategoryDefinition.objects.get(key="priority")
        field = FieldDefinition.objects.get(key="site_notes")
        self.assertEqual(field.type, "short_text")
        # Archived category referenced by the default must fail.
        blocked = copy.deepcopy(document)
        blocked["categories"][0]["archived"] = True
        self.post(self.client, "preview", document=blocked, base_version=2, code=400)
        # Archive category, clear default, change label: identity stays, stored values stay.
        typed = TypedFieldValue.objects.create(
            record_type="customer",
            record_id=uuid4(),
            field_id=field.id,
            field_key="site_notes",
            scope="customer",
            field_type="short_text",
            definition_version=2,
            value="Keep me",
            label="Site notes",
        )
        updated = copy.deepcopy(document)
        updated["categories"][0]["archived"] = True
        updated["defaults"]["service"]["category"] = None
        updated["fields"][0]["label"] = "Property notes"
        self.save(self.client, updated, reason="Archive priority")
        self.assertEqual(CategoryDefinition.objects.get(key="priority").id, category.id)
        self.assertEqual(FieldDefinition.objects.get(key="site_notes").id, field.id)
        self.assertTrue(self.current_document()["categories"][0]["archived"])
        typed.refresh_from_db()
        self.assertEqual((typed.value, typed.label), ("Keep me", "Site notes"))
        with self.assertRaises(DatabaseError), transaction.atomic():
            CategoryDefinition.objects.filter(pk=category.id).delete()
        # A field with stored values cannot change type.
        changed_type = copy.deepcopy(self.current_document())
        changed_type["fields"][0]["type"] = "long_text"
        changed_type["fields"][0]["constraints"] = {}
        self.post(
            self.client, "preview", document=changed_type, base_version=3, code=400
        )
        # Omitting a field archives it instead of deleting identity or stored values.
        omitted = copy.deepcopy(self.current_document())
        omitted["fields"] = []
        self.save(self.client, omitted, reason="Archive field")
        self.assertTrue(self.current_document()["fields"][0]["archived"])
        self.assertEqual(FieldDefinition.objects.filter(key="site_notes").count(), 1)
        self.assertTrue(TypedFieldValue.objects.filter(pk=typed.pk).exists())

    def import_file(self, document):
        return json.loads(S.export_json(document))

    def test_export_import_and_rejections(self):
        exported_response = self.client.get("/api/business/settings/export", secure=True)
        self.assertEqual(exported_response.status_code, 200)
        self.assertIn("attachment", exported_response["Content-Disposition"])
        self.assertEqual(exported_response["Content-Type"], "application/json")
        exported_text = exported_response.content.decode()
        self.assertNotIn("preview_policy", exported_text)
        self.assertNotIn("projects.example.test", exported_text)
        self.assertNotIn("password", exported_text.lower())
        anonymous = Client()
        self.assertEqual(
            anonymous.get("/api/business/settings/export", secure=True).status_code, 403
        )
        # Prepare a local-only preview policy and portable content.
        document = self.current_document()
        document["business"]["display_name"] = "Local Business"
        document["preview_policy"] = {
            "base_domain": "dev.example.org",
            "target_pattern": "{slug}.dev.example.org",
        }
        document["categories"] = [
            {
                "key": "priority",
                "scope": "service_ticket",
                "label": "Priority",
                "archived": False,
            }
        ]
        document["fields"] = [
            {
                "key": "site_notes",
                "scope": "customer",
                "label": "Site notes",
                "type": "short_text",
                "required": False,
                "archived": False,
                "constraints": {"max_length": 240},
            }
        ]
        self.save(self.client, document, reason="Local settings")
        imported = self.import_file(self.current_document())
        imported["business"]["display_name"] = "Imported Business"
        imported["categories"] = []
        imported["defaults"]["service"]["category"] = None
        review = self.post(self.client, "import_preview", data=imported, base_version=2)
        self.assertEqual(review["operation"], "import")
        self.assertTrue(any("definition" in note for note in review["warnings"]))
        applied = self.post(
            self.client,
            "import_apply",
            data=imported,
            base_version=2,
            token=review["token"],
            confirmed=True,
            reason="Import portable settings",
        )
        self.assertEqual(applied["version"], 3)
        head = SettingsRevision.objects.get(version=3)
        self.assertEqual(head.source, "import")
        self.assertEqual(head.document["business"]["display_name"], "Imported Business")
        self.assertEqual(
            head.document["preview_policy"]["base_domain"], "dev.example.org"
        )
        self.assertTrue(head.document["categories"][0]["archived"])
        self.assertEqual(CategoryDefinition.objects.filter(key="priority").count(), 1)
        # Confirm is required on import apply.
        again = self.post(self.client, "import_preview", data=imported, base_version=3)
        self.post(
            self.client,
            "import_apply",
            data=imported,
            base_version=3,
            token=again["token"],
            confirmed=False,
            reason="Missing confirm",
            code=400,
        )
        # Stale import token.
        base_import = self.import_file(self.current_document())
        base_import["business"]["display_name"] = "First Import"
        first = self.post(
            self.client, "import_preview", data=base_import, base_version=3
        )
        second_data = copy.deepcopy(base_import)
        second_data["business"]["display_name"] = "Second Import"
        second_review = self.post(
            self.client, "import_preview", data=second_data, base_version=3
        )
        self.post(
            self.client,
            "import_apply",
            data=second_data,
            base_version=3,
            token=second_review["token"],
            confirmed=True,
            reason="Second import",
        )
        self.post(
            self.client,
            "import_apply",
            data=base_import,
            base_version=3,
            token=first["token"],
            confirmed=True,
            reason="Stale import",
            code=409,
        )
        # Rejections from preview.
        bad_payloads = []
        bad = self.import_file(self.current_document())
        bad["schema"] = 2
        bad_payloads.append(bad)
        bad = self.import_file(self.current_document())
        bad["extra"] = "unknown"
        bad_payloads.append(bad)
        bad = self.import_file(self.current_document())
        bad["preview_policy"] = {**S.SEED_PREVIEW_POLICY}
        bad_payloads.append(bad)
        bad = self.import_file(self.current_document())
        bad["categories"] = [
            bad["categories"][0],
            dict(bad["categories"][0], label="Duplicate"),
        ]
        bad_payloads.append(bad)
        bad = self.import_file(self.current_document())
        bad["defaults"]["service"]["category"] = "missing"
        bad_payloads.append(bad)
        bad = self.import_file(self.current_document())
        bad["fields"][0]["type"] = "long_text"
        bad["fields"][0]["constraints"] = {}
        bad_payloads.append(bad)
        for payload in bad_payloads:
            self.post(
                self.client, "import_preview", data=payload, base_version=4, code=400
            )
        # Oversized body is rejected before parsing.
        huge = json.dumps(
            {
                "action": "preview",
                "document": {},
                "base_version": 4,
                "pad": "x" * (260 * 1024),
            }
        )
        response = self.client.post(
            "/api/business/settings", huge, content_type="application/json", secure=True
        )
        self.assertEqual(response.status_code, 413)

    def test_unchanged_records_and_sequences(self):
        customer = Customer.objects.create(
            name="Synthetic Customer", kind="Business", status="Lead"
        )
        before = {
            "updated": customer.updated.isoformat(),
            "version": customer.version,
            "name": customer.name,
        }
        number_before = customer.number
        with connection.cursor() as cursor:
            cursor.execute("SELECT last_value, is_called FROM customers_number_seq")
            sequence_before = cursor.fetchone()
        document = self.current_document()
        document["business"]["display_name"] = "Numbering Check"
        document["numbering"]["customer"] = {"prefix": "JOB", "min_width": 8}
        reviewed = self.preview(self.client, document)
        self.assertEqual(reviewed["numbering_examples"]["customer"], "JOB-00000001")
        self.post(
            self.client,
            "save",
            document=document,
            base_version=1,
            token=reviewed["token"],
            confirmed=True,
            reason="Change numbering",
        )
        customer.refresh_from_db()
        self.assertEqual(
            {
                "updated": customer.updated.isoformat(),
                "version": customer.version,
                "name": customer.name,
            },
            before,
        )
        self.assertEqual(customer.number, number_before)
        with connection.cursor() as cursor:
            cursor.execute("SELECT last_value, is_called FROM customers_number_seq")
            self.assertEqual(cursor.fetchone(), sequence_before)

    def test_invalid_preview_payloads_and_actions(self):
        document = self.current_document()
        document["locale"]["timezone"] = "Mars/Phobos"
        self.post(self.client, "preview", document=document, base_version=1, code=400)
        bad_hours = copy.deepcopy(self.current_document())
        bad_hours["hours"]["week"]["mon"] = [{"start": "22:00", "end": "02:00"}]
        self.post(self.client, "preview", document=bad_hours, base_version=1, code=400)
        self.post(
            self.client,
            "preview",
            document=self.current_document(),
            base_version=2,
            code=409,
        )
        self.post(self.client, "unknown", code=400)
        response = self.client.post(
            "/api/business/settings",
            json.dumps(["not", "an", "object"]),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(SettingsRevision.objects.count(), 1)

    def test_access_guards_and_csrf(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        payload = json.dumps(
            {
                "action": "preview",
                "document": self.current_document(),
                "base_version": 1,
            }
        )
        self.assertEqual(
            strict.post(
                "/api/business/settings",
                payload,
                content_type="application/json",
                secure=True,
            ).status_code,
            403,
        )
        csrf = strict.get(
            "/api/session", secure=True, HTTP_ORIGIN="https://testserver"
        ).json()["csrf"]
        response = strict.post(
            "/api/business/settings",
            payload,
            content_type="application/json",
            secure=True,
            HTTP_ORIGIN="https://testserver",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(
            response.status_code, 200, getattr(response, "data", response.content[:300])
        )
        # Password-change-required, disabled and retired accounts are blocked.
        Account.objects.filter(user=self.employee).update(required=True)
        self.employee.account.refresh_from_db()
        blocked = Client()
        blocked.force_login(self.employee)
        self.assertEqual(
            blocked.get("/api/business/settings", secure=True).status_code, 403
        )
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        Account.objects.filter(user=self.employee).update(required=False, retired=True)
        blocked = Client()
        blocked.force_login(self.employee)
        response = blocked.get("/api/business/settings", secure=True)
        self.assertIn(response.status_code, (401, 403))
        disabled = operator("Disabled")
        disabled.is_active = False
        disabled.save(update_fields=["is_active"])
        blocked = Client()
        blocked.force_login(disabled)
        response = blocked.get("/api/business/settings", secure=True)
        self.assertIn(response.status_code, (401, 403))
        anonymous = Client()
        response = anonymous.post(
            "/api/business/settings",
            payload,
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, 403)


class ConcurrentSaves(TransactionTestCase):
    def test_shared_writer_lock_serializes_concurrent_saves(self):
        import time
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event, Lock

        from django.db import connections

        from configuration import services

        if not SettingsRevision.objects.exists():
            document = S.seed_document()
            SettingsRevision.objects.create(
                version=1,
                schema=1,
                document=document,
                actor=None,
                reason="Initial compatibility settings.",
                source="seed",
                digest=S.digest(document),
            )
        owner = User.objects.create_superuser("ConcurrentOwner")
        document = S.seed_document()
        document["business"]["display_name"] = "Concurrent Save"
        preview = services.preview_edit(document, 1, owner)
        payload = json.dumps(
            {
                "action": "save",
                "document": document,
                "base_version": 1,
                "token": preview["token"],
                "confirmed": True,
                "reason": "Concurrent save",
            }
        )
        original = services.record_history
        started, release, gate = Event(), Event(), Lock()

        def slow_history(*args, **kwargs):
            wait = False
            with gate:
                if not started.is_set():
                    started.set()
                    wait = True
            if wait and not release.wait(timeout=10):
                raise RuntimeError("Concurrent save test timed out.")
            return original(*args, **kwargs)

        def save():
            try:
                client = Client()
                client.force_login(owner)
                return client.post(
                    "/api/business/settings",
                    payload,
                    content_type="application/json",
                    secure=True,
                ).status_code
            finally:
                connections.close_all()

        with (
            patch("configuration.services.record_history", new=slow_history),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            first = pool.submit(save)
            self.assertTrue(
                started.wait(timeout=10), "First save did not reach the write."
            )
            second = pool.submit(save)
            time.sleep(0.5)
            release.set()
            statuses = sorted([first.result(timeout=20), second.result(timeout=20)])
        self.assertEqual(statuses, [200, 409])
        self.assertEqual(
            list(
                SettingsRevision.objects.order_by("version").values_list(
                    "version", flat=True
                )
            ),
            [1, 2],
        )
        head = SettingsRevision.objects.get(version=2)
        self.assertEqual(head.reason, "Concurrent save")
        self.assertEqual(head.document["business"]["display_name"], "Concurrent Save")
        self.assertEqual(SettingsLog.objects.count(), 1)
        self.assertEqual(verify()[0], 1)
