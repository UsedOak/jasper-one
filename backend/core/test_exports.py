"""Stage 8.3 chunk 4 export checks. Synthetic data only."""

import hashlib
import io
import json
import os
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pypdfium2 as pdfium
from customers.api import audit as customer_audit
from customers.models import Customer
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from equipment.vault import cipher
from files import storage
from files.models import Blob, Link, Node, Revision
from foundation import ledger
from foundation.exporting import csv_cell
from foundation.models import Audit, Business

from core.models import IntegrationSetting
from core.test_accounts import operator


@override_settings(ALLOWED_HOSTS=["testserver"])
class Exports(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, CREDENTIALS_DIRECTORY=root))
        (Path(root) / "vault.key").write_bytes(os.urandom(32))
        self.storage_root = Path(root) / "objects"
        self.storage_root.mkdir(mode=0o700)
        storage_settings = self.settings(JASPER_STORAGE=str(self.storage_root))
        storage_settings.enable()
        self.addCleanup(storage_settings.disable)
        self.owner = User.objects.create_superuser("principal")
        self.staff = operator("Staff")
        self.client = Client()
        self.client.force_login(self.owner)
        self.staff_client = Client()
        self.staff_client.force_login(self.staff)
        self.customer = Customer.objects.create(
            name="Synthetic Client", kind="Business", status="Client"
        )

    def configure_provider(self, secret="provider-secret-7f3a"):
        row = IntegrationSetting.objects.create(provider="inkvoice", version=0)
        payload = {
            "settings": {"base": "https://example.test", "secret": secret},
            "verified": True,
        }
        nonce = os.urandom(12)
        key = f"jasper.integration.v1:inkvoice:{row.pk}:1".encode()
        row.version = 1
        row.sealed = nonce + cipher().encrypt(nonce, json.dumps(payload).encode(), key)
        row.save(update_fields=["version", "sealed"])
        return row

    def add_document(
        self,
        name,
        data,
        *,
        customer=None,
        state="active",
        portrait=False,
        note="Internal note",
        folder=False,
        original=None,
        current=None,
    ):
        blob = storage.publish(data, b"", "TXT", 0)
        node = Node.objects.create(
            name=name,
            state=state,
            folder=folder,
            current=current or 1,
        )
        revisions = [(1, original or name, data, blob)]
        if current and current > 1:
            prior_blob = storage.publish(b"Prior internal revision", b"", "TXT", 0)
            revisions = [(1, original or name, b"Prior internal revision", prior_blob)]
            current_blob = storage.publish(data, b"", "TXT", 0)
            revisions.append((current, original or name, data, current_blob))
        for number, rev_name, rev_data, rev_blob in revisions:
            Revision.objects.create(
                node=node,
                blob=rev_blob,
                number=number,
                original=rev_name,
                actor=self.owner,
                notes=note,
            )
        if customer is not False:
            Link.objects.create(
                node=node, customer=customer or self.customer, portrait=portrait
            )
        return node

    def preview(self, params, client=None):
        return (client or self.client).get("/api/exports/preview", params, secure=True)

    def download(self, body, client=None):
        return (client or self.client).post(
            "/api/exports/download",
            body,
            content_type="application/json",
            secure=True,
        )

    @staticmethod
    def body(response):
        return b"".join(response.streaming_content)

    @staticmethod
    def pdf_text(data):
        document = pdfium.PdfDocument(io.BytesIO(data))
        return [
            document[index].get_textpage().get_text_range()
            for index in range(len(document))
        ]

    @staticmethod
    def normalized(text):
        return " ".join(text.split())

    def test_csv_cell_protects_formula_prefixes(self):
        for value in ("=1+1", "+cmd", "-2+3", "@SUM(A1)", " =1+1", "\t=1", "\r=1"):
            self.assertTrue(csv_cell(value).startswith("'"), value)
        self.assertEqual(csv_cell("normal"), "normal")
        self.assertEqual(csv_cell(None), "")
        self.assertEqual(csv_cell(True), "true")

    def test_export_access_scope_preview_and_validation(self):
        anonymous = Client()
        for path in ("/api/exports/preview", "/api/exports/download"):
            method = anonymous.get if path.endswith("preview") else anonymous.post
            self.assertEqual(method(path, secure=True).status_code, 403)
        for denied in (Client(),):
            for path in ("/api/reports", "/api/reports/history", "/api/exports/preview?scope=handover"):
                self.assertEqual(denied.get(path, secure=True).status_code, 403)
            for scope in ("internal", "handover"):
                self.assertEqual(self.download({"scope":scope, "format":"zip"}, denied).status_code, 403)
        bare_staff = User.objects.create_user("plain", is_staff=True, password="x")
        plain_client = Client()
        plain_client.force_login(bare_staff)
        self.assertEqual(self.preview({}, plain_client).status_code, 403)
        self.assertEqual(
            self.download(
                {"scope": "internal", "format": "json"}, plain_client
            ).status_code,
            403,
        )
        for client in (self.client, self.staff_client):
            debug_response = self.preview(
                {"scope": "internal", "fileFormat": "pdf"}, client
            )
            data = debug_response.json()
            self.assertEqual(
                [scope["key"] for scope in data["scopes"]],
                ["internal", "handover", "recovery"],
            )
            self.assertEqual(data["preview"]["scope"], "internal")
            self.assertTrue(data["preview"]["canDownload"])
            self.assertTrue(data["preview"]["filename"].endswith(".pdf"))
            recovery = self.preview({"scope": "recovery"}, client).json()["preview"]
            self.assertFalse(recovery["available"])
            self.assertFalse(recovery["canDownload"])
            self.assertIn("separate backup and recovery", recovery["unavailableReason"])
            self.assertEqual(
                self.preview({"scope": "handover"}, client).status_code, 400
            )
            self.assertEqual(
                self.preview(
                    {
                        "scope": "handover",
                        "customer": str(self.customer.pk),
                        "fileFormat": "pdf",
                    },
                    client,
                ).status_code,
                400,
            )
            self.assertEqual(
                self.preview(
                    {"scope": "handover", "customer": str(self.customer.pk)},
                    client,
                ).json()["preview"]["canDownload"],
                False,
            )
            self.assertEqual(
                self.preview({"scope": "unknown"}, client).status_code, 400
            )
            self.assertEqual(
                self.preview(
                    {"scope": "internal", "fileFormat": "exe"}, client
                ).status_code,
                400,
            )
            self.assertEqual(
                self.preview(
                    {
                        "scope": "internal",
                        "fileFormat": "pdf",
                        "includeHistory": "1",
                        "from": "bad",
                    },
                    client,
                ).status_code,
                400,
            )
            self.assertEqual(
                self.preview(
                    {
                        "scope": "internal",
                        "fileFormat": "pdf",
                        "from": "2026-01-01",
                    },
                    client,
                ).status_code,
                400,
            )
            self.assertEqual(
                self.preview(
                    {"scope": "internal", "fileFormat": "pdf", "extra": "1"}, client
                ).status_code,
                400,
            )
        self.assertEqual(
            self.download({"scope": "recovery", "format": "zip"}).status_code, 400
        )
        self.assertEqual(
            self.download(
                {
                    "scope": "handover",
                    "format": "pdf",
                    "customer": str(self.customer.pk),
                }
            ).status_code,
            400,
        )
        self.assertEqual(
            self.download({"scope": "handover", "format": "zip"}).status_code, 400
        )
        self.assertEqual(
            self.download(
                {"scope": "internal", "format": "pdf", "unknown": True}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.download(
                {"scope": "internal", "format": "pdf", "includeHistory": "yes"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.download(
                {"scope": "internal", "format": "pdf", "from": "2026-01-01"}
            ).status_code,
            400,
        )
        response = self.client.post(
            "/api/exports/download",
            json.dumps([]),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            "/api/exports/download",
            json.dumps({"scope": "internal", "format": "pdf", "pad": "x" * 9000}),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, 413)

    def test_internal_zip_pdf_json_csv_round_trip_and_audit(self):
        self.configure_provider()
        formula = Customer.objects.create(
            name="=SUM(A1)", kind="Business", status="Client"
        )
        long_name = "Long Client " + "Very Long Customer Name " * 6 + "End Marker"
        long_customer = Customer.objects.create(
            name=long_name[:180], kind="Business", status="Client"
        )
        customer_audit(
            formula,
            self.owner,
            formula.id,
            "Customer created",
            {"status": [None, "Client"]},
            initial=True,
        )
        customer_audit(
            long_customer,
            self.owner,
            long_customer.id,
            "Customer created",
            {"status": [None, "Client"]},
            initial=True,
        )
        preview_response = self.preview(
            {
                "scope": "internal",
                "fileFormat": "zip",
                "includeHistory": "1",
            }
        )
        self.assertEqual(preview_response.status_code, 200, preview_response.content)
        preview = preview_response.json()["preview"]
        self.assertTrue(preview["canDownload"])
        self.assertEqual(preview["format"], "zip")
        self.assertTrue(preview["filename"].endswith("-package.zip"))
        self.assertEqual(preview["counts"]["historySections"], 8)
        self.assertGreaterEqual(preview["counts"]["historyEvents"], 2)
        self.assertIsNotNone(preview["dateRange"])
        self.assertNotIn("provider-secret-7f3a", json.dumps(preview))
        self.assertFalse(Audit.objects.filter(source="foundation.export").exists())

        business_before = Business.objects.count()
        response = self.download(
            {"scope": "internal", "format": "zip", "includeHistory": True}
        )
        payload = self.body(response)
        self.assertEqual(response.status_code, 200, payload[:300])
        self.assertEqual(response["Content-Type"], "application/zip")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertNotIn(b"provider-secret-7f3a", payload)
        self.assertNotIn(b"https://example.test", payload)
        self.assertEqual(Business.objects.count(), business_before)
        audit = Audit.objects.get(source="foundation.export")
        self.assertEqual(audit.actor_id, self.owner.pk)
        self.assertEqual(audit.action, "internal_report.exported")
        self.assertEqual(audit.entity, "report")
        self.assertEqual(
            set(audit.metadata),
            {
                "scope",
                "format",
                "from",
                "to",
                "metrics",
                "historySections",
                "historyEvents",
                "sizeBytes",
            },
        )
        self.assertNotIn("Long Client", json.dumps(audit.metadata))
        self.assertNotIn("provider-secret-7f3a", json.dumps(audit.metadata))
        self.assertGreaterEqual(audit.metadata["metrics"], 14)
        self.assertGreaterEqual(audit.metadata["historyEvents"], 2)

        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            entries = {
                info.filename: archive.read(info.filename)
                for info in archive.infolist()
            }
        self.assertIn("README.txt", entries)
        self.assertIn("manifest.json", entries)
        manifest = json.loads(entries["manifest.json"])
        self.assertEqual(manifest["kind"], "internal_report_package")
        self.assertEqual(manifest["audience"], "Internal use only")
        manifest_paths = {entry["path"] for entry in manifest["files"]}
        self.assertEqual(
            manifest_paths,
            {
                "README.txt",
                "Report/report.pdf",
                "Report/report.json",
                "Report/metrics.csv",
                "Report/events.csv",
                "Report/providers.csv",
            },
        )
        for entry in manifest["files"]:
            self.assertEqual(entries[entry["path"]], entries[entry["path"]])
            self.assertEqual(entry["size"], len(entries[entry["path"]]))
            self.assertEqual(
                entry["sha256"], hashlib.sha256(entries[entry["path"]]).hexdigest()
            )
        report_json = json.loads(entries["Report/report.json"])
        self.assertEqual(report_json["format"], "jasper-one-internal-report")
        self.assertEqual(report_json["schema"], 1)
        self.assertEqual(report_json["audience"], "Internal use only")
        self.assertTrue(report_json["report"]["groups"])
        self.assertEqual(len(report_json["history"]["sections"]), 8)
        self.assertIn("Internal use only", report_json["notice"])
        self.assertNotIn("provider-secret-7f3a", json.dumps(report_json))

        events_csv = entries["Report/events.csv"].decode("utf-8-sig")
        self.assertIn("'=SUM(A1)", events_csv)
        metrics_csv = entries["Report/metrics.csv"].decode("utf-8-sig")
        self.assertIn("current,Pipeline", metrics_csv)
        self.assertIn("history,Customers", metrics_csv)
        providers_csv = entries["Report/providers.csv"].decode("utf-8-sig")
        self.assertIn("provider", providers_csv)

        pages = self.pdf_text(entries["Report/report.pdf"])
        self.assertGreaterEqual(len(pages), 2)
        text = self.normalized(" ".join(pages))
        self.assertIn("Jasper One internal report", text)
        self.assertIn("Internal use only", text)
        self.assertIn("Reporting center", text)
        self.assertIn("Open opportunities", text)
        self.assertIn("Customers created in range", text)
        self.assertIn("=SUM(A1)", text)
        self.assertIn("End Marker", text)
        self.assertIn("Page 1 of", " ".join(pages))
        metric_labels = [
            metric["label"]
            for group in report_json["report"]["groups"]
            for metric in group["metrics"]
        ]
        for page_text in pages:
            page_normalized = self.normalized(page_text)
            if any(label in page_normalized for label in metric_labels):
                self.assertIn("Value:", page_normalized)
        active_page = next(
            page_text for page_text in pages if "Active projects" in page_text
        )
        self.assertIn("Value:", self.normalized(active_page))
        self.assertNotIn("provider-secret-7f3a", text)
        self.assertNotIn(
            "provider-secret-7f3a", entries["Report/report.pdf"].decode("latin1")
        )

        # Individual machine-readable JSON and spreadsheet ZIP.
        json_response = self.download({"scope": "internal", "format": "json"})
        self.assertEqual(json_response.status_code, 200)
        self.assertEqual(json_response["Content-Type"], "application/json")
        self.assertIn(".json", json_response["Content-Disposition"])
        machine = json.loads(self.body(json_response))
        self.assertEqual(machine["format"], "jasper-one-internal-report")
        self.assertIsNone(machine["history"])
        self.assertNotIn("provider-secret-7f3a", json.dumps(machine))

        csv_response = self.download(
            {"scope": "internal", "format": "csv", "includeHistory": True}
        )
        self.assertEqual(csv_response.status_code, 200)
        self.assertEqual(csv_response["Content-Type"], "application/zip")
        with zipfile.ZipFile(io.BytesIO(self.body(csv_response))) as archive:
            names = set(archive.namelist())
            self.assertEqual(
                names,
                {
                    "Report/metrics.csv",
                    "Report/events.csv",
                    "Report/providers.csv",
                    "manifest.json",
                },
            )
            self.assertIn(
                "'=SUM(A1)", archive.read("Report/events.csv").decode("utf-8-sig")
            )
            self.assertEqual(
                json.loads(archive.read("manifest.json"))["kind"],
                "internal_report_spreadsheet",
            )
        self.assertEqual(
            Audit.objects.filter(
                source="foundation.export", action="internal_report.exported"
            ).count(),
            3,
        )
        self.assertEqual(ledger.verify()[0], Audit.objects.count())

    def test_handover_requires_current_preview(self):
        self.add_document("Original.txt", b"First")
        scope = {"scope": "handover", "customer": str(self.customer.pk)}
        preview = self.preview(scope).json()["preview"]
        request = dict(scope, format="zip")
        self.assertEqual(self.download(request).status_code, 409)
        self.add_document("Later.txt", b"Second")
        request["manifestRevision"] = preview["manifestRevision"]
        self.assertEqual(self.download(request).status_code, 409)
        self.assertFalse(Audit.objects.filter(action="customer_handover.exported").exists())
        request["manifestRevision"] = self.preview(scope).json()["preview"]["manifestRevision"]
        self.assertEqual(self.download(request).status_code, 200)

    def test_customer_handover_package_manifest_missing_files_and_separation(self):
        self.add_document("Current plan.txt", b"Current plan body")
        formula_name = "=SUM(A1) site survey.txt"
        self.add_document(formula_name, b"Formula-named file body")
        long_name = ("Long file name " * 9) + "end.txt"
        self.add_document(
            long_name[:159] + "x.txt" if len(long_name) > 159 else long_name,
            b"Long file body",
        )
        self.add_document(
            "Current revision.txt",
            b"New revision body",
            current=2,
        )
        self.add_document("Archived.txt", b"Archived body", state="archive")
        self.add_document("Recycled.txt", b"Recycled body", state="trash")
        self.add_document(
            "Profile.png",
            b"Profile portrait body",
            portrait=True,
        )
        self.add_document(
            "Folder",
            b"",
            folder=True,
            current=0,
        )
        self.add_document("Unlinked.txt", b"Unlinked body", customer=False)
        other = Customer.objects.create(
            name="Other Customer", kind="Business", status="Client"
        )
        self.add_document("Other linked.txt", b"Other customer body", customer=other)

        preview_response = self.preview(
            {"scope": "handover", "customer": str(self.customer.pk)}
        )
        self.assertEqual(preview_response.status_code, 200, preview_response.content)
        preview = preview_response.json()["preview"]
        self.assertTrue(preview["canDownload"], preview)
        self.assertEqual(preview["counts"]["files"], 4)
        self.assertEqual(preview["counts"]["missingFiles"], 0)
        self.assertEqual(preview["customer"]["name"], "Synthetic Client")
        statuses = {row["name"]: row["status"] for row in preview["files"]}
        self.assertTrue(all(status == "ready" for status in statuses.values()))
        self.assertNotIn("Archived.txt", statuses)
        self.assertNotIn("Recycled.txt", statuses)
        self.assertNotIn("Profile.png", statuses)
        self.assertNotIn("Folder", statuses)
        self.assertNotIn("Unlinked.txt", statuses)
        self.assertNotIn("Other linked.txt", statuses)
        self.assertNotIn("Internal note", json.dumps(preview))

        business_before = Business.objects.count()
        response = self.download(
            {"scope": "handover", "format": "zip", "customer": str(self.customer.pk), "manifestRevision": preview["manifestRevision"]}
        )
        payload = self.body(response)
        self.assertEqual(response.status_code, 200, payload[:300])
        self.assertEqual(Business.objects.count(), business_before)
        self.assertNotIn(b"Internal note", payload)
        self.assertNotIn(b"Prior internal revision", payload)
        self.assertNotIn(b"Archived body", payload)
        self.assertNotIn(b"Recycled body", payload)
        self.assertNotIn(b"Profile portrait body", payload)
        self.assertNotIn(b"Unlinked body", payload)
        self.assertNotIn(b"Other customer body", payload)
        audit = Audit.objects.get(
            source="foundation.export", action="customer_handover.exported"
        )
        self.assertEqual(audit.actor_id, self.owner.pk)
        self.assertEqual(audit.customer_id, self.customer.pk)
        self.assertEqual(
            set(audit.metadata), {"scope", "format", "files", "totalBytes"}
        )
        self.assertEqual(audit.metadata["files"], 4)
        self.assertNotIn("Synthetic Client", json.dumps(audit.metadata))
        self.assertNotIn("Current plan.txt", json.dumps(audit.metadata))

        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            entries = {
                info.filename: archive.read(info.filename)
                for info in archive.infolist()
            }
        self.assertIn("README.txt", entries)
        self.assertIn("manifest.json", entries)
        manifest = json.loads(entries["manifest.json"])
        self.assertEqual(manifest["kind"], "customer_handover")
        self.assertEqual(manifest["customer"]["number"], self.customer.number)
        self.assertIn("not an", entries["README.txt"].decode())
        self.assertEqual(len(manifest["files"]), 5)
        for entry in manifest["files"]:
            self.assertIn(entry["path"], entries)
            self.assertEqual(entry["size"], len(entries[entry["path"]]))
            self.assertEqual(
                entry["sha256"], hashlib.sha256(entries[entry["path"]]).hexdigest()
            )
        file_data = {
            entry["sha256"]: entries[entry["path"]] for entry in manifest["files"]
        }
        self.assertIn(hashlib.sha256(b"Current plan body").hexdigest(), file_data)
        self.assertIn(hashlib.sha256(b"New revision body").hexdigest(), file_data)
        self.assertNotIn(
            hashlib.sha256(b"Prior internal revision").hexdigest(), file_data
        )
        self.assertTrue(any(path.startswith("Handover/") for path in entries))
        self.assertTrue(
            all(
                path.startswith(("Handover/", "manifest.json", "README.txt"))
                for path in entries
            )
        )

        # Missing file: preview reports it and download fails closed without audit.
        blob = Blob.objects.get(digest=hashlib.sha256(b"Current plan body").hexdigest())
        (self.storage_root / blob.digest).unlink()
        missing_preview = self.preview(
            {"scope": "handover", "customer": str(self.customer.pk)}
        ).json()["preview"]
        self.assertFalse(missing_preview["canDownload"])
        self.assertEqual(missing_preview["counts"]["missingFiles"], 1)
        self.assertIn("integrity checks", missing_preview["unavailableReason"])
        audits_before = Audit.objects.filter(source="foundation.export").count()
        failed = self.download(
            {"scope": "handover", "format": "zip", "customer": str(self.customer.pk), "manifestRevision": preview["manifestRevision"]}
        )
        self.assertEqual(failed.status_code, 409)
        self.assertIn("integrity", failed.json()["detail"])
        self.assertEqual(
            Audit.objects.filter(source="foundation.export").count(), audits_before
        )

        empty = Customer.objects.create(
            name="Empty Customer", kind="Business", status="Client"
        )
        empty_preview = self.preview(
            {"scope": "handover", "customer": str(empty.pk)}
        ).json()["preview"]
        self.assertFalse(empty_preview["canDownload"])
        self.assertIn("No active linked files", empty_preview["unavailableReason"])
        self.assertEqual(
            self.download(
                {"scope": "handover", "format": "zip", "customer": str(empty.pk)}
            ).status_code,
            400,
        )
        self.assertEqual(ledger.verify()[0], Audit.objects.count())
