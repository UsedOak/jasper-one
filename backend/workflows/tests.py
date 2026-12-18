from uuid import uuid4
from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils.timezone import now
from customers.models import Customer
from foundation.ledger import verify
from projects.models import Project
from . import engine as e
from .models import Signal,Task,Log
from .test_rules import outcome,spec


class Workflow(TestCase):
    def setUp(self):
        self.actor=User.objects.create_superuser("operator")
        self.client.force_login(self.actor)
        self.c=Customer.objects.create(name="Fixture",kind="Business",status="Prospect")
        self.p=Project.objects.create(customer=self.c,name="Fixture",kind="Infrastructure",details={})

    def call(self,action,code=200,**data):
        body=dict(project=str(self.p.id),reason="Fixture",confirmed=True,action=action,**data)
        res=self.client.post("/api/workflows",body,secure=True,content_type="application/json")
        self.assertEqual(res.status_code,code,getattr(res,"data",None))
        return res.json()

    def test_delivery_and_review(self):
        cfg=spec(outcome("A"),outcome("B",deps=["A"],unit="Hours",anchor="Prerequisite",base="A"),outcome("C",unit="Hours",amount=72,anchor="Event"))
        self.call("simulate",spec=cfg,version=0)
        self.assertFalse(Log.objects.exists())
        recipe=self.call("save",spec=cfg,version=0)
        self.call("save",spec=spec(outcome("Review"),trigger="Action completed"),version=0)
        occurred=now()-timedelta(days=2)
        args=dict(event="Work requested",domain=False,hosting=False,key=str(uuid4()),occurred=occurred.isoformat())
        for i in range(2):self.call("record",**args)
        self.assertEqual(Task.objects.count(),3)
        a,b,c=[Task.objects.get(config__title=k) for k in "ABC"]
        self.assertEqual(b.state,"Pending prerequisites")
        self.assertEqual(c.deadline,occurred+timedelta(hours=72))
        self.call("edit",400,id=str(b.id),version=1,state="Completed")
        self.call("edit",id=str(a.id),version=1,state="Completed")
        a.refresh_from_db();b.refresh_from_db()
        self.assertEqual(b.deadline,a.completed+timedelta(hours=1))
        self.assertTrue(Task.objects.filter(config__title="Review").exists())
        self.call("edit",id=str(c.id),version=1,priority="Critical",deadline=None)
        self.call("edit",409,id=str(c.id),version=1,state="Waiting")
        self.assertTrue(e.overview()["urgent"])
        c.refresh_from_db()
        self.assertEqual(c.original,occurred+timedelta(hours=72))
        cfg["rows"].append(outcome("D"))
        self.call("save",spec=cfg,version=1,series=recipe["series"])
        self.assertEqual(Task.objects.count(),4)
        kwargs=dict(signal=str(c.signal_id),series=recipe["series"])
        review=self.call("review",**kwargs)
        self.call("apply",token=review["token"],**kwargs)
        self.assertEqual(Task.objects.count(),5)
        self.assertEqual(Task.objects.get(pk=a.pk).recipe.version,1)
        verify()

    def test_recovery_and_verification(self):
        self.call("save",spec=spec(outcome("Guard",criteria="Deposit verified")),version=0)
        with patch.object(e,"generate",side_effect=ValueError):
            self.call("record",event="Work requested",domain=False,hosting=False,key=str(uuid4()))
        self.assertEqual(Signal.objects.get().failures,1)
        Signal.objects.update(retry=now())
        e.drain();e.drain()
        t=Task.objects.get()
        self.call("edit",400,id=str(t.id),state="Completed",version=1)
        self.call("record",400,event="Deposit verified",key=str(uuid4()),domain=False,hosting=False)
        envelope=e.VerifiedEvent("Inkvoice","synthetic-receipt","Deposit verified",now())
        for i in range(2):
            e.ingest_verified(self.p,self.actor,envelope,{})
            e.drain()
        t.refresh_from_db()
        self.assertEqual(t.completed,envelope.occurred)
        self.c.status="Do Not Engage";self.c.save()
        self.call("add",403)
        verify()

    def test_project_launch(self):
        self.call("save",version=0,spec=spec(outcome("Send",type="Event",title="Preview ready"),trigger="project.created"))
        self.call("save",version=0,spec=spec(outcome("Check"),trigger="Preview ready"))
        data=dict(action="create",customer=str(self.c.id),kind="Infrastructure",name="Lab",status="Planning",
            wires=[dict(sourceLabel="Switch",sourcePort="01",destinationLabel="Gateway",destinationPort="LAN")])
        r=self.client.post("/api/projects",data,secure=True,content_type="application/json")
        self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(r.json()["wires"][0]["sourcePort"],"01")
        e.drain()
        self.assertEqual(Task.objects.get(config__title="Check").state,"Ready")
        verify()
