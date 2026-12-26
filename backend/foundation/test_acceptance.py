from django.test import TestCase
from django.contrib.auth.models import User
from customers.models import Customer, Location, Opportunity, Contact, Person
from equipment.models import Asset, Event, Label
from files.models import Node
from foundation.search import results
from foundation.ledger import verify
from foundation.models import Audit, Business


class Acceptance(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner")
        self.client.force_login(self.owner)
        self.ref = Customer.objects.create(
            name="Oakwood", kind="Business", status="Client"
        )
        self.c = Customer.objects.create(
            name="Garden",
            kind="Business",
            status="Prospect",
            industry="Bakery",
            tags="Local, Landscaping",
            source="Museum event",
            acquisition="Existing customer referral",
            referrer=self.ref,
            phone="(352) 555-1234",
            notes="DontSurfaceZZ",
        )
        self.asset = Asset.objects.create(
            name="Access",
            customer=self.c,
            manufacturer="Motorola",
            model="Wave",
            firmware="HF2026",
            placement="Cabinet 33",
            specifications="Old inventory",
            notes="DontSurfaceZZ",
        )

    def post(self, path, data, code=200):
        r = self.client.post(
            "/api/" + path, data, secure=True, content_type="application/json"
        )
        self.assertEqual(r.status_code, code, r.content[:200])
        return r.json()

    def test_discovery(self):
        Contact.objects.create(
            customer=self.c,
            person=Person.objects.create(name="Alex", email="sample@example.test"),
            role="Supervisor",
        )
        Location.objects.create(
            customer=self.c,
            name="Shop",
            address="North Plaza",
            city="Frost",
            postal="99440",
        )
        Opportunity.objects.create(
            customer=self.c, name="Site", stage="Quote Sent", next_step="Arrange review"
        )
        Node.objects.create(name="Spring.pdf", form=True, category="Onboarding")
        Label.objects.create(
            asset=self.asset, purpose="Lobby", payload="unique-test-code"
        )
        for category, qs in {
            "Customers": ["Bakery", "Landscaping", "Museum", "Oakwood", "3525551234"],
            "Locations": ["99440", "North Plaza", "Garden"],
            "Contacts": ["sample@example.test", "Supervisor", "Garden"],
            "Opportunities": ["Quote Sent", "Arrange review", "Garden"],
            "Equipment": ["HF2026", "Cabinet 33", "Motorola"],
            "Forms": ["Onboarding"],
            "QR": ["unique-test-code", "Access"],
        }.items():
            for q in qs:
                rows = results(q, category)
                self.assertTrue(rows, (category, q))
                self.assertTrue(rows[0]["items"][0]["why"])
        self.assertEqual(results("DontSurfaceZZ"), [])
        self.assertEqual(
            results("Bakery", "Customers")[0]["items"][0]["why"], "Industry: Bakery"
        )
        self.assertEqual(self.post("customers/search", {"q": "Oakwood"})["count"], 2)
        self.assertEqual(self.post("customers/search", {"q": "3525551234"})["count"], 1)

    def test_all_pages(self):
        for i in range(27):
            Customer.objects.create(name=f"Market {i}", kind="Business", status="Lead")
        seen = set()
        for start in (0, 8, 16, 24):
            group = self.post(
                "search", {"q": "Market", "offset": start, "category": "Customers"}
            )[0]
            seen.update(r["id"] for r in group["items"])
            self.assertEqual(group["more"], start < 24)
        self.assertEqual(len(seen), 27)
        self.post("search", {"q": "x", "category": "vault"}, 400)
        self.post("search", {"q": "x", "offset": -1}, 400)

    def test_facets(self):
        Opportunity.objects.bulk_create(
            [
                Opportunity(customer=self.c, name=f"Project {i}", stage="Consultation")
                for i in range(27)
            ]
        )
        Opportunity.objects.create(customer=self.c, name="Proposal", stage="Quote Sent")
        Opportunity.objects.create(
            customer=self.c, name="Inactive", stage="Consultation", archived=True
        )
        archived = Customer.objects.create(
            name="Past",
            kind="Business",
            status="Archived",
            industry="Bakery",
            tags="Local",
            acquisition=self.c.acquisition,
        )
        Opportunity.objects.create(customer=archived, name="Past", stage="Consultation")
        filters = "?industry=bakery&tag=local&acquisition=Existing%20customer%20referral&stage=Consultation"
        for pipeline, n in [("", 1), ("&view=pipeline", 27)]:
            data = self.post("customers/search" + filters + pipeline, {"q": ""})
            self.assertEqual(data["relationships"][""], n)
            self.assertEqual(data["relationships"]["Archived"], 1)
            self.assertEqual(data["relationships"]["Do Not Engage"], 0)
            self.assertEqual(data["phases"]["Consultation"], n)
            self.assertEqual(data["phases"][""], 1 if n == 1 else 28)
            self.assertEqual(data["count"], n)
            self.assertEqual(
                self.post(
                    "customers/search" + filters + pipeline + "&status=Archived", {}
                )["count"],
                1,
            )
        self.assertEqual(
            self.post("customers/search?view=pipeline", {"q": "Proposal"})["count"], 1
        )
        self.assertEqual(self.post("customers/search?tag=Loc", {})["count"], 0)

    def test_acquisition(self):
        path = "/api/customers/" + str(self.c.pk)
        for ref, expected in [(self.c.pk, 400), (None, 200)]:
            r = self.client.patch(
                path,
                {"version": 1, "data": {"referrer": ref}},
                secure=True,
                content_type="application/json",
            )
            self.assertEqual(r.status_code, expected)
        self.c.refresh_from_db()
        self.assertIsNone(self.c.referrer_id)
        self.assertEqual(self.c.source, "Museum event")
        self.assertEqual(verify()[0], 1)

    def test_suggestions(self):
        Asset.objects.create(
            customer=self.c, name="Other", manufacturer="MOTOROLA", model="Woo"
        )
        Asset.objects.create(
            customer=self.c, name="Bridge", manufacturer="Other", model="Wrong"
        )
        self.ref.status = "Do Not Engage"
        self.ref.save()
        Asset.objects.create(
            customer=self.ref, name="Secret", manufacturer="MustExclude"
        )
        self.assertEqual(
            len(self.post("suggest", dict(field="manufacturer", q="m"))), 1
        )
        self.assertEqual(
            set(self.post("suggest", dict(field="model", q="w", maker="motorola"))),
            {"Wave", "Woo"},
        )
        self.assertEqual(
            self.post("suggest", dict(field="tags", q="land")), ["Landscaping"]
        )
        for key in ["serial", "mac", "notes", "referrer", "placement"]:
            self.post("suggest", dict(field=key, q="x"), 400)
        self.client.force_login(User.objects.create_user("other"))
        self.post("suggest", dict(field="industry", q="b"), 403)

    def test_inventory(self):
        a = self.asset

        def edit(code=200, **updates):
            a.refresh_from_db()
            self.post(
                "equipment",
                dict(
                    action="edit",
                    id=a.pk,
                    customer=self.c.pk,
                    name=a.name,
                    version=a.version,
                    **updates,
                ),
                code,
            )

        items = [
            dict(kind="Storage", manufacturer="Garden", model="Triton", capacityGB=512),
            dict(kind="Storage", type="NVMe"),
        ]
        for val in [0, -1, 1.5, True, "4", 999999999]:
            edit(
                400, category="Server", inventory=[dict(kind="Processor", quantity=val)]
            )
        edit(400, category="Server",inventory=[dict(kind="Memory",capacityGB=8,moduleGB=8)])
        items.extend([dict(kind="Memory",capacityGB=16,modules=2),dict(kind="Memory",moduleTB=1,modules=2),dict(kind="Storage",capacityTB=4)])
        edit(400, placement="Room 203", reason=42)
        edit(
            placement="Room 203",
            category="Server",
            inventory=items,
            reason="",
        )
        self.assertEqual(
            Event.objects.get().reason, "Action performed by Administrator"
        )
        self.assertEqual(
            Event.objects.get().changes["placement"], ["Cabinet 33", "Room 203"]
        )
        self.assertTrue(results("Triton", "Equipment"))
        self.assertEqual(
            self.post(
                "suggest",
                dict(field="model", component="Storage", maker="Garden", q="Tr"),
            ),
            ["Triton"],
        )
        edit(400, category="General equipment", inventory=[])
        edit(category="General equipment")
        a.refresh_from_db()
        self.assertEqual(a.inventory, items)
        self.assertEqual(a.specifications, "Old inventory")
        edit(category="Server", inventory=items[1:])
        self.assertEqual(Event.objects.latest("created").changes["inventory"][0], items)
        self.assertEqual(
            Business.objects.earliest("position").action, "equipment.relocated"
        )
        self.assertNotIn("Triton", str(list(Audit.objects.values("metadata"))))
        verify()

    def test_business_overview_and_facets(self):
        from datetime import timedelta
        from foundation.overview import dashboard
        today = dashboard()["today"]
        self.c.industry = "  Local   Bakery "
        self.c.save()
        for n,stage in enumerate(["Consultation","Accepted","Converted","Lost","Deferred","New Inquiry"]):
            Opportunity.objects.create(customer=self.c,stage=stage,name=str(n),value="12.34",follow_up=today+timedelta(days=n-1))
        other=Customer.objects.create(name="Maple",kind="Business",status="Client",industry="local bakery")
        Opportunity.objects.create(customer=other,stage="New Inquiry",name="Unknown")
        Opportunity.objects.create(customer=other,stage="New Inquiry",name="Old",archived=True,value=100)
        sales=dashboard()["sales"]
        self.assertEqual((sales["count"],sales["estimated"],sales["value"],sales["due"]),(4,3,"37.02",2))
        self.assertEqual([a["name"] for a in sales["upcoming"]],["4","5"])
        for query,n in [("",2),("?view=pipeline",7)]:
            d=self.post("customers/search"+query,{"industry":"LOCAL  bakery"})
            self.assertEqual(d["sourceCounts"][""],n)
            self.assertEqual(d["sourceCounts"]["Unrecorded"],1)
            self.assertEqual(len(d["industries"]),1)
            self.assertEqual(d["industries"][0]["count"],n)
            self.assertEqual(d["count"],n)
        d=self.post("customers/search?unclassified=1",{})
        self.assertEqual(d["count"],1)
        self.assertEqual(d["industryTotal"],3)
        self.assertEqual(d["unclassified"],1)
        self.assertEqual(d["sourceCounts"]["Other"],0)

    def test_warranty_facets(self):
        from equipment.models import Warranty
        from datetime import timedelta
        from foundation.overview import dashboard
        today=dashboard()["today"]
        for kind,offset in [("Manufacturer",1),("Workmanship",-1)]:
            Warranty.objects.create(asset=self.asset,kind=kind,expires=today+timedelta(days=offset))
        for key in ["Expiring","Expired"]:
            result=self.post("equipment",dict(action="list",coverage=key))
            self.assertEqual(result["count"],1)
            self.assertEqual(result["coverageCounts"],{"":1,"Expiring":1,"Expired":1})
