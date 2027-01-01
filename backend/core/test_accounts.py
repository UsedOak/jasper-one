import json
import secrets
from uuid import uuid4
from django.contrib.auth.models import User
from django.db import DatabaseError, transaction
from django.test import Client, TestCase
from foundation.ledger import verify
from foundation.models import Audit
from projects.models import Project
from workflows.models import Task, Recipe
from workflows.test_rules import spec, outcome
from workflows.engine import drain
from .models import Account, Event


def operator(name="Employee", password=None):
    user = User.objects.create_user(name, password=password)
    Account.objects.create(user=user, display="Test operator")
    return user


class Accounts(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("Principal")
        self.client.force_login(self.owner)
        self.other = Client()
        self.secret = secrets.token_urlsafe(30)

    def admin(self, action, account=None, code=200, **kw):
        data = dict(action=action, **kw)
        if account:
            account.refresh_from_db()
            data.update(id=account.id, version=account.version)
            if action != "edit":
                data.update(confirm="yes")
        response = self.client.post("/api/admin/manage", data, secure=True)
        self.assertEqual(response.status_code, code, getattr(response,"data",None))
        self.assertNotIn(self.secret.encode(), response.content)
        return response.json()

    def sign(self, password, code=200):
        response = self.other.post("/api/login", dict(username="tEsTer",password=password), secure=True)
        self.assertEqual(response.status_code, code)
        return response.json()

    def test_lifecycle(self):
        data = dict(username="Tester",display="Fixture",password=self.secret)
        self.admin("create", code=400, role="Administrator", **data)
        result = self.admin("create", **data)
        a = Account.objects.get(pk=result["id"])
        self.assertFalse(a.user.is_staff)
        self.admin("create", code=400, **dict(data,username="TESTER"))
        self.sign(self.secret.swapcase(),403)
        self.assertTrue(self.sign(self.secret)["account"]["required"])
        self.assertEqual(self.other.get("/api/customers", secure=True).status_code,403)
        new = secrets.token_urlsafe(30)
        self.assertEqual(self.other.post("/api/password", dict(current=self.secret,password=new),secure=True).status_code,200)
        self.assertEqual(self.other.get("/api/customers",secure=True).status_code,200)
        second = Client()
        second.force_login(a.user)
        self.admin("revoke", a)
        for client in (self.other, second):
            self.assertEqual(client.get("/api/overview",secure=True).status_code,403)
        self.sign(new)
        self.admin("disable", a)
        self.sign(new,403)
        self.admin("reactivate", a)
        self.assertEqual(self.other.get("/api/overview",secure=True).status_code,403)
        self.sign(new)
        self.admin("require", a)
        self.assertEqual(self.other.get("/api/overview",secure=True).status_code,403)
        self.admin("reset", a, password=self.secret)
        self.sign(new,403)
        self.assertTrue(self.sign(self.secret)["account"]["required"])
        self.admin("retire", a)
        self.sign(self.secret,403)
        self.admin("reactivate", a, code=400)
        self.admin("create", code=400, **data)
        self.assertTrue(Event.objects.filter(action="login",target=a.pk).exists())
        self.assertTrue(Audit.objects.filter(subject=a.pk,actor=self.owner,action="account.retire").exists())
        verify()

    def test_personal_password_and_photo(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from io import BytesIO
        from PIL import Image
        u = operator(password=self.secret)
        self.other.force_login(u)
        clone = Client()
        clone.force_login(u)
        content = BytesIO()
        Image.new("RGB", (640, 400)).save(content, "PNG")
        image = SimpleUploadedFile("fixture.png", content.getvalue(), content_type="image/png")
        response = self.other.post("/api/profile", dict(display="Avatar", email="person@example.test",
            version=1, photo=image, theme="dark", activity="yes", landing="/equipment"), secure=True)
        self.assertEqual(response.status_code, 200)
        endpoint = "/api/photo/" + str(u.account.pk)
        self.assertEqual(Image.open(BytesIO(self.client.get(endpoint, secure=True).content)).size, (320,200))
        stale = self.other.post("/api/profile", dict(display="Older", version=1, theme="light", landing="/"), secure=True)
        self.assertEqual(stale.status_code, 409)
        current = self.other.cookies["sessionid"].value
        new = secrets.token_urlsafe(32)
        self.assertEqual(self.other.post("/api/password", dict(current=self.secret,password=new),secure=True).status_code,200)
        self.assertNotEqual(current,self.other.cookies["sessionid"].value)
        self.assertEqual(clone.get("/api/overview",secure=True).status_code,403)
        self.assertEqual(self.other.get("/api/overview",secure=True).status_code,200)
        for code in [403]*5+[429]:
            attempt=self.other.post("/api/password",dict(current=self.secret,password=new),secure=True)
            self.assertEqual(attempt.status_code,code)
        verify()

    def test_appearance_preferences(self):
        u = operator(password=self.secret)
        self.other.force_login(u)
        def read():
            return self.other.get("/api/session", secure=True).json()["account"]
        account = read()
        self.assertEqual((account["accent"],account["motion"]), ("business","expressive"))
        payload = dict(version=1, display="Operator", email="", theme="system", landing="/",
                       dashboard=json.dumps(dict(widgets=[dict(key=w["key"],visible=w["visible"])
                         for w in account["dashboard"]["widgets"]], density="compact",favorites=[])),
                       accent="teal", motion="gentle")
        standalone = {k: v for k, v in payload.items() if k != "dashboard"}
        self.assertEqual(self.other.post("/api/profile", standalone, secure=True).status_code, 400)
        for bad in (dict(accent="red"), dict(motion="fast")):
            self.assertEqual(self.other.post("/api/profile", {**payload,**bad}, secure=True).status_code,400)
        self.assertEqual(self.other.post("/api/profile",payload,secure=True).status_code,200)
        self.assertEqual(self.other.post("/api/profile",dict(theme="dark",version=1),secure=True).status_code,409)
        self.assertEqual(self.other.post("/api/profile",dict(theme="dark",version=2),secure=True).status_code,200)
        layout_only = {k: v for k, v in payload.items() if k not in {"accent", "motion"}}
        layout_only["version"] = 3
        self.assertEqual(self.other.post("/api/profile", layout_only, secure=True).status_code, 200)
        self.assertEqual((read()["accent"],read()["motion"]),("teal","gentle"))
        self.assertEqual(self.client.get("/api/session",secure=True).json()["account"]["accent"],"business")

    def test_dashboard_layout_and_landing(self):
        u = operator(password=self.secret)
        self.other.force_login(u)
        a = u.account
        session = self.other.get("/api/session", secure=True).json()["account"]
        self.assertEqual(
            [w["key"] for w in session["dashboard"]["widgets"]],
            ["actions", "opportunities", "projects", "upcoming", "relationships", "activity"],
        )
        self.assertTrue(all(w["visible"] for w in session["dashboard"]["widgets"]))
        self.assertEqual(session["dashboard"]["density"], "comfortable")
        self.assertEqual(session["dashboard"]["favorites"], [])
        self.assertEqual(
            [item["url"] for item in session["destinations"]],
            ["/", "/search", "/customers", "/opportunities", "/projects", "/service",
             "/correspondence", "/equipment", "/websites", "/vault", "/files", "/forms", "/business",
             "/business/settings", "/reports", "/notifications"],
        )
        base = dict(version=1, display="Test operator", email="", theme="light", landing="/service")
        widgets = [
            {"key": "actions", "visible": True},
            {"key": "projects", "visible": True},
            {"key": "opportunities", "visible": False},
            {"key": "upcoming", "visible": True},
            {"key": "relationships", "visible": False},
            {"key": "activity", "visible": False},
        ]
        saved = {"widgets": widgets, "density": "compact", "favorites": ["customers", "projects", "notifications"]}
        response = self.other.post(
            "/api/profile", dict(base, dashboard=json.dumps(saved)), secure=True
        )
        self.assertEqual(response.status_code, 200, getattr(response, "data", None))
        data = response.json()
        self.assertEqual(data["landing"], "/service")
        self.assertEqual(data["dashboard"]["density"], "compact")
        self.assertEqual(
            [(w["key"], w["visible"]) for w in data["dashboard"]["widgets"]],
            [(w["key"], w["visible"]) for w in widgets],
        )
        self.assertEqual(
            data["dashboard"]["favorites"],
            [
                {"key": "customers", "label": "Customers", "url": "/customers"},
                {"key": "projects", "label": "Projects", "url": "/projects"},
                {
                    "key": "notifications",
                    "label": "Notifications",
                    "url": "/notifications",
                },
            ],
        )
        self.assertFalse(data["activity"])
        a.refresh_from_db()
        self.assertEqual(a.dashboard, saved)
        self.assertFalse(a.activity)
        self.assertEqual(a.version, 2)
        stale = self.other.post("/api/profile", dict(base, dashboard=json.dumps(saved)), secure=True)
        self.assertEqual(stale.status_code, 409)
        invalid = [
            {"widgets": widgets[:-1], "density": "compact", "favorites": []},
            {"widgets": widgets + [{"key": "actions", "visible": False}], "density": "compact", "favorites": []},
            {"widgets": [{"key": "actions", "visible": False}] + widgets[1:], "density": "compact", "favorites": []},
            {"widgets": [{"key": "actions", "visible": 1}] + widgets[1:], "density": "compact", "favorites": []},
            {"widgets": widgets, "density": "tight", "favorites": []},
            {"widgets": widgets, "density": "compact", "favorites": ["unknown"]},
            {"widgets": widgets, "density": "compact", "favorites": ["customers", "customers"]},
            {"widgets": widgets, "density": "compact", "favorites": ["customers"] * 9},
            {"widgets": widgets, "density": "compact", "favorites": [], "extra": True},
            {"widgets": widgets, "density": "compact"},
        ]
        for bad in invalid:
            attempt = self.other.post(
                "/api/profile", dict(base, version=2, dashboard=json.dumps(bad)), secure=True
            )
            self.assertEqual(attempt.status_code, 400, bad)
        self.assertEqual(
            self.other.post(
                "/api/profile", dict(base, version=2, landing="/admin"), secure=True
            ).status_code,
            400,
        )
        a.refresh_from_db()
        self.assertEqual((a.landing, a.version, a.dashboard), ("/service", 2, saved))
        legacy = self.other.post(
            "/api/profile", dict(base, version=2, landing="/business/settings"), secure=True
        )
        self.assertEqual(legacy.status_code, 200)
        a.refresh_from_db()
        self.assertEqual((a.landing, a.dashboard), ("/business/settings", saved))
        notified = self.other.post(
            "/api/profile", dict(base, version=3, landing="/notifications"), secure=True
        )
        self.assertEqual(notified.status_code, 200)
        self.assertEqual(notified.json()["landing"], "/notifications")
        a.refresh_from_db()
        self.assertEqual(a.landing, "/notifications")
        self.assertTrue(Audit.objects.filter(actor=u, subject=a.pk, action="profile.updated").exists())
        self.assertFalse(
            Audit.objects.filter(source="core.event", subject=a.pk).exclude(metadata={}).exists()
        )
        verify()

    def test_guards(self):
        a = self.owner.account
        for action in ("disable","retire","reset","require","edit"):
            self.admin(action,a,code=403)
        u = operator()
        for write in (lambda:User.objects.create_superuser("another"),
                      lambda:User.objects.filter(pk=u.pk).update(is_superuser=True,is_staff=True),
                      lambda:User.objects.filter(pk=self.owner.pk).update(is_active=False),
                      lambda:Account.objects.filter(pk=a.pk).delete(),
                      lambda:User.objects.filter(pk=u.pk).update(username="Replacement")):
            with self.assertRaises(DatabaseError), transaction.atomic():
                write()
        self.other.force_login(u)
        for path in ("/admin","/system","/api/admin/accounts","/api/admin/history/"+str(a.id),"/api/photo/"+str(a.id)):
            self.assertEqual(self.other.get(path,secure=True).status_code,403)
        self.assertEqual(self.other.post("/api/admin/manage",{"action":"create"},secure=True).status_code,403)
        self.assertEqual(self.other.post("/api/profile",{"theme":"dark","is_superuser":"yes"},secure=True).status_code,400)
        view=self.other.get("/api/overview",secure=True).json()
        self.assertFalse(set(view)&{"database","build","version","mode","free","events","bytes"})
        self.assertFalse(any(row["action"].startswith("admin.") for row in view["recent"]))
        self.assertTrue(Event.objects.filter(action="admin.denied",actor=u.pk).exists())
        response=self.post(self.other,"search",q="Principal")
        self.assertNotIn(b"Principal",response.content)
        self.assertEqual(self.other.post("/api/profile",dict(theme="dark",landing="/projects",version=1,display="Example"),secure=True).status_code,200)
        a.refresh_from_db()
        self.assertEqual((a.activity,a.theme,a.landing),(True,"system","/"))
        self.assertNotIn(b"password",self.client.get("/api/admin/accounts",secure=True).content)
        verify()

    def post(self, client, path, code=200, **data):
        response=client.post("/api/"+path,data,content_type="application/json",secure=True)
        self.assertEqual(response.status_code,code,getattr(response,"data",None))
        return response

    def test_shared_business(self):
        u=operator()
        self.other.force_login(u)
        c=self.post(self.other,"customers",201,data=dict(name="Synthetic",kind="Business",status="Prospect")).json()
        self.assertTrue(self.other.get("/api/customers/"+c["id"],secure=True).json()["activity"])
        self.post(self.other,"equipment",action="list")
        args=dict(name="Test",kind="Infrastructure",customer=c["id"],status="Planning")
        p=self.post(self.other,"projects",action="create",**args).json()
        edit=dict(action="edit",milestones=[],network=[],checklist=[],id=p["id"],version=p["version"],**args)
        self.post(self.client,"projects",**edit)
        self.post(self.other,"projects",409,**edit)
        cfg=spec(outcome("Review"), outcome("Notice",type="Event",title="Preview ready"))
        bad=dict(cfg,trigger="admin.reset")
        self.post(self.other,"workflows",400,action="save",spec=bad,version=0,confirmed=True,reason="Test")
        save=dict(action="save",version=0,confirmed=True,reason="Test",spec=cfg)
        first=self.post(self.other,"workflows",**save).json()
        save.update(series=first["series"],version=1)
        self.post(self.other,"workflows",**save)
        self.post(self.client,"workflows",409,**save)
        self.post(self.other,"workflows",action="record",project=p["id"],event="Work requested",
                  key=str(uuid4()),domain=False,hosting=False,confirmed=True,reason="Synthetic")
        task=Task.objects.get(config__title="Review")
        complete=dict(action="edit",id=str(task.id),project=p["id"],version=1,state="Completed",reason="Done")
        self.post(self.other,"workflows",**complete)
        self.post(self.client,"workflows",409,**complete)
        save.update(version=2,spec=dict(cfg,enabled=False))
        self.post(self.other,"workflows",**save)
        self.admin("retire",u.account)
        drain()
        self.assertEqual(Recipe.objects.filter(actor=u).count(),3)
        self.assertTrue(Project.objects.filter(pk=p["id"]).exists())
        self.assertEqual(Audit.objects.filter(actor=u,action="workflow.completed").count(),1)
        self.assertTrue(Audit.objects.filter(actor=None,metadata__system=True,metadata__initiated_by=u.pk).exists())
        verify()
