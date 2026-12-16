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

    def test_permanent_identity(self):
        old = self.get()
        self.assertRegex(old["number"], r"^CUS-\d{6,}$")
        for status in RELATIONSHIPS:
            row = self.change({"status":status})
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
