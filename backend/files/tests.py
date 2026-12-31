import io
import json
import tempfile
import time
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client
from PIL import Image

from customers.models import Customer
from .models import Node, Event, Revision, Blob, Link
from .storage import sha, usage

BASE = "/api/files"


def picture(kind="PNG"):
    output = io.BytesIO()
    Image.new("RGB", (100, 80), "blue").save(output, kind)
    return output.getvalue()


class Files(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        settings = self.settings(JASPER_STORAGE=temp.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.user = User.objects.create_superuser("operator")
        self.client.force_login(self.user)
        self.a, self.b = [Customer.objects.create(name=k, kind=k, status="Lead")
                          for k in ("Business", "Individual")]

    def upload(self, name="note.txt", data=b"Sample", scope="", **kwargs):
        return self.client.post(BASE + "/upload" + scope, {
            "file": SimpleUploadedFile(name, data), "original": name, "nonce": str(uuid.uuid4()),
            "digest": sha(data), **kwargs}, secure=True)

    def create(self, *args, **kwargs):
        response = self.upload(*args, **kwargs)
        self.assertEqual(response.status_code, 201, response.content)
        return Node.objects.get(pk=response.json()["id"])

    def action(self, node, action, scope="", **kwargs):
        node.refresh_from_db()
        return self.client.post(BASE + "/change" + scope, {
            "action": action, "items": {str(node.pk): node.generation}, "confirm": True, **kwargs},
            content_type="application/json", secure=True)

    def get(self, path=""):
        return self.client.get(BASE + path, secure=True)

    def test_locations_belong_to_a_single_link(self):
        from customers.models import Location
        office, annex, foreign = [Location.objects.create(customer=c,name=n,address="Sample")
                                  for c,n in [(self.a,"HQ"),(self.a,"Annex"),(self.b,"Remote")]]
        scope = "?customer="+str(self.a.pk)
        places = [str(office.pk),str(annex.pk)]
        nonce = str(uuid.uuid4())
        self.assertEqual(self.upload(scope=scope,locations=json.dumps([str(foreign.pk)])).status_code,400)
        self.assertFalse(Node.objects.exists())
        doc=self.create(scope=scope,locations=json.dumps(places),nonce=nonce)
        self.assertEqual(self.upload(scope=scope,locations=json.dumps(places),nonce=nonce).status_code,200)
        self.assertEqual(self.upload(scope=scope,locations="[]",nonce=nonce).status_code,409)
        self.assertEqual(self.action(doc,"link",customerId=self.b.pk).status_code,200)
        self.assertEqual(self.get("?customer="+str(self.b.pk)).json()[0]["locations"],[])
        self.assertEqual(len(self.get(scope).json()[0]["locations"]),2)
        office.archived=True
        office.save()
        self.assertEqual(self.action(doc,"locations",scope,locations=[]).status_code,409)
        self.assertEqual(self.action(doc,"locations",scope,locations=[],companyWide=True).status_code,200)
        self.assertEqual(self.action(doc,"locations",scope,locations=places).status_code,400)
        self.assertFalse(self.get(scope).json()[0]["locations"])

    def test_rename_move_and_conflicts(self):
        doc = self.create(path="North/Field")
        folder = doc.parent
        self.assertEqual(self.action(folder, "edit", name="Sites").status_code, 200)
        self.assertEqual(self.action(folder.parent, "move", parent=folder.pk).status_code, 409)
        self.assertEqual(self.action(folder, "move").status_code, 200)
        self.assertEqual(self.action(doc, "move").status_code, 200)
        self.assertEqual(self.action(doc, "edit", name="Final.txt").status_code, 200)
        self.assertEqual(self.upload("FINAL.TXT").status_code, 409)
        doc.refresh_from_db()
        self.assertIsNone(doc.parent)
        self.assertEqual(doc.name, "Final.txt")
        self.assertEqual(self.action(doc, "edit", name="evil.pdf").status_code, 400)
        self.assertEqual(Event.objects.filter(node=doc, action="move").count(), 1)

    def test_upload_returns_revision_and_generation_for_field_links(self):
        token = str(uuid.uuid4())
        response = self.upload(
            "photo.png", data=picture(), scope="?customer=" + str(self.a.pk),
            nonce=token,
        )
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertTrue(uuid.UUID(body["revision"]))
        self.assertEqual(body["generation"], 1)
        replay = self.upload(
            "photo.png", data=picture(), scope="?customer=" + str(self.a.pk),
            nonce=token,
        )
        self.assertEqual(replay.status_code, 200, replay.content)
        self.assertEqual(replay.json()["revision"], body["revision"])
        self.assertEqual(replay.json()["generation"], body["generation"])

    def test_retry_and_interruption(self):
        token = str(uuid.uuid4())
        self.assertEqual(self.upload(nonce=token, digest=sha(b"truncated")).status_code, 400)
        with patch("files.storage.os.rename", side_effect=OSError):
            self.assertEqual(self.upload(nonce=token).status_code, 503)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertFalse(Node.objects.exists())
        doc = self.create(nonce=token)
        self.assertEqual(self.upload(nonce=token).json()["id"], str(doc.pk))
        self.assertEqual(self.upload(nonce=token, data=b"different").status_code, 409)
        self.assertEqual(Revision.objects.count(), 1)
        orphan = self.root / ("a" * 64)
        orphan.write_bytes(b"incomplete")
        usage(clean=True, verify=True)
        self.assertFalse(orphan.exists())
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_revisions_and_append_only_restore(self):
        doc = self.create()
        self.create("update.txt", b"New", id=doc.pk, generation=1, notes="Second", expires="2028-02-01")
        self.assertEqual(self.upload(id=doc.pk, generation=1).status_code, 409)
        self.assertEqual(self.action(doc, "restoreVersion", version=1).status_code, 200)
        versions = self.get(f"/{doc.id}").json()["history"]
        self.assertEqual([v["number"] for v in versions], [3, 2, 1])
        self.assertEqual(versions[1]["expires"], "2028-02-01")
        self.assertEqual(versions[0]["restored"], 1)
        for i, data in enumerate([b"Sample", b"New", b"Sample"], 1):
            res = self.get(f"/{doc.id}/{i}/download")
            self.assertIn("attachment", res["Content-Disposition"])
            self.assertEqual(b"".join(res.streaming_content), data)

    def test_customer_boundary_and_shared_content(self):
        a, b = [f"?customer={c.id}" for c in (self.a, self.b)]
        doc = self.create("logo.png", picture(), a)
        path = f"/{doc.id}"
        for suffix in ["", "/1/preview", "/1/thumb", "/1/download"]:
            self.assertEqual(self.get(path + suffix + b).status_code, 404)
        self.assertEqual(self.action(doc, "link", a, customerId=self.b.pk).status_code, 403)
        self.assertEqual(self.action(doc, "link", customerId=self.b.pk).status_code, 200)
        self.assertEqual(self.action(doc, "archive", b).status_code, 409)
        self.assertEqual(len(self.get(path + b).json()["links"]), 1)
        for scope in [a, b]:
            self.assertEqual(self.action(doc, "portrait", scope).status_code, 200)
            self.assertEqual(self.get(path + "/1/thumb" + scope)["Content-Type"], "image/jpeg")
        self.assertEqual(Link.objects.filter(portrait=True).count(), 2)
        self.assertEqual(self.action(doc, "trash").status_code, 409)
        self.assertEqual(self.action(doc, "unlink", a).status_code, 200)
        self.assertEqual(self.get(path + a).status_code, 404)
        self.assertEqual(self.get(path + b).status_code, 200)
        self.assertEqual(Blob.objects.count(), 1)

    def test_power_file_conflicts(self):
        from core.test_accounts import operator
        u = operator()
        self.client.force_login(u)
        doc = self.create()
        self.client.force_login(self.user)
        self.assertEqual(self.action(doc, "archive").status_code, 200)
        self.client.force_login(u)
        self.assertEqual(self.action(doc, "restore").status_code, 200)
        self.assertEqual(self.action(doc, "trash").status_code, 200)
        self.assertEqual(Revision.objects.count(), 1)

    def test_archive_trash_restore_conflict(self):
        doc = self.create()
        for action in ("archive", "restore", "trash"):
            self.assertEqual(self.action(doc, action).status_code, 200)
        self.create()
        self.assertEqual(self.action(doc, "restore").status_code, 409)
        self.assertEqual(self.action(doc, "restore", name="recovered.txt").status_code, 200)
        self.assertEqual(Revision.objects.count(), 2)

    def test_copy_and_storage(self):
        doc = self.create("logo.png", picture())
        self.assertEqual(self.action(doc, "copy", name="second.png").status_code, 200)
        self.action(doc, "trash")
        result = self.get("/storage").json()
        self.assertEqual(result["objects"], 1)
        self.assertEqual(result["logical"]["total"], len(picture()) * 2)
        self.assertEqual(result["logical"]["trash"], len(picture()))
        self.assertEqual(result["disk"], sum(p.stat().st_blocks*512 for p in self.root.iterdir()))
        self.assertGreater(result["thumbnails"], 0)
        self.assertGreater(result["available"], 0)

    def test_access_and_csrf(self):
        doc = self.create("demo.pdf", picture("PDF"), form="yes")
        self.assertTrue(doc.form)
        self.assertEqual(self.get(f"/{doc.id}/1/preview").status_code, 200)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.user)
        self.assertEqual(strict.post(BASE + "/change", {}, secure=True).status_code, 403)
        self.client.logout()
        for account in (None, User.objects.create(username="staff", is_staff=True)):
            if account:
                self.client.force_login(account)
            for path in ["", "/storage", f"/{doc.id}", *[f"/{doc.id}/1/{mode}" for mode in
                                                         ("thumb", "preview", "download")]]:
                self.assertEqual(self.get(path).status_code, 403)
            self.assertEqual(self.upload().status_code, 403)
            self.assertEqual(self.action(doc, "archive").status_code, 403)

    def test_paths_types_and_corruption(self):
        for name in ("../private.txt", ".hidden.txt", "nul.txt", "bad.exe", "bad.png", "bad.pdf", "a/b.txt"):
            self.assertEqual(self.upload(name).status_code, 400)
        self.assertEqual(self.upload(path="../foo").status_code, 400)
        self.assertEqual(self.upload(data=b"<script>").status_code, 400)
        doc = self.create()
        obj = self.root / sha(b"Sample")
        obj.write_bytes(b"Bad")
        self.assertEqual(self.get(f"/{doc.id}/1/download").status_code, 503)
        obj.unlink()
        obj.symlink_to(self.root / "missing")
        self.assertEqual(self.get(f"/{doc.id}/1/download").status_code, 503)
        with self.assertRaises(OSError):
            usage(clean=True)

    def test_package_limits_scope(self):
        doc = self.create(path="Assets", notes="Internal note")
        other = self.create("second.txt", data=b"Other")
        self.action(doc, "link", customerId=self.a.pk)
        def package(node, scope=""):
            return self.client.post(BASE + "/package" + scope, {"items": {str(node.pk): node.generation}},
                                    content_type="application/json", secure=True)
        self.assertEqual(package(other, "?customer="+str(self.a.pk)).status_code, 404)
        data = b"".join(package(doc.parent).streaming_content)
        self.assertNotIn(b"Internal note", data)
        self.assertNotIn(b"Other", data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entry = json.loads(z.read("manifest.json"))[0]
            self.assertIn("Assets/note.txt", entry["path"])
            self.assertEqual(z.read(entry["path"]), b"Sample")

    def test_collection_performance(self):
        start = time.monotonic()
        doc = self.create(data=b"A"*(12 << 20))
        uploaded = time.monotonic()-start
        docs = Node.objects.bulk_create([Node(name=f"File {i}.txt", current=1) for i in range(2000)])
        Revision.objects.bulk_create([Revision(node=n, blob_id=blob,
                                               original=n.name, actor=self.user, number=1)
                                      for blob in [doc.revision_set.get().blob_id] for n in docs])
        start = time.monotonic()
        self.assertEqual(len(self.get().json()), 2001)
        elapsed = time.monotonic()-start
        print(f"12 MiB upload {uploaded:.3f}s, 2001 entries {elapsed:.3f}s")
        self.assertLess(elapsed, 8)
        self.assertLess(uploaded, 12)

    def test_merge_preserves_links_and_portrait(self):
        doc = self.create("badge.png", picture())
        self.action(doc, "link", customerId=self.a.pk)
        self.action(doc, "link", customerId=self.b.pk)
        self.action(doc, "portrait", "?customer=" + str(self.b.pk))
        self.a.refresh_from_db()
        url = f"/api/customers/{self.a.pk}/merge"
        payload = dict(source=self.b.number, action="preview", version=self.a.version)
        def post():
            return self.client.post(url, payload, content_type="application/json", secure=True)
        preview = post().json()
        self.assertEqual(preview["move"]["files"], [str(doc.pk)])
        payload.update(token=preview["token"], action="confirm", confirmed=True, reason="Test",
                       choices={key: "keep" for key in preview["conflicts"]})
        self.assertEqual(post().status_code, 200)
        self.assertEqual(Link.objects.get().customer, self.a)
        self.assertTrue(Link.objects.get().portrait)
        self.assertTrue(Event.objects.filter(node=doc, action="customer.merge").exists())
        candidates = self.client.post("/api/customers/search", {"q": self.b.number},
                                      content_type="application/json", secure=True)
        self.assertEqual([r["id"] for r in candidates.json()["items"]], [str(self.a.pk)])
        self.assertEqual(self.action(doc, "link", customerId=self.b.pk).status_code, 404)

    def test_bulk_change_rolls_back_when_any_link_protected(self):
        doc = self.create()
        other = self.create("second.txt")
        self.action(other, "link", customerId=self.a.pk)
        other.refresh_from_db()
        r = self.client.post(BASE + "/change", {"action": "trash", "confirm": True,
            "items": {str(x.pk): x.generation for x in [doc, other]}},
            content_type="application/json", secure=True)
        self.assertEqual(r.status_code, 409)
        self.assertFalse(Node.objects.filter(state="trash").exists())
        self.assertFalse(Event.objects.filter(action="trash").exists())

    def test_explicit_customer_choice_by_identity(self):
        from customers.models import Person, Contact
        self.a.name = self.b.name = "Juniper Studio"
        self.a.legal_name = "North Coast Holdings"
        self.a.status = "Do Not Engage"
        self.b.status = "Archived"
        self.a.save()
        self.b.save()
        Contact.objects.create(customer=self.a, person=Person.objects.create(name="Fern Coast"))

        def search(q):
            result = self.client.post("/api/customers/search", {"q": q},
                                      content_type="application/json", secure=True)
            return {row["id"]: row["status"] for row in result.json()["items"]}

        self.assertEqual(search("Juniper"), {str(self.a.pk): "Do Not Engage", str(self.b.pk): "Archived"})
        self.assertNotIn(str(self.b.pk), search(""))
        for q in (self.a.number, "north coast", "Fern Coast"):
            self.assertEqual(search(q), {str(self.a.pk): "Do Not Engage"})
        doc = self.create()
        self.assertEqual(self.action(doc, "link", number=self.a.number).status_code, 400)
        self.assertEqual(self.action(doc, "link", customerId=self.b.pk, confirm=False).status_code, 403)
        self.assertFalse(Link.objects.exists())
        self.assertEqual(self.action(doc, "link", customerId=self.b.pk).status_code, 200)
        self.assertEqual(Link.objects.get().customer_id, self.b.pk)
        self.assertTrue(Event.objects.filter(action="link", node=doc, actor=self.user).exists())
        self.client.logout()
        self.assertEqual(self.action(doc, "link", customerId=self.a.pk).status_code, 403)

    def test_conflict_retry_scope_and_concurrency(self):
        doc = self.create(path=self.a.number + "/Site")
        scope = "?customer=" + str(self.a.pk)
        hidden = self.upload(path="Site", scope=scope)
        self.assertEqual(hidden.status_code, 409)
        self.assertNotIn("existing", hidden.json())
        self.action(doc, "link", customerId=self.a.pk)
        conflict = self.upload(path="Site", scope=scope)
        self.assertEqual(conflict.status_code, 409)
        existing = conflict.json()["existing"]
        self.assertEqual(existing["id"], str(doc.pk))
        kwargs = dict(id=existing["id"], generation=existing["generation"], scope=scope,
                      nonce=str(uuid.uuid4()), notes="Reviewed", data=b"Revision two", confirm="yes")
        self.assertEqual(self.upload(**kwargs).status_code, 201)
        self.assertEqual(self.upload(**kwargs).status_code, 200)
        kwargs["nonce"] = str(uuid.uuid4())
        self.assertEqual(self.upload(**kwargs).status_code, 409)
        self.assertEqual(doc.revision_set.count(), 2)
        self.assertEqual(doc.revision_set.get(number=1).blob_id, sha(b"Sample"))
        self.assertEqual(doc.revision_set.get(number=2).notes, "Reviewed")

    def test_blocker_identity_and_distinct_physical_usage(self):
        doc = self.create("portrait.png", picture())
        self.action(doc, "link", customerId=self.a.pk)
        self.action(doc, "portrait", "?customer="+str(self.a.pk))
        self.action(doc, "link", customerId=self.b.pk)
        result = self.action(doc, "trash")
        self.assertEqual(result.status_code, 409)
        self.assertEqual({row["number"]: row["role"] for row in result.json()["links"]},
                         {self.a.number: "Business logo", self.b.number: "Customer file"})
        self.assertEqual(Link.objects.count(), 2)
        before = self.get("/storage").json()
        (self.root / "untracked.thumb").write_bytes(b"orphan")
        after = self.get("/storage").json()
        self.assertGreaterEqual(after["capacity"], after["free"])
        self.assertGreaterEqual(after["free"], after["available"])
        self.assertEqual(after["disk"] - after["orphan"], before["disk"])
        self.assertEqual(before["thumbnails"], after["thumbnails"])
        self.assertEqual(after["logical"]["total"], len(picture()))
