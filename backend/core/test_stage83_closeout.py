"""Stage 8.3 chunk 5 cache and secret exclusion checks. Synthetic data only."""

import io
import json
import os
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from customers.models import Customer
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from equipment.vault import cipher
from files import storage
from files.models import Link, Node, Revision
from projects.models import Project

from core.models import InboxItem, InboxStream, IntegrationSetting
from core.test_accounts import operator

PROVIDER_SECRET = b"stage83-provider-secret-4c1f"
CUSTOMER_NOTE = b"stage83-customer-note-8d2a"
FILE_BODY = b"stage83-file-body-7b61 synthetic closeout file body"
FILE_NOTE = b"stage83-file-note-9e04"
RAW_MAIL = b"stage83-raw-mail-2f77"
MARKERS = (PROVIDER_SECRET, CUSTOMER_NOTE, FILE_BODY, FILE_NOTE, RAW_MAIL)


@override_settings(ALLOWED_HOSTS=["testserver"])
class Stage83Closeout(TestCase):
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
            name="Stage83 Closeout Client",
            kind="Business",
            status="Client",
            notes=CUSTOMER_NOTE.decode(),
        )
        Project.objects.create(
            customer=self.customer,
            name="Stage83 Closeout Project",
            kind="Infrastructure",
            status="Planning",
        )
        blob = storage.publish(FILE_BODY, b"", "TXT", 0)
        node = Node.objects.create(
            name="Stage83 Closeout Document.txt", state="active", current=1
        )
        Revision.objects.create(
            node=node,
            blob=blob,
            number=1,
            original="Stage83Closeout.txt",
            actor=self.owner,
            notes=FILE_NOTE.decode(),
        )
        Link.objects.create(node=node, customer=self.customer)
        stream = InboxStream.objects.create(provider="gmail", account=uuid4())
        InboxItem.objects.create(
            stream=stream,
            identity="stage83-closeout-mail",
            thread="stage83-closeout-thread",
            fingerprint="stage83-closeout-fingerprint",
            original=RAW_MAIL,
            kind="Mail",
            status="Linked",
            customer=self.customer,
        )
        row = IntegrationSetting.objects.create(provider="inkvoice", version=0)
        payload = {
            "settings": {
                "base": "https://example.test",
                "secret": PROVIDER_SECRET.decode(),
            },
            "verified": True,
        }
        nonce = os.urandom(12)
        key = f"jasper.integration.v1:inkvoice:{row.pk}:1".encode()
        row.version = 1
        row.sealed = nonce + cipher().encrypt(nonce, json.dumps(payload).encode(), key)
        row.save(update_fields=["version", "sealed"])

    @staticmethod
    def content(response):
        if getattr(response, "streaming", False):
            return b"".join(response.streaming_content)
        return response.content

    def assert_safe(self, response, label, markers=MARKERS, body=None):
        self.assertEqual(response["Cache-Control"], "no-store", label)
        content = body if body is not None else self.content(response)
        for marker in markers:
            self.assertNotIn(marker, content, f"{label}: {marker!r}")

    def test_reports_exports_and_search_are_no_store_and_exclude_secrets(self):
        for client in (self.client, self.staff_client):
            self.assert_safe(client.get("/api/reports", secure=True), "reports")
            self.assert_safe(client.get("/api/reports/history", secure=True), "history")
            self.assert_safe(
                client.get(
                    "/api/exports/preview",
                    {
                        "scope": "internal",
                        "fileFormat": "json",
                        "includeHistory": "1",
                    },
                    secure=True,
                ),
                "preview",
            )
            search = client.post(
                "/api/search",
                {"q": "Stage83"},
                content_type="application/json",
                secure=True,
            )
            self.assertEqual(search.status_code, 200)
            self.assert_safe(search, "search")
            self.assertIn("Stage83 Closeout Document.txt", search.content.decode())
            self.assert_safe(
                client.get("/api/search/library", secure=True), "search library"
            )

        for path in ("/reports", "/search"):
            self.assert_safe(self.client.get(path, secure=True), path)

        saved = self.staff_client.post(
            "/api/search/library",
            {"action": "save", "name": "Stage83 closeout saved", "q": "Stage83"},
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(saved.status_code, 200)
        self.assert_safe(saved, "save search")
        library = self.staff_client.get("/api/search/library", secure=True)
        self.assert_safe(library, "saved library")
        self.assertIn("Stage83 closeout saved", library.content.decode())

        preview = self.client.get(
            "/api/exports/preview",
            {"scope": "handover", "customer": str(self.customer.pk)},
            secure=True,
        )
        self.assertEqual(preview.status_code, 200)
        self.assert_safe(preview, "handover preview")

        internal_json = self.client.post(
            "/api/exports/download",
            {
                "scope": "internal",
                "format": "json",
                "includeHistory": True,
            },
            content_type="application/json",
            secure=True,
        )
        body = self.content(internal_json)
        self.assertEqual(internal_json.status_code, 200, body[:300])
        self.assert_safe(internal_json, "internal json", body=body)
        exported = json.loads(body)
        self.assertIn("groups", exported["report"])
        self.assertEqual(exported["scope"], "internal")

        full_zip = self.client.post(
            "/api/exports/download",
            {"scope": "internal", "format": "zip", "includeHistory": True},
            content_type="application/json",
            secure=True,
        )
        body = self.content(full_zip)
        self.assertEqual(full_zip.status_code, 200, body[:300])
        self.assert_safe(full_zip, "internal zip", body=body)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            names = set(archive.namelist())
            self.assertIn("Report/report.pdf", names)
            self.assertIn("Report/metrics.csv", names)
            self.assertIn("manifest.json", names)
            for name in archive.namelist():
                for marker in MARKERS:
                    self.assertNotIn(marker, archive.read(name), f"{name}: {marker!r}")

        handover = self.client.post(
            "/api/exports/download",
            {
                "scope": "handover",
                "manifestRevision": preview.json()["preview"]["manifestRevision"],
                "format": "zip",
                "customer": str(self.customer.pk),
            },
            content_type="application/json",
            secure=True,
        )
        body = self.content(handover)
        self.assertEqual(handover.status_code, 200, body[:300])
        self.assertEqual(handover["Cache-Control"], "no-store")
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            names = archive.namelist()
            self.assertIn("README.txt", names)
            self.assertIn("manifest.json", names)
            self.assertEqual(
                [name for name in names if name.startswith("Handover/")],
                ["Handover/001-Stage83Closeout.txt"],
            )
            for name in names:
                data = archive.read(name)
                for marker in (PROVIDER_SECRET, CUSTOMER_NOTE, FILE_NOTE, RAW_MAIL):
                    self.assertNotIn(marker, data, f"{name}: {marker!r}")
                if name.startswith("Handover/"):
                    self.assertEqual(data, FILE_BODY)

        anonymous = Client()
        denied = anonymous.get("/api/reports", secure=True)
        self.assertEqual(denied.status_code, 403)
        self.assert_safe(denied, "anonymous reports")

    def test_early_body_limit_rejections_keep_security_headers(self):
        cases = (
            ("/api/search", "post"),
            ("/api/search/library", "post"),
            ("/api/exports/download", "post"),
            ("/api/notifications", "post"),
        )
        for path, method in cases:
            response = getattr(self.client, method)(
                path,
                data="x" * 9000,
                content_type="application/json",
                secure=True,
            )
            self.assertEqual(response.status_code, 413, path)
            self.assertEqual(response["Cache-Control"], "no-store", path)
            self.assertIn("default-src 'self'", response["Content-Security-Policy"])
            self.assertIn("worker-src 'self'", response["Content-Security-Policy"])
            self.assertNotIn(b"x" * 100, response.content)
