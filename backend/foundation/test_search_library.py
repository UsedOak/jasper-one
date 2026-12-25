import json
from datetime import datetime
from uuid import uuid4

from core.models import Account
from core.test_accounts import operator
from customers.models import Contact, Customer, Location, Merge, Opportunity, Person
from django.contrib.auth.models import User
from django.test import Client, TestCase
from equipment.models import Asset, Label
from files.models import Link, Node
from projects.models import Project, Website
from service.models import Record

from .search import providers, results


class SearchDiscoveryTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner")
        self.client.force_login(self.owner)

    def search(self, data, code=200, client=None):
        response = (client or self.client).post(
            "/api/search", data, content_type="application/json", secure=True
        )
        self.assertEqual(response.status_code, code, response.content[:300])
        return response.json() if code == 200 else response

    def library(self, data, code=200, client=None):
        response = (client or self.client).post(
            "/api/search/library", data, content_type="application/json", secure=True
        )
        self.assertEqual(response.status_code, code, response.content[:300])
        return response.json() if code == 200 else response

    def seed(self, customer, suffix, number, address="Synthetic street"):
        place = Location.objects.create(
            customer=customer, name=f"Quartz {suffix} Loc", address=address
        )
        contact = Contact.objects.create(
            person=Person.objects.create(name=f"Quartz {suffix} Person"),
            customer=customer,
        )
        deal = Opportunity.objects.create(
            customer=customer, name=f"Quartz {suffix} Opp", stage="New Inquiry"
        )
        asset = Asset.objects.create(
            customer=customer, name=f"Quartz {suffix} Asset", location=place
        )
        label = Label.objects.create(
            payload=f"quartz-{suffix}", customer=customer, purpose="Quartz label"
        )
        document = Node.objects.create(name=f"Quartz {suffix} Doc.pdf")
        Link.objects.create(node=document, customer=customer)
        form = Node.objects.create(name=f"Quartz {suffix} Form.pdf", form=True)
        Link.objects.create(node=form, customer=customer)
        site = Website.objects.create(
            customer=customer,
            name=f"Quartz {suffix} Site",
            domain=f"{suffix}.example.test",
            platform="Static",
        )
        project = Project.objects.create(
            customer=customer,
            name=f"Quartz {suffix} Project",
            kind="Infrastructure",
            location=place,
            status="Planning",
        )
        ticket = Record.objects.create(
            kind="ticket",
            number=number,
            title=f"Quartz {suffix} Ticket",
            source="Manual",
            status="New",
            customer=customer,
            intent=f"quartz-ticket-{suffix}",
            fingerprint=f"qt-{suffix}",
        )
        order = Record.objects.create(
            kind="order",
            number=number + 1,
            title=f"Quartz {suffix} Order",
            source=ticket.reference,
            status="Draft",
            customer=customer,
            ticket=ticket,
            intent=f"quartz-order-{suffix}",
            fingerprint=f"qo-{suffix}",
        )
        return {
            "Customers": customer,
            "Contacts": contact,
            "Locations": place,
            "Opportunities": deal,
            "Equipment": asset,
            "QR": label,
            "Documents": document,
            "Forms": form,
            "Websites": site,
            "Projects": project,
            "Tickets": ticket,
            "Work orders": order,
        }

    def test_filters_state_customer_and_links(self):
        active = Customer.objects.create(
            name="Quartz Active", kind="Business", status="Client"
        )
        archived = Customer.objects.create(
            name="Quartz Archived", kind="Business", status="Archived"
        )
        restricted = Customer.objects.create(
            name="Quartz Restricted", kind="Business", status="Do Not Engage"
        )
        found = self.search({"q": "Quartz", "category": "Customers"})[0]["items"]
        ids = {item["id"] for item in found}
        self.assertTrue({str(active.id), str(archived.id), str(restricted.id)} <= ids)
        for state, expected in (
            ("active", {str(active.id)}),
            ("archived", {str(archived.id)}),
            ("restricted", {str(restricted.id)}),
        ):
            group = self.search(
                {"q": "Quartz", "category": "Customers", "state": state}
            )[0]
            self.assertEqual({item["id"] for item in group["items"]}, expected, state)
        group = self.search(
            {"q": "Quartz", "category": "Customers", "customer": str(active.id)}
        )[0]
        self.assertEqual({item["id"] for item in group["items"]}, {str(active.id)})
        self.assertEqual(
            self.search(
                {
                    "q": "Quartz",
                    "category": "Customers",
                    "customer": str(archived.id),
                    "state": "active",
                }
            ),
            [],
        )
        for bad in (
            {"q": "Quartz", "state": "deleted"},
            {"q": "Quartz", "customer": "not-a-customer"},
            {"q": "Quartz", "customer": 3},
        ):
            self.search(bad, 400)
        self.assertEqual(len(self.search({"q": "Quartz"})), 1)
        self.assertEqual(self.search({"q": ""}), [])
        self.assertEqual(
            self.search(
                {"q": "", "category": "Customers", "customer": str(archived.id)}
            )[0]["items"][0]["id"],
            str(archived.id),
        )

        left = self.seed(active, "left", 99101, "Lanternfield Road")
        right = self.seed(archived, "right", 99111)
        for category, wanted in left.items():
            other = right[category]
            groups = self.search(
                {"q": "Quartz", "category": category, "customer": str(active.id)}
            )
            found_ids = {item["id"] for group in groups for item in group["items"]}
            self.assertIn(str(wanted.id), found_ids, category)
            self.assertNotIn(str(other.id), found_ids, category)
        location_results = self.search(
            {"q": "Lanternfield", "category": "Projects", "customer": str(active.id)}
        )
        self.assertEqual(
            location_results[0]["items"][0]["id"], str(left["Projects"].id)
        )
        self.search(
            {
                "q": "",
                "category": "Projects",
                "state": "archived",
                "customer": str(archived.id),
            },
        )
        self.assertEqual(
            {
                item["id"]
                for item in self.search(
                    {
                        "q": "",
                        "category": "Projects",
                        "state": "active",
                        "customer": str(active.id),
                    }
                )[0]["items"]
            },
            {str(left["Projects"].id)},
        )
        oversized = json.dumps({"q": "Quartz", "padding": "a" * 9000})
        response = self.client.post(
            "/api/search", oversized, content_type="application/json", secure=True
        )
        self.assertEqual(response.status_code, 413)
        self.assertNotIn(b"padding", response.content)

    def test_merge_archival_and_file_metadata_visibility(self):
        source = Customer.objects.create(
            name="Quartz Source", kind="Business", status="Client"
        )
        target = Customer.objects.create(
            name="Quartz Target", kind="Business", status="Client"
        )
        contact = Contact.objects.create(
            customer=source,
            person=Person.objects.create(name="Quartz Source Contact"),
            role="Manager",
        )
        deal = Opportunity.objects.create(
            customer=source, name="Quartz Source Opportunity", stage="New Inquiry"
        )
        place = Location.objects.create(
            customer=source, name="Quartz Source Place", address="Quartz Lane"
        )
        document = Node.objects.create(name="Quartz Metadata.pdf", category="Report")
        Link.objects.create(node=document, customer=source)
        Merge.objects.create(
            source=source,
            target=target,
            actor=self.owner,
            reason="Synthetic duplicate",
            snapshot={},
        )
        for query, category, hidden in (
            ("Quartz Source", "Customers", source),
            ("Quartz Source Contact", "Contacts", contact),
            ("Quartz Source Opportunity", "Opportunities", deal),
            ("Quartz Source Place", "Locations", place),
        ):
            found = {
                item["id"]
                for group in results(query, category)
                for item in group["items"]
            }
            self.assertNotIn(str(hidden.id), found, category)
        self.assertEqual(
            results("Quartz Metadata", "Documents")[0]["items"][0]["id"],
            str(document.id),
        )
        source.status = "Do Not Engage"
        source.save(update_fields=["status"])
        restricted = self.search(
            {"q": "Quartz Metadata", "category": "Documents", "state": "restricted"}
        )
        self.assertEqual(restricted[0]["items"][0]["id"], str(document.id))
        self.assertIn("Do Not Engage", restricted[0]["items"][0]["status"])
        self.assertEqual(
            self.search(
                {"q": "Quartz Metadata", "category": "Documents", "state": "active"}
            ),
            [],
        )
        merged_filter = self.search(
            {"q": "Quartz", "category": "Customers", "customer": str(source.id)}
        )
        merged_ids = {item["id"] for group in merged_filter for item in group["items"]}
        self.assertIn(str(target.id), merged_ids)
        self.assertNotIn(str(source.id), merged_ids)


class SearchLibraryTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner")
        self.client.force_login(self.owner)
        self.account = Account.objects.get(user=self.owner)
        self.customer = Customer.objects.create(
            name="Quartz Library", kind="Business", status="Client"
        )
        self.other = Customer.objects.create(
            name="Quartz Survivor", kind="Business", status="Client"
        )
        self.project = Project.objects.create(
            customer=self.customer,
            name="Quartz Library Project",
            kind="Infrastructure",
            status="Planning",
        )
        self.document = Node.objects.create(name="Quartz Library Document.pdf")
        Link.objects.create(node=self.document, customer=self.customer)

    def post(self, data, code=200, client=None, path="/api/search/library"):
        response = (client or self.client).post(
            path, data, content_type="application/json", secure=True
        )
        self.assertEqual(response.status_code, code, response.content[:300])
        return response.json() if code == 200 else response

    def get(self, client=None):
        response = (client or self.client).get("/api/search/library", secure=True)
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def test_saved_searches_recent_and_bookmarks(self):
        initial = self.get()
        self.assertEqual(initial["saved"], [])
        self.assertEqual(initial["recent"], [])
        self.assertEqual(initial["bookmarks"], [])
        self.assertEqual(set(initial["categories"]), set(providers))
        self.assertEqual(
            initial["limits"], {"saved": 20, "recent": 12, "bookmarks": 50}
        )

        saved = self.post(
            {
                "action": "save",
                "name": "Quartz projects",
                "q": "Quartz",
                "category": "Projects",
                "state": "active",
                "customer": str(self.customer.id),
            }
        )
        self.assertEqual(len(saved["saved"]), 1)
        row = saved["saved"][0]
        self.assertEqual(row["name"], "Quartz projects")
        self.assertEqual(row["q"], "Quartz")
        self.assertEqual(row["category"], "Projects")
        self.assertEqual(row["state"], "active")
        self.assertEqual(row["customer"]["id"], str(self.customer.id))
        self.assertEqual(row["customer"]["name"], "Quartz Library")
        self.post({"action": "save", "name": " quartz PROJECTS ", "q": "x"}, 409)
        for bad in (
            {"action": "save", "name": "", "q": "Quartz"},
            {"action": "save", "name": "x" * 81, "q": "Quartz"},
            {"action": "save", "name": "No query"},
            {"action": "save", "name": "Bad state", "q": "Quartz", "state": "deleted"},
            {
                "action": "save",
                "name": "Bad category",
                "q": "Quartz",
                "category": "vault",
            },
            {
                "action": "save",
                "name": "Bad customer",
                "q": "Quartz",
                "customer": "nope",
            },
            {"action": "save", "name": "Extra", "q": "Quartz", "extra": True},
            {"action": "delete", "id": "bad"},
            {"action": "unknown"},
        ):
            self.post(bad, 400)
        filter_only = self.post(
            {"action": "save", "name": "Archived projects", "state": "archived"}
        )
        self.assertEqual(len(filter_only["saved"]), 2)
        removed = self.post({"action": "delete", "id": filter_only["saved"][0]["id"]})
        self.assertEqual(
            [entry["name"] for entry in removed["saved"]], ["Quartz projects"]
        )
        self.post({"action": "delete", "id": filter_only["saved"][0]["id"]}, 404)
        self.post({"action": "delete", "id": str(uuid4())}, 404)

        bookmarked = self.post(
            {"action": "bookmark", "category": "Projects", "id": str(self.project.id)}
        )
        bookmark = bookmarked["bookmarks"][0]
        self.assertTrue(bookmark["available"])
        self.assertEqual(bookmark["url"], f"/projects/{self.project.id}")
        self.assertEqual(bookmark["name"], "Quartz Library Project")
        again = self.post(
            {"action": "bookmark", "category": "Projects", "id": str(self.project.id)}
        )
        self.assertEqual(len(again["bookmarks"]), 1)
        self.post(
            {"action": "bookmark", "category": "Projects", "id": str(uuid4())}, 404
        )
        self.post(
            {"action": "bookmark", "category": "vault", "id": str(self.project.id)}, 400
        )

        recent = self.post(
            {"action": "recent", "category": "Customers", "id": str(self.customer.id)}
        )
        self.assertEqual(recent["recent"][0]["id"], str(self.customer.id))
        recent = self.post(
            {"action": "recent", "category": "Projects", "id": str(self.project.id)}
        )
        self.assertEqual(
            [item["id"] for item in recent["recent"]],
            [str(self.project.id), str(self.customer.id)],
        )
        recent = self.post(
            {"action": "recent", "category": "Projects", "id": str(self.project.id)}
        )
        self.assertEqual(
            [item["id"] for item in recent["recent"]],
            [str(self.project.id), str(self.customer.id)],
        )
        cleared = self.post({"action": "clear_recent"})
        self.assertEqual(cleared["recent"], [])

        self.project.name = "Quartz Renamed Project"
        self.project.save(update_fields=["name"])
        self.assertEqual(self.get()["bookmarks"][0]["name"], "Quartz Renamed Project")
        unbookmarked = self.post(
            {"action": "unbookmark", "category": "Projects", "id": str(self.project.id)}
        )
        self.assertEqual(unbookmarked["bookmarks"], [])
        self.assertEqual(
            self.post(
                {
                    "action": "unbookmark",
                    "category": "Projects",
                    "id": str(self.project.id),
                }
            )["bookmarks"],
            [],
        )

        self.account.refresh_from_db()
        self.assertEqual(self.account.version, 1)
        profile = self.client.post("/api/profile", {"theme": "dark"}, secure=True)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(
            [entry["name"] for entry in self.get()["saved"]], ["Quartz projects"]
        )
        other = operator("OtherWorker")
        other_client = Client()
        other_client.force_login(other)
        self.assertEqual(
            other_client.get("/api/search/library", secure=True).json()["saved"], []
        )
        self.client.force_login(self.owner)
        before = len(self.get()["saved"])
        self.post(
            {"action": "save", "name": "Other saved", "q": "Quartz"},
            client=other_client,
        )
        self.assertEqual(len(self.get()["saved"]), before)

        full = [
            {
                "category": "Customers",
                "id": str(self.customer.id),
                "name": "Quartz",
                "context": "",
                "status": "Client",
                "url": f"/customers/{self.customer.id}",
                "bookmarkedAt": datetime.now().isoformat(),
            }
            for _ in range(50)
        ]
        Account.objects.filter(pk=self.account.pk).update(
            search={"saved": [], "recent": [], "bookmarks": full}
        )
        self.post(
            {"action": "bookmark", "category": "Projects", "id": str(self.project.id)},
            409,
        )

    def test_stale_bookmarks_archive_and_merge(self):
        self.post(
            {"action": "bookmark", "category": "Documents", "id": str(self.document.id)}
        )
        self.post(
            {"action": "bookmark", "category": "Projects", "id": str(self.project.id)}
        )
        self.post(
            {"action": "bookmark", "category": "Customers", "id": str(self.customer.id)}
        )
        self.post(
            {"action": "recent", "category": "Customers", "id": str(self.customer.id)}
        )
        self.document.state = "trash"
        self.document.save(update_fields=["state"])
        self.project.archived = True
        self.project.save(update_fields=["archived"])
        Merge.objects.create(
            source=self.customer,
            target=self.other,
            actor=self.owner,
            reason="Synthetic duplicate",
            snapshot={},
        )
        data = self.get()
        by_category = {entry["category"]: entry for entry in data["bookmarks"]}
        stale = by_category["Documents"]
        self.assertFalse(stale["available"])
        self.assertEqual(stale["url"], "")
        self.assertEqual(stale["status"], "Unavailable")
        self.assertIn("no longer available", stale["reason"])
        archived = by_category["Projects"]
        self.assertTrue(archived["available"])
        self.assertIn("Archived", archived["status"])
        merged = by_category["Customers"]
        self.assertTrue(merged["available"])
        self.assertEqual(merged["id"], str(self.other.id))
        self.assertEqual(merged["name"], "Quartz Survivor")
        self.assertEqual(data["recent"][0]["id"], str(self.other.id))
        self.assertEqual(
            self.post(
                {
                    "action": "unbookmark",
                    "category": "Documents",
                    "id": str(self.document.id),
                }
            )["bookmarks"][1]["category"],
            "Projects",
        )
        cleared = self.post(
            {"action": "unbookmark", "category": "Customers", "id": str(self.other.id)}
        )
        self.assertTrue(
            all(entry["category"] != "Customers" for entry in cleared["bookmarks"])
        )
        self.assertEqual(self.post({"action": "clear_recent"})["recent"], [])

        self.project.archived = False
        self.project.save(update_fields=["archived"])
        self.project.customer = self.other
        self.project.save(update_fields=["customer"])
        self.assertEqual(
            self.client.post(
                "/api/search",
                {
                    "q": "Quartz",
                    "category": "Projects",
                    "customer": str(self.customer.id),
                },
                content_type="application/json",
                secure=True,
            ).json()[0]["items"][0]["id"],
            str(self.project.id),
        )


class SearchPermissionsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner")
        self.admin = Client()
        self.admin.force_login(self.owner)
        self.worker = operator("SearchWorker")
        self.worker_client = Client()
        self.worker_client.force_login(self.worker)

    def test_revoked_access_and_suggest_exclusions(self):
        active = Customer.objects.create(
            name="Quartz Allowed", kind="Business", status="Client"
        )
        archived = Customer.objects.create(
            name="Quartz Archived Co", kind="Business", status="Archived"
        )
        restricted = Customer.objects.create(
            name="Quartz Restricted Co", kind="Business", status="Do Not Engage"
        )
        merged = Customer.objects.create(
            name="Quartz Merged Co", kind="Business", status="Client"
        )
        Merge.objects.create(
            source=merged,
            target=active,
            actor=self.owner,
            reason="Synthetic duplicate",
            snapshot={},
        )
        for customer, maker in (
            (active, "MakerActive"),
            (archived, "MakerArchived"),
            (restricted, "MakerRestricted"),
            (merged, "MakerMerged"),
        ):
            Asset.objects.create(
                customer=customer, name=f"Quartz {maker}", manufacturer=maker
            )
        suggest = self.worker_client.post(
            "/api/suggest",
            {"field": "manufacturer", "q": "Maker"},
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(suggest.status_code, 200)
        self.assertEqual(suggest.json(), ["MakerActive"])
        self.assertEqual(
            self.worker_client.post(
                "/api/search",
                {"q": "Quartz"},
                content_type="application/json",
                secure=True,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.worker_client.get("/api/search/library", secure=True).status_code, 200
        )
        account = Account.objects.get(user=self.worker)
        revoked = self.admin.post(
            "/api/admin/manage",
            {
                "action": "revoke",
                "id": str(account.id),
                "version": account.version,
                "confirm": "yes",
            },
            secure=True,
        )
        self.assertEqual(revoked.status_code, 200)
        for path in ("/api/search/library",):
            self.assertEqual(self.worker_client.get(path, secure=True).status_code, 403)
        for path, body in (
            ("/api/search", {"q": "Quartz"}),
            ("/api/suggest", {"field": "manufacturer", "q": "Maker"}),
            ("/api/search/library", {"action": "save", "name": "No", "q": "Quartz"}),
        ):
            response = self.worker_client.post(
                path, body, content_type="application/json", secure=True
            )
            self.assertEqual(response.status_code, 403, path)
