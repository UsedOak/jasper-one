from django.contrib.auth.models import User
from django.test import TestCase
from django.utils.timezone import now
from core.test_accounts import operator
from .models import Customer, Activity, Contact, Person, Guidance, Location


class CustomerHistory(TestCase):
    def setUp(self):
        self.c=Customer.objects.create(name="North",status="Client",kind="Business",notes="Legacy")
        self.other=Customer.objects.create(name="West",status="Client",kind="Business")
        self.owner=User.objects.create_superuser("owner")
        self.client.force_login(self.owner)
        self.base=f"/api/customers/{self.c.pk}/"
        self.timeline=self.base+"timeline"
        self.notes=self.base+"knowledge"

    def test_cursor(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from unittest.mock import patch
        with patch("django.utils.timezone.now",return_value=now()):
            for i in range(1,102):
                Activity.objects.create(customer=self.c,actor=self.owner,version=i,subject=self.c.pk,action="Update")
        def page(data):
            with CaptureQueriesContext(connection) as sql:
                res=self.client.get(self.timeline,data,secure=True)
            self.assertLess(len(sql),36)
            self.assertEqual(res.status_code,200)
            return res.json()
        res=page({})
        seen=[x["id"] for x in res["items"]]
        token=res["after"]
        Activity.objects.create(customer=self.c,actor=self.owner,version=102,subject=self.c.pk,action="Later")
        while res["after"]:
            res=page(dict(after=res["after"]))
            seen.extend(x["id"] for x in res["items"])
        self.assertEqual(len(set(seen)),101)
        self.assertEqual(seen,sorted(seen,reverse=True))
        self.assertEqual(self.client.get(self.timeline,dict(after=token,kind="Mail"),secure=True).status_code,400)
        self.client.force_login(operator("power"))
        self.assertEqual(self.client.get(self.timeline,dict(after=token),secure=True).status_code,400)
        self.assertNotIn(b"Expense",self.client.get(self.timeline,secure=True).content)

    def test_guidance(self):
        p=Person.objects.create(name="Casey")
        link=Contact.objects.create(customer=self.c,person=p,duties=["media"])
        location=Location.objects.create(customer=self.other,name="Other")
        def save(data):
            return self.client.post(self.notes,data,content_type="application/json",secure=True)
        data=dict(operation="create",version=1,category="General reference",body="Ask for originals",
                  duties=["media"],person=str(p.pk),location=None,site=None)
        self.assertEqual(save(dict(data,location=str(location.pk))).status_code,404)
        self.assertEqual(save(dict(data,pinned=True)).status_code,400)
        res=save(data).json()
        self.assertFalse(Guidance.objects.get().pinned)
        self.assertEqual(save(data).status_code,409)
        self.assertEqual(save(dict(res,operation="pin")).status_code,200)
        link.archived=True
        link.save()
        response=self.client.get(self.notes,secure=True).json()
        self.assertEqual(response["items"][0]["person"],str(p.pk))
        self.assertTrue(response["items"][0]["pinned"])
        self.assertEqual(response["total"],1)
        self.assertEqual(self.client.get(self.notes,dict(note=res["note"]),secure=True).json()["total"],2)
        self.assertEqual(self.client.get(self.timeline,dict(contact=str(link.pk)),secure=True).json()["items"][0]["action"],"Guidance pinned")
        self.c.refresh_from_db()
        self.assertEqual(self.c.notes,"Legacy")
        self.assertNotIn(b"originals",self.client.get(self.timeline,secure=True).content)
        replacement=Contact.objects.create(customer=self.c,person=Person.objects.create(name="Lee"),duties=["media"])
        edit=dict(data,operation="edit",version=self.c.version,note=res["note"],revision=2,
                  person=str(replacement.person_id))
        updated=save(edit)
        self.assertEqual(updated.status_code,200)
        unpin=save(dict(updated.json(),operation="unpin"))
        self.assertEqual(unpin.status_code,200)
        self.assertEqual(self.client.get(self.notes,dict(preview=1),secure=True).json()["items"],[])
        for subject,expected in [(link,["Guidance pinned","Guidance added"]),
                                 (replacement,["Guidance unpinned","Guidance edited"])]:
            events=self.client.get(self.timeline,dict(contact=subject.pk),secure=True).json()["items"]
            self.assertEqual([e["action"] for e in events],expected)
            self.assertTrue(all(e["url"].endswith(res["note"]) for e in events))
