from core.test_accounts import operator
import uuid
from django.contrib.auth.models import User
from django.db import DatabaseError, transaction
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from .models import Customer, Activity, Person, STAGES, RELATIONSHIPS


@override_settings(ALLOWED_HOSTS=["testserver"])
class WorkspaceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_superuser("operator")
        self.client.force_login(self.owner)
        self.base = "/api/customers"
        self.profile = {"name":"Fictional Company", "status":"Lead", "kind":"Business"}
        self.url = self.create(self.profile)

    def create(self, data, **extra):
        response = self.client.post(self.base, {"data": data, **extra}, format="json", secure=True)
        self.assertEqual(response.status_code, 201, response.content)
        return self.base + "/" + response.json()["id"]

    def get(self, url=None):
        result = self.client.get(url or self.url, secure=True)
        self.assertEqual(result.status_code, 200, result.content)
        return result.json()

    def change(self, data, suffix="", code=200, root=None, **extra):
        root = root or self.url
        method = self.client.post if suffix.count("/") == 1 else self.client.patch
        payload = {"data":data, "version":self.get(root)["version"], **extra}
        result = method(root + suffix, payload, format="json", secure=True)
        self.assertEqual(result.status_code, code, result.content)
        return result.json()

    def test_responsibilities_are_relationship_local(self):
        office = self.change({"name":"HQ","address":"1 Test Way"}, "/locations")["locations"][0]["id"]
        data = dict(person={"name":"Sam"}, role="General Manager", responsibilities=["billing","media","other"],
                    other=" Design ", locations=[office], affiliation="external", provider="Studio")
        row = self.change(data,"/contacts")["contacts"][0]
        self.assertTrue(row["billing"])
        self.assertEqual(row["other"],"Design")
        peer = self.create({**self.profile, "name":"Second"})
        link = {"link":row["person"]["id"],"responsibilities":["it"]}
        self.change(dict(link,locations=[office]),"/contacts",400,root=peer)
        self.change(link,"/contacts",root=peer)
        suffix="/contacts/"+row["id"]
        for invalid in ({"responsibilities":["other"],"other":" "},{"responsibilities":["web"],"other":"x"},
                        {"responsibilities":["it","it"]},{"responsibilities":["missing"]},
                        {"billing":True,"responsibilities":[]}):
            self.change(invalid,suffix,400)
        row=self.change({"billing":False},suffix)["contacts"][0]
        self.assertEqual(row["responsibilities"],["media","other"])
        row=self.change({"responsibilities":["media"]},suffix)["contacts"][0]
        self.assertEqual((row["other"],row["role"]),("","General Manager"))
        self.assertEqual(self.get(peer)["contacts"][0]["responsibilities"],["it"])

    def test_permanent_identity(self):
        old = self.get()
        self.assertRegex(old["number"], r"^CUS-\d{6,}$")
        for status in RELATIONSHIPS:
            row = self.change({"status":status}, reason="Manual review")
            self.assertEqual(row["number"], old["number"])
            self.assertEqual(row["id"], old["id"])
        self.assertEqual(row["activity"][0]["changes"]["status"], ["Archived","Do Not Engage"])
        self.change({"number":"CUS-000020"}, code=400)
        self.change({"id":str(uuid.uuid4())}, code=400)
        with self.assertRaises(DatabaseError), transaction.atomic():
            Customer.objects.update(serial=800)
        other = self.get(self.create(dict(self.profile, name="Other")))
        self.assertNotEqual(old["number"], other["number"])
        self.assertEqual(self.get(self.base+"?q="+old["number"])["count"], 1)

    def test_no_inferred_transition(self):
        record = self.change({"name":"Website", "stage":"New Inquiry"}, "/opportunities")
        path = "/opportunities/" + record["opportunities"][0]["id"]
        for stage in STAGES:
            self.assertEqual(self.change({"stage":stage},path)["status"], "Lead")
        self.change({"value":"-5"}, path, 400)
        self.change({"stage":"Paid"}, path, 400)
        self.assertEqual(self.get(self.base+"?stage=Deferred")["count"], 1)
        pipeline = self.get(self.base+"?view=pipeline&stage=Deferred")
        self.assertEqual(pipeline["pipeline"][0]["name"], "Website")
        self.assertEqual(pipeline["pipeline"][0]["status"], "Lead")
        self.change({"archived":True}, path)
        self.assertEqual(self.get(self.base+"?view=pipeline")["count"], 0)
        self.assertEqual(self.get(self.base+"?stage=Deferred")["count"], 0)

    def test_links_and_stale_writes(self):
        other = self.create(dict(self.profile, name="Other"))
        for key, data in [("locations", {"name":"Shop","address":"100 Fiction Lane"}),
                          ("contacts", {"person":{"name":"Alex"}}),
                          ("opportunities", {"name":"Wi-Fi","stage":"Accepted"})]:
            result = self.change(data, "/"+key)
            path = "/"+key+"/"+result[key][0]["id"]
            self.change({"archived":True}, path, 404, root=other)
            self.change({"customer":other.split("/")[-1]}, path, 400)
            self.change({"archived":True}, path)
            self.change({"archived":False}, path)
        self.change({"name":"Stale"}, version=1, code=409)
        self.assertEqual(self.get()["name"], self.profile["name"])
        self.assertEqual(self.get(self.base+"?q=fiction%20lane")["count"], 1)

    def test_shared_contact(self):
        other = self.create(dict(self.profile, name="Other"))
        contact = self.change({"person":{"name":"Alex"}}, "/contacts")["contacts"][0]
        link = {"link":contact["person"]["id"]}
        self.change(link, "/contacts", root=other)
        self.change(link, "/contacts", root=other, code=409)
        path = "/contacts/"+contact["id"]
        self.change({"person":{"name":"Morgan"}}, path, 409)
        self.change({"person":{"name":"Morgan"}}, path, confirm_shared=True)
        self.assertEqual(self.get(other)["contacts"][0]["person"]["name"], "Morgan")
        self.assertEqual(self.get(other)["activity"][0]["action"], "Shared contact updated")
        self.assertEqual(Person.objects.count(), 1)

    def test_duplicate_review_and_redaction(self):
        data = dict(self.profile, name=self.profile["name"].upper())
        response = self.client.post(self.base, {"data":data}, format="json", secure=True)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Customer.objects.count(), 1)
        self.create(data, reason="Independent business with the same name")
        self.change({"notes":"Private internal text"})
        self.assertNotIn("Private internal text", str(self.get()["activity"]))
        self.assertEqual(Activity.objects.count(), 3)

    def test_invalid_data(self):
        self.change({"name":" "}, code=400)
        self.change({"status":"Unknown"}, code=400)
        self.change({"website":"javascript:alert(1)"}, code=400)
        self.change({"email":"broken"}, code=400)
        self.change({"person":{"name":""}}, "/contacts", 400)
        self.change({"name":"Incomplete"}, "/locations", 400)
        self.assertEqual(Activity.objects.count(), 1)

    def test_owner_only(self):
        self.client.logout()
        for staff in (False, True):
            if staff:
                self.client.force_login(User.objects.create_user("staff", is_staff=True))
            for path in [self.base, self.url, "/api/people?q=A"]:
                self.assertEqual(self.client.get(path, secure=True).status_code, 403)
            self.assertEqual(self.client.patch(self.url, {}, format="json", secure=True).status_code, 403)
        self.assertEqual(Customer.objects.count(), 1)

    def test_phones_and_tags(self):
        for phone in ("abc", "+( )-.", "123-A", "++44 123", "1+234"):
            self.change({"phone": phone}, code=400)
            self.change({"person":{"name":"Fictional person","phone":phone}}, "/contacts", 400)
        for phone in ("", "(352) 555-0142", "+44 20 7946 0958"):
            self.assertEqual(self.change({"phone":phone})["phone"], phone)
            contacts = self.change({"person":{"name":"Fictional person","phone":phone}}, "/contacts")
            self.assertEqual(contacts["contacts"][-1]["person"]["phone"], phone)
        result = self.change({"tags":" QA, QA, coastal , qa, ,Coastal, Web "})
        self.assertEqual(result["tags"], "QA, coastal, Web")
        self.assertEqual(self.get()["tags"], "QA, coastal, Web")

    def test_private_search(self):
        url = self.base + "/search?status=Lead"
        response = self.client.post(url, {"q":"Fictional"}, format="json", secure=True)
        self.assertEqual(response.json()["count"], 1)
        response = self.client.post(url, {"q":"absent"}, format="json", secure=True)
        self.assertEqual(response.json()["count"], 0)
        self.assertEqual(Activity.objects.count(), 1)
        self.client.logout()
        self.assertEqual(self.client.post(url, {"q":"Fictional"}, format="json", secure=True).status_code, 403)

    def test_required_child_identity(self):
        for group, data in [("contacts", {"person":{"email":"example@example.test"}}),
                            ("locations", {"address":"Example"}),
                            ("opportunities", {"stage":"Consultation"})]:
            self.change(data, "/"+group, 400)
        self.assertEqual(self.get()["version"], 1)

    def test_offline_website_normalization(self):
        from unittest.mock import patch
        with patch("socket.getaddrinfo", side_effect=AssertionError("No DNS")), \
             patch("socket.socket.connect", side_effect=AssertionError("No connection")):
            for text in ["example.com", "www.example.com", "example.com/services",
                         "example.com:8080/s?q=x%20y#here", "http://example.com/",
                         "HTTPS://Example.com/Mixed?x=1&x=2#Frag", "https://example.com/#top"]:
                result = self.change({"website":text})
                expected = text if "://" in text else "https://"+text
                self.assertEqual(result["website"], expected)
            self.assertEqual(self.change({"website":""})["website"], "")
            for text in ["javascript:alert(1)", "ftp://example.com", "data:text/html,test",
                         "//example.com", "https:///example.com", "example..com", "bad host.com",
                         "a@b.com", "https://a:b@example.com", "example.com:99999",
                         "example.com/%ZZ", "not-a-domain", "https://example.com\\evil"]:
                self.change({"website":text}, code=400)

    def test_archived_discovery_and_manual_restore(self):
        record = self.change({"status":"Archived"})
        self.assertEqual(self.get(self.base)["count"], 0)
        for query in ["?status=Archived", "?q=fictional", "?q="+record["number"]]:
            self.assertEqual(self.get(self.base+query)["count"], 1)
        self.assertEqual(self.get()["status"], "Archived")
        self.assertEqual(self.change({"status":"Client"})["id"], record["id"])
        self.assertEqual(self.get(self.base)["count"], 1)

    def test_restriction(self):
        existing = self.change({"name":"Already agreed","stage":"Accepted"}, "/opportunities")
        self.client.force_login(operator("Restriction reviewer"))
        self.change({"status":"Do Not Engage"}, code=400)
        self.client.force_login(self.owner)
        restricted = self.change({"status":"Do Not Engage"}, reason="Manual instruction")
        self.assertEqual(restricted["activity"][0]["reason"], "Manual instruction")
        self.change({"name":"New work","stage":"Accepted"}, "/opportunities", 403)
        self.change({"notes":"Honor existing obligation"},
                    "/opportunities/"+existing["opportunities"][0]["id"])
        self.client.force_login(operator("Restore reviewer"))
        self.change({"status":"Archived"}, code=400)
        self.client.force_login(self.owner)
        self.change({"status":"Client"}, reason="Owner review")
        self.change({"name":"New","stage":"New Inquiry"}, "/opportunities")

    def merge(self, payload, status=200):
        result = self.client.post(self.url+"/merge", payload, format="json", secure=True)
        self.assertEqual(result.status_code, status, result.content)
        return result.json()

    def test_merge_safety(self):
        from .models import Merge
        other = self.create(dict(self.profile, name="Duplicate"))
        req = {"source": self.get(other)["number"], "action":"preview", "version":1}
        preview = self.merge(req)
        self.assertFalse(Merge.objects.exists())
        self.merge(dict(req,source=self.get()["number"]),409)
        confirm = dict(req, action="confirm", confirmed=True, choices={"name":"keep"},
                       token=preview["token"], reason="Confirmed duplicate")
        self.merge(dict(confirm, confirmed=False),400)
        self.merge(dict(confirm, token="invalid"),409)
        self.merge(dict(confirm, reason=42),400)
        self.merge(dict(confirm, choices={}),400)
        self.change({"notes":"Changed after preview"}, root=other)
        self.merge(confirm,409)
        self.assertFalse(Merge.objects.exists())
        self.client.logout()
        self.merge(req,403)
        self.merge(confirm,403)

    def test_merge_history_links_and_restrictions(self):
        other = self.create(dict(self.profile, name="Duplicate", email="second@example.test",
                                 status="Do Not Engage"), reason="No engagement")
        contact = self.change({"person":{"name":"Casey"}, "role":"Manager"}, "/contacts")
        person = contact["contacts"][0]["person"]["id"]
        self.change({"link":person,"role":"Director"}, "/contacts", root=other)
        self.change({"person":{"name":"Morgan"}}, "/contacts", root=other)
        self.change({"name":"Site","address":"Demo street"}, "/locations", root=other)
        before = self.get(other)
        req = {"source":before["number"], "action":"preview", "version":contact["version"]}
        preview = self.merge(req)
        self.assertTrue(preview["restricted"])
        self.assertIn("contact-"+person, preview["conflicts"])
        self.assertEqual(preview["automatic"]["status"], "Do Not Engage")
        confirm = dict(req, action="confirm", confirmed=True, token=preview["token"],
                       choices={"name":"keep","contact-"+person:"retire"}, reason="Reviewed records")
        result = self.merge(confirm)
        self.merge(confirm,409)
        self.assertEqual(result["status"], "Do Not Engage")
        self.assertEqual(result["email"], "second@example.test")
        self.assertEqual(result["locations"][0]["id"], before["locations"][0]["id"])
        self.assertEqual(len(result["contacts"]),2)
        self.assertIn("Director",[c["role"] for c in result["contacts"]])
        self.assertEqual(result["merges"][0]["snapshot"]["retire"]["name"], "Duplicate")
        self.assertTrue({e["id"] for e in before["activity"]} <= {e["id"] for e in result["activity"]})
        self.assertEqual(self.get(other)["id"], result["id"])
        self.assertEqual(self.get(self.base+"?q="+before["number"])["items"][0]["id"],result["id"])
        self.assertEqual(self.get(self.base)["count"],1)
        self.assertEqual(Customer.objects.count(),2)
        self.change({"name":"No"}, root=other, code=409)
        self.change({"name":"No","stage":"New Inquiry"}, "/opportunities",403)

    def test_merge_rollback_and_retired_chain(self):
        from unittest.mock import patch
        from .models import Merge
        other = self.create(dict(self.profile, name="Source"))
        old = self.change({"name":"Pending", "stage":"Consultation"}, "/opportunities", root=other)
        req = {"source":old["number"], "action":"preview", "version":1}
        preview = self.merge(req)
        confirm = dict(req, action="confirm", confirmed=True, token=preview["token"],
                       choices={"name":"keep"}, reason="Confirmed same entity")
        with self.assertLogs("django.request", level="ERROR"), \
             patch("customers.merges.audit", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.merge(confirm)
        self.assertFalse(Merge.objects.exists())
        self.assertEqual(self.get(other), old)
        first = self.merge(confirm)
        self.url = self.create(dict(self.profile, name="Final"))
        req["source"] = first["number"]
        preview = self.merge(req)
        final = self.merge(dict(confirm, source=req["source"],token=preview["token"]))
        self.assertEqual(len(final["merges"]), 2)
        self.assertEqual(self.get(other)["id"], final["id"])
        self.assertEqual(self.get(self.base+"?q="+old["number"])["items"][0]["id"], final["id"])
        self.assertEqual(old["opportunities"][0]["id"], final["opportunities"][0]["id"])

    def test_dne_reason_does_not_skip_duplicate_review(self):
        data = dict(self.profile, status="Do Not Engage")
        response = self.client.post(self.base, {"data":data, "reason":"Stop outreach"}, format="json", secure=True)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Customer.objects.count(), 1)

    def test_merge_scoped_files_and_shared_contacts(self):
        from files.models import Link,LinkLocation,Node
        from .models import Customer,Location,Person,Contact
        other=self.create(dict(self.profile,name="Duplicate"))
        target,source=[Customer.objects.get(pk=url.split("/")[-1]) for url in (self.url,other)]
        node=Node.objects.create(name="Floor plan",current=1)
        person=Person.objects.create(name="Shared")
        places=[]
        for customer,key in ((target,"primary"),(source,"media")):
            link=Link.objects.create(node=node,customer=customer)
            place=Location.objects.create(customer=customer,name=key,address="Example")
            places.append(place.pk)
            contact=Contact.objects.create(customer=customer,person=person,duties=[key])
            contact.locations.add(place)
            if customer==target:
                LinkLocation.objects.create(link=link,location=place)
        from .models import Guidance
        old=Guidance.objects.create(customer=source,actor=self.owner,revision=1,category="General reference",
                                    body="Review the exhibit",duties=["media"],person=person,location=place,pinned=True)
        req=dict(source=source.number,action="preview",version=target.version)
        self.merge(req,409)
        LinkLocation.objects.create(link=link,location=place)
        preview=self.merge(req)
        confirm=dict(req,action="confirm",confirmed=True,token=preview["token"],
                     choices={"name":"keep","contact-"+str(person.id):"retire"},reason="Reviewed records")
        node.generation+=1
        node.save()
        self.merge(confirm,409)
        confirm["token"]=self.merge(req)["token"]
        self.merge(confirm)
        self.assertEqual(Link.objects.filter(node=node).count(),1)
        self.assertSetEqual(set(LinkLocation.objects.filter(link__node=node).values_list("location_id",flat=True)),set(places))
        selected=Contact.objects.get(customer=target,person=person)
        self.assertEqual(selected.duties,["media"])
        self.assertEqual(selected.locations.get().pk,places[1])
        self.assertEqual(preview["inheritedGuidance"],1)
        history=self.client.get(self.url+"/knowledge",secure=True).json()
        self.assertEqual(history["items"][0]["note"],str(old.note))
        self.assertTrue(history["items"][0]["inherited"])
        self.assertEqual(self.client.get(self.url+"/knowledge?preview=1",secure=True).json()["items"],[])
