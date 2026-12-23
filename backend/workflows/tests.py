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
        with patch("workflows.api.now", return_value=now().replace(microsecond=999)):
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

    def test_delayed_restart_and_immutable_history(self):
        from django.core.management import call_command
        from django.db import DatabaseError, transaction
        from .models import Recipe
        cfg = spec(outcome("A"), outcome("B", deps=["A"], unit="Hours", amount=72))
        self.call("save", spec=cfg, version=0)
        with transaction.atomic():
            e.enqueue(self.p, self.actor, "Work requested", "Manual attestation",
                      str(uuid4()), now()-timedelta(days=3), {})
        call_command("process_workflows")
        a = Task.objects.get(config__title="A")
        self.call("edit", id=str(a.id), version=1, deadline=None, state="On hold")
        call_command("process_workflows")
        b = Task.objects.get(config__title="B")
        self.assertIsNone(b.deadline)
        self.assertEqual(b.state, "Pending prerequisites")
        self.assertEqual(Task.objects.count(), 2)
        for model in (Recipe, Log):
            with self.assertRaises(DatabaseError), transaction.atomic():
                model.objects.update(created=now())
        verify()

    def test_active_work_summary(self):
        from .models import Signal
        cfg = spec(outcome("Late", unit="Hours", amount=1, anchor="Event"),
                   outcome("Future", unit="Hours", amount=120, anchor="Event"))
        recipe = self.call("save", spec=cfg, version=0)
        self.call("record", event="Work requested", domain=False, hosting=False,
                  key=str(uuid4()), occurred=(now()-timedelta(days=2)).isoformat())
        self.call("add", spec=spec(outcome("manual_hold", title="Manual hold", unit="Hours", amount=24)), key=str(uuid4()))
        manual = Task.objects.get(config__title="Manual hold")
        self.call("edit", id=str(manual.id), version=1, state="On hold")
        self.call("add", spec=spec(outcome("auto_hold", title="Automatic hold", unit="Hours", amount=24)), key=str(uuid4()))
        automatic = Task.objects.get(config__title="Automatic hold")
        Task.objects.filter(pk=automatic.pk).update(state="On hold")
        e.log(self.actor, "workflow.evidence_hold", automatic.pk, self.p, "Evidence changed",
              after={"version": automatic.version})
        Signal.objects.create(project=self.p, actor=self.actor, name="Work requested",
            origin="Manual attestation", token=str(uuid4()), occurred=now(), context={},
            chain=[], recipes=[], failures=2)
        response = self.client.post("/api/workflows", {"action": "active"}, secure=True,
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200, getattr(response, "data", None))
        data = response.json()
        self.assertIn("Late", [x["title"] for x in data["lanes"]["overdue"]])
        self.assertIn("Future", [x["title"] for x in data["lanes"]["upcoming"]])
        holds = {x["title"]: x["hold"] for x in data["lanes"]["hold"]}
        self.assertEqual(holds["Manual hold"]["kind"], "manual")
        self.assertEqual(holds["Automatic hold"]["kind"], "automatic")
        self.assertEqual(holds["Automatic hold"]["reason"], "Evidence changed")
        self.assertEqual(data["failed"][0]["name"], "Work requested")
        self.assertEqual(data["workflows"][recipe["series"]]["active"], 2)
        self.assertEqual(data["workflows"][recipe["series"]]["projects"], 1)
        self.c.status = "Do Not Engage"
        self.c.save()
        response = self.client.post("/api/workflows", {"action": "active"}, secure=True,
                                    content_type="application/json")
        self.assertEqual(response.json()["summary"],
                         {"overdue": 0, "ready": 0, "waiting": 0, "hold": 0, "upcoming": 0, "failed": 0})
        verify()

    def test_directory_and_invalid_network(self):
        def post(**data):
            return self.client.post("/api/projects", data, secure=True, content_type="application/json")
        self.assertFalse(post(action="websites").json()["exists"])
        result = post(action="list", q="absent").json()
        self.assertTrue(result["exists"])
        self.assertEqual(result["count"], 0)
        for row in ({"vlan":"4095"}, {"subnet":"192.0.2.1/24"}):
            response = post(action="create", customer=str(self.c.id), kind="Infrastructure",
                            name="Invalid", status="Planning", network=[row])
            self.assertEqual(response.status_code, 400)
