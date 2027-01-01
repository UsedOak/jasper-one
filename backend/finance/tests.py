from datetime import date, datetime, UTC, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo
from django.test import SimpleTestCase

from .calculations import summarize, evidence, occurrence, local_time, seconds_in_period


class Evidence(SimpleTestCase):
    def test_snapshot_is_never_a_cash_date(self):
        checked = datetime(2028, 2, 3, tzinfo=UTC)
        job = SimpleNamespace(
            identity="invoice",
            checked=checked,
            subject="project",
            target="project",
            problem="",
            failures=0,
            stream_id="stream",
            snapshot_id="snapshot",
        )
        data = {"kind": "invoice", "purpose": "deposit"}
        facts = dict(
            applied={"payment": 20000},
            state="paid",
            total=20000,
            paymentTimes={"payment": "2028-01-01"},
        )
        row = (data, facts, job)
        result = evidence("account", [row, row], {}, checked)
        self.assertEqual(result["undated"], 20000)
        self.assertIsNone(result["collections"])
        self.assertEqual(result["oldest"], checked)
        self.assertEqual(result["payments"][0]["project"], "project")
        self.assertIsNone(
            evidence("account", [(data, dict(facts, trial=True), job)], {}, checked)["undated"]
        )
        changed = (data, dict(facts, applied={"payment": 18000}), job)
        self.assertIsNone(evidence("account", [row, changed], {}, checked)["undated"])
        job.subject = "opportunity"
        result = evidence("account", [row], {"project": ["a", "b"]}, checked)
        self.assertIsNone(result["payments"][0]["project"])
        self.assertIn("allocation_review", result["reasons"])

    def test_financial_reference(self):
        costs = 1299 + 4800 + 1445
        self.assertEqual(
            summarize(40000, costs, 28800), dict(contribution=32456, margin="81.14", hourly=4057)
        )
        self.assertEqual(summarize(40000, costs + 2000, 28800)["contribution"], 30456)
        self.assertEqual(summarize(35000, costs, 28800)["hourly"], 3432)
        self.assertEqual(summarize(35000, costs, 28800)["contribution"], 27456)
        self.assertEqual(summarize(20000, costs, 0)["contribution"], 12456)
        self.assertEqual(summarize(20000, 0, 0)["contribution"], 20000)
        self.assertEqual(summarize(40000, 1445, 0)["contribution"], 38555)
        self.assertEqual(
            summarize(10000, 11000, 7200), dict(contribution=-1000, margin="-10.00", hourly=-500)
        )
        self.assertIsNone(summarize(0, 1000, 3600)["margin"])
        self.assertIsNone(summarize(10, 0, 0)["hourly"])
        self.assertIsNone(summarize(None, 10, 600)["contribution"])
        self.assertIsNone(summarize(10, 0, 600, running=True)["hourly"])

    def test_dated_cash_reconciliation(self):
        from .cash import CashFact, reconcile
        from dataclasses import replace

        jan, feb, mar = [date(2027, m, 1) for m in (1, 2, 3)]
        deposit = CashFact(
            "account", "invoice", "deposit", "receipt", 21000, jan, 1000, "gross", (("a", 20000),)
        )
        final = replace(deposit, effective=feb, identity="balance")
        refund = replace(
            deposit, effective=mar, identity="refund", kind="refund", amount=5000, tax=0, shares=()
        )

        def total(*facts, **options):
            return reconcile(facts, complete=True, **options)["collections"]

        self.assertEqual(total(deposit, deposit, final), 40000)
        self.assertEqual(total(deposit, final, refund), 35000)
        self.assertEqual(total(deposit, final, refund, first=jan, until=feb), 20000)
        self.assertEqual(total(deposit, final, refund, first=feb, until=mar), 20000)
        self.assertEqual(total(deposit, replace(refund, kind="chargeback")), 15000)
        self.assertIsNone(total(deposit, final, refund, project="a"))
        self.assertIsNone(total(deposit, replace(deposit, amount=22000)))
        self.assertIsNone(total(replace(deposit, basis="net")))
        self.assertIsNone(total(replace(deposit, effective=None)))
        self.assertIsNone(total(replace(deposit, tax=None)))
        self.assertEqual(
            total(replace(deposit, shares=(("a", 8000), ("b", 12000))), project="a"), 8000
        )
        self.assertIsNone(reconcile([], complete=False)["collections"])

    def test_anchors_and_dst(self):
        anchor = date(2027, 1, 31)
        self.assertEqual(occurrence(anchor, 1, 1), date(2027, 2, 28))
        self.assertEqual(occurrence(anchor, 1, 2), date(2027, 3, 31))
        self.assertEqual(occurrence(date(2024, 2, 29), 12, 4), date(2028, 2, 29))
        z = ZoneInfo("America/New_York")
        start = local_time("2027-03-14T01:30", z)
        end = local_time("2027-03-14T03:30", z)
        self.assertEqual((end - start).total_seconds(), 3600)
        for text in ("2027-03-14T02:30", "2027-11-07T01:30"):
            with self.assertRaises(ValueError):
                local_time(text, z)
        self.assertEqual(
            local_time("2027-11-07T01:30", z, 1) - local_time("2027-11-07T01:30", z, 0),
            timedelta(hours=1),
        )
        start = local_time("2027-01-31T23:30", z)
        end = local_time("2027-02-01T01:00", z)
        self.assertEqual(seconds_in_period(start, end, anchor, date(2027, 2, 1), z), 1800)
        self.assertEqual(seconds_in_period(start, end, date(2027, 2, 1), date(2027, 3, 1), z), 3600)


import tempfile, uuid
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from configuration.calendar import today
from core.test_accounts import operator
from customers.models import Customer
from projects.models import Project
from foundation.ledger import verify
from files import storage
from files.models import Node, Revision as FileRevision
from .models import Expense, Receipt, Work, Occurrence, Revision
from .writes import periods


def token():
    return str(uuid.uuid4())


class Register(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        setting = self.settings(JASPER_STORAGE=temp.name)
        setting.enable()
        self.addCleanup(setting.disable)
        self.actor = User.objects.create_superuser("owner")
        self.power = operator()
        self.client.force_login(self.actor)
        self.customer = Customer.objects.create(name="Studio", kind="Business", status="Client")
        self.a, self.b = [
            str(Project.objects.create(customer=self.customer, name=n, kind="Infrastructure").pk)
            for n in ("A", "B")
        ]
        self.day = str(today())
        self.data = dict(
            allowRemainder=True, vendor="=Formula",
            category="Hosting",
            paid=self.day,
            amount="48.00",
            confirmed=True,
            splits=[
                dict(kind="project", id=self.a, amount="30"),
                dict(kind="project", id=self.b, amount="12"),
            ],
        )

    def call(self, action, status=200, **d):
        response = self.client.post(
            "/api/finance",
            {"action": action, "intent": token(), **d},
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status, response.content[:180])
        self.assertIn("no-store", response["Cache-Control"])
        return response.content if "csv" in response["Content-Type"] else response.json()

    def test_allocations_preview_and_reversal(self):
        intent = token()
        row = self.call("expense", **self.data, intent=intent)
        self.assertEqual(row, self.call("expense", **self.data, intent=intent))
        self.call("expense", 409, **dict(self.data, amount="50"), intent=intent)
        self.call("expense", 409, **self.data)
        self.call("expense", 400, **dict(self.data, amount="39"))
        self.assertEqual(Expense.objects.count(), 1)
        result = self.call("summary")
        self.assertEqual((result["costs"], result["unallocated"]), (4800, 600))
        self.assertIsNone(result["contribution"])
        self.assertEqual(result["availability"]["hourly"],"unavailable")
        self.assertEqual(self.call("summary", project=self.a)["costs"], 3000)
        self.assertIn(b"'=Formula", self.call("download", preview=result["preview"]))
        updated = self.call(
            "allocate",
            **row,
            reason="Allocate remainder",
            splits=self.data["splits"] + [dict(kind="overhead", amount="6")],
        )
        self.call("download", 409, preview=result["preview"])
        self.call("reverse", 409, **row, reason="Wrong amount")
        result = self.call("summary")
        self.assertEqual(
            (result["costs"], result["overhead"], result["unallocated"]), (4800, 600, 0)
        )
        fixed = self.call(
            "correct", **updated, **dict(self.data, amount="50"), reason="Correct total"
        )
        self.call("download", 409, preview=result["preview"])
        self.call("reverse", **fixed, reason="Duplicate confirmed")
        self.assertEqual(self.call("summary")["costs"], 0)
        self.assertEqual(Revision.objects.count(), 4)
        verify()

    def test_same_source_for_period_and_project(self):
        from .cash import CashFact

        jan = date(2026, 1, 15)
        feb = date(2026, 2, 1)
        facts = [
            CashFact("acct", "invoice", key, "receipt", 20000, jan, 0, "gross", ((self.a, 20000),))
            for key in ("deposit", "balance")
        ]

        def source(at):
            from django.utils.crypto import salted_hmac
            previous=salted_hmac("finance.payment","acct:invoice:deposit",algorithm="sha256").hexdigest()
            return dict(
                payments=[dict(identity=previous,cents=20000,checked=at,stale=False)],
                reasons=[],
                cash=facts,
                complete=True,
                oldest=None,
                excluded=0,
                undated=None,
            )

        for category, amount in (
            ("Domains", "12.99"),
            ("Hosting", "48.00"),
            ("Processing fees", "14.45"),
        ):
            self.call(
                "expense",
                vendor="Lab",
                category=category,
                amount=amount,
                paid=str(jan),
                confirmed=True,
                splits=[dict(kind="project", id=self.a, amount=amount)],
            )
        self.call("time", day=str(jan), project=self.a, category="Build", seconds=28800)
        self.call(
            "expense",
            vendor="Lab",
            category="Office expenses",
            amount="20",
            paid=str(jan),
            confirmed=True,
            splits=[dict(kind="overhead", amount="20")],
        )
        with patch("finance.reports.read_evidence", side_effect=source):
            project = self.call("summary", project=self.a)
            self.assertEqual(
                [project[k] for k in ("costs", "contribution", "margin", "hourly")],
                [7544, 32456, "81.14", 4057],
            )
            result = self.call("summary", month="2026-01")
            self.assertEqual(result["contribution"], 30456)
            self.assertIsNone(result["evidence"]["undated"])
            self.assertEqual(result["availability"]["collections"],"verified")
            csv = self.call("download", month="2026-01", preview=result["preview"])
            self.assertIn(b"304.56", csv)
            facts.append(
                CashFact(
                    "acct", "invoice", "refund", "refund", 5000, feb, 0, "gross", ((self.a, 5000),)
                )
            )
            project = self.call("summary", project=self.a)
            self.assertEqual((project["contribution"], project["hourly"]), (27456, 3432))
            self.assertEqual(self.call("summary", month="2026-02")["contribution"], -5000)
            self.assertEqual(self.call("summary", month="2026-01")["contribution"], 30456)

    def test_draft_and_later_credit(self):
        values = dict(self.data, paid="2026-01-02")
        draft = self.call("expense", **values, draft=True)
        self.assertEqual(self.call("summary", month="2026-01")["costs"], 0)
        row = self.call("post", **draft, **values)
        credit = dict(
            row,
            amount="25",
            paid="2026-02-01",
            confirmed=True,
            reason="Partial credit",
            splits=[dict(kind="project", id=self.a, amount="25")],
        )
        self.call("credit", **credit)
        self.call("credit", 400, **credit)
        self.assertEqual(self.call("summary", month="2026-02")["costs"], -2500)
        self.assertEqual(self.call("summary", month="2026-01")["costs"], 4800)
        self.assertEqual(self.call("summary", project=self.a)["costs"], 500)

    def test_private_revision_and_role(self):
        row = self.call("expense", **self.data)
        data = b"synthetic private receipt"
        nonce = token()

        def upload():
            return self.client.post(
                "/api/finance/receipt",
                dict(
                    file=SimpleUploadedFile("receipt.txt", data),
                    expense=row["id"],
                    intent=nonce,
                    digest=storage.sha(data),
                ),
                secure=True,
            )

        response = upload()
        self.assertEqual(response.status_code, 200, response.content[:180])
        self.assertEqual(response.json(), upload().json())
        self.assertFalse(Node.objects.exists())
        self.assertFalse(FileRevision.objects.exists())
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(storage.usage(verify=True)["orphan"], 0)
        url = "/api/finance/receipt/" + response.json()["id"]
        self.assertEqual(self.client.get(url, secure=True).content, data)
        self.assertEqual(
            self.client.get("/api/finance/receipt/" + token(), secure=True).status_code, 404
        )
        self.client.force_login(self.power)
        shared = self.client.post(
            "/api/files/upload",
            dict(
                file=SimpleUploadedFile("ordinary.txt", data),
                original="ordinary.txt",
                nonce=token(),
                digest=storage.sha(data),
            ),
            secure=True,
        )
        self.assertEqual(shared.status_code, 201)
        self.assertEqual(FileRevision.objects.get().blob_id, Receipt.objects.get().blob_id)
        self.assertNotIn(b"receipt.txt", self.client.get("/api/files", secure=True).content)
        for path in ("", "/1/download", "/1/thumb", "/1/preview"):
            self.assertEqual(
                self.client.get(
                    "/api/files/" + response.json()["id"] + path, secure=True
                ).status_code,
                404,
            )
        for operation in ("copy","move","link","trash","restore","restoreVersion","package"):
            target = "package" if operation=="package" else "change"
            denied=self.client.post("/api/files/"+target,dict(action=operation,
                items={response.json()["id"]:1},version=1,confirm=True,name="copy.txt",
                customerId=str(self.customer.pk)),content_type="application/json",secure=True)
            self.assertEqual(denied.status_code,404)
        # Idempotency keys still belong to the originating account.
        self.call("intentStatus",409,request=dict(action="expense",intent=nonce))
        self.assertEqual(upload().status_code, 409)
        nonce = token()
        self.assertEqual(upload().status_code, 200)
        self.assertEqual(self.client.get(url, secure=True).content, data)
        self.call("register", project=self.a)
        result = self.call("summary", project=self.a)
        self.assertEqual(result["costs"], 3000)
        self.client.logout()
        self.assertEqual(self.client.get(url, secure=True).status_code, 403)
        for action in ("expense","register","history","download","review","credit","pause","schedule"):
            self.call(action, 403, **row)

    def test_timer_and_time(self):
        self.client.force_login(self.power)
        entry = dict(project=self.a, category="Build")
        at = timezone.now().replace(microsecond=0) - timedelta(hours=2)
        with patch("finance.writes.timezone.now", return_value=at):
            timer = self.call("start", **entry)
        self.call("start", 409, **entry)
        self.assertTrue(self.call("summary", project=self.a)["labor"]["timer"])
        self.assertFalse(self.call("summary", project=self.b)["labor"]["running"])
        with patch("finance.writes.timezone.now", return_value=at + timedelta(hours=1)):
            stopped = self.call("stop", **timer)
        self.assertEqual(self.call("stop", **timer), stopped)
        self.assertEqual(Work.objects.get().seconds, 3600)
        self.call("time", 400, day=self.day, seconds=0, **entry)
        self.call("time", day=self.day, seconds=120, **entry)
        self.call("time", 400, day=self.day, seconds=120, **entry)
        self.call("mileage", project=self.a, purpose="Installation", day=self.day, miles="12.34")
        self.assertEqual(self.call("summary", project=self.a)["labor"]["miles"], 1234)
        self.client.force_login(self.actor)
        self.assertEqual(self.call("summary", project=self.a)["labor"]["seconds"], 3720)
        self.assertEqual(self.call("summary", project=self.a)["costs"], 0)

    def test_failed_switch_retains_timer_and_disabled_review(self):
        self.client.force_login(self.power)
        at = timezone.now().replace(microsecond=0) - timedelta(hours=14)
        with patch("finance.writes.timezone.now", return_value=at):
            timer = self.call("start", project=self.a, category="Build")
        self.call("switch", 400, **timer, project=self.b, category="Build")
        self.call("switch", 404, **timer, confirmed=True, project=token(), category="Build")
        self.assertEqual(Work.objects.filter(seconds=None).count(), 1)
        self.assertTrue(self.call("summary", project=self.a)["labor"]["timer"]["long"])
        with patch("finance.writes.timezone.now", return_value=at + timedelta(hours=12)):
            switched = self.call(
                "switch", **timer, confirmed=True, project=self.b, category="Build"
            )
        self.assertEqual(Work.objects.filter(seconds=None).count(), 1)
        self.power.is_active = False
        self.power.save()
        self.client.force_login(self.actor)
        self.assertEqual(self.call("summary")["labor"]["abandoned"][0]["id"], switched["id"])
        self.call("stop", 400, **switched)
        self.call("stop", **switched, reason="Account disabled")
        self.assertFalse(Work.objects.filter(seconds=None).exists())

    def test_occurrence_draft_release(self):
        self.call("schedule",vendor="Hosting",category="Hosting",amount="48",anchor=self.day,
                  interval=1,splits=[])
        periods()
        item=self.call("review")["occurrences"][0]
        draft=self.call("expense",occurrence=item["id"],occurrenceVersion=item["version"],draft=True,**self.data)
        self.assertEqual(self.call("summary")["costs"],0)
        self.assertEqual(self.call("review")["occurrences"][0]["expense"]["id"],draft["id"])
        self.call("discard",reason="Duplicate",**draft)
        self.assertEqual(Occurrence.objects.get().state,"Review")

    def test_source_pagination(self):
        for i in range(27):
            self.call("expense",**dict(self.data,vendor="Bill "+str(i)))
        data=self.call("summary",sourcePage=2)
        self.assertEqual(data["sourceCount"],27)
        self.assertEqual(len(data["source"]),2)
        self.assertEqual(data["costs"],129600)
        self.assertEqual(len({s[6] for s in data["source"]+self.call("summary")["source"]}),27)
        self.assertEqual(self.call("download",preview=data["preview"]).count(b"EXP-"),27)

    def test_intent_status_and_precision(self):
        request=dict(self.data,intent=token(),action="expense")
        self.assertFalse(self.call("intentStatus",request=request)["committed"])
        result=self.call(**request)
        self.assertEqual(self.call("intentStatus",request=request)["result"],result)
        self.call("intentStatus",409,request=dict(request,amount="49"))
        for value in ("48.001","-5","0","42.01"):
            self.call("expense",400,**dict(self.data,amount=value,allowRemainder=False))
        self.call("expense",**dict(self.data,amount="42.01"))
        self.assertEqual(self.call("summary")["unallocated"],601)

    def test_independent_pages_and_csv(self):
        for i in range(26):
            self.call("time",day=self.day,project=self.a,category="Work",seconds=i+1)
            self.call("mileage",day=self.day,miles="1.01",purpose="Trip")
            self.call("schedule",vendor="Monthly",category="Hosting",amount="48",anchor=self.day,interval=12)
        periods()
        result=self.call("summary",workPage=2)
        self.assertEqual(len(result["labor"]["work"]),1)
        self.assertEqual(len(result["labor"]["trips"]),25)
        self.assertEqual(result["labor"]["seconds"],351)
        review=self.call("review",schedulePage=2)
        self.assertEqual(len(review["schedules"]),1)
        self.assertEqual(len(review["occurrences"]),25)
        self.assertIn(b"351",self.call("download",preview=result["preview"]))
        self.call("time",day=self.day,project=self.a,category="Work",seconds=100)
        self.call("download",409,preview=result["preview"])

    def test_schedule_recovery_and_catchup(self):
        from .models import Schedule
        from .writes import advance
        from unittest.mock import patch
        for vendor in ("Bad","Good"):
            Schedule.objects.create(vendor=vendor,category="Hosting",cents=4800,anchor=date(2020,1,31),
                                    interval=1,next_due=date(2020,1,31))
        def simulate(schedule,now):
            if schedule.vendor=="Bad":
                raise ValueError()
            advance(schedule,now)
        with patch("finance.writes.advance",side_effect=simulate):
            periods()
            periods()
        self.assertEqual(Schedule.objects.get(vendor="Bad").failures,1)
        self.assertEqual(Occurrence.objects.filter(schedule__vendor="Good").count(),24)
        self.assertFalse(Expense.objects.exists())

    def test_recurring_review(self):
        schedule = self.call(
            "schedule",
            vendor="Hosting",
            category="Hosting",
            amount="48",
            anchor="2026-01-31",
            until="2026-03-31",
            interval=1,
            splits=self.data["splits"],
        )
        paused = self.call("pause", paused=True, **schedule)
        periods()
        self.assertEqual(Occurrence.objects.count(), 0)
        self.call("pause", paused=False, **paused)
        periods()
        periods()
        self.assertEqual(
            list(Occurrence.objects.order_by("nominal").values_list("nominal", flat=True)),
            [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)],
        )
        self.assertFalse(Expense.objects.exists())
        item = self.call("review")["occurrences"][0]
        self.call("expense", occurrence=item["id"],occurrenceVersion=item["version"], **self.data)
        self.call("expense", 409, occurrence=item["id"],occurrenceVersion=item["version"], **self.data)
        self.assertEqual(Expense.objects.count(), 1)

    def test_two_renewals_draft_review_and_shared_membership(self):
        from projects.models import Website, RenewalDecision, Coverage
        from projects.terms import endpoint
        from .models import SourceClaim

        sites=[Website.objects.create(customer=self.customer,name=key,domain=key+".example.org",
                                      platform="Static") for key in ("first","second","third")]
        def renew(group):
            site=str(group[0].pk)
            endpoint(dict(action="saveTerm",site=site,intent=token(),provider="Shared",
                sites=[dict(id=str(x.pk)) for x in group],category="Hosting",resource=group[0].domain,
                payer="Jasper",renewal=str(today()+timedelta(days=8))),self.actor)
            row=RenewalDecision.objects.get(service__resource=group[0].domain)
            endpoint(dict(action="reviewRenewal",site=site,intent=token(),service=str(row.service_id),
                decision=str(row.pk),version=1,outcome="Renewed",evidence="Receipt",
                renewal=str(today()+timedelta(days=370)),expires="",cancellation=""),self.actor)
            return str(row.pk)
        a,b=renew(sites[:1]),renew(sites[1:])
        Project.objects.filter(pk=self.a).update(kind="Website",site=sites[0])
        Project.objects.filter(pk=self.b).update(kind="Website",site=sites[1])
        values=dict(vendor="Shared",amount="48",category="Hosting",draft=True,shared=True)
        self.call("expense",400,renewal=a,splits=self.data["splits"],**values)
        self.assertFalse(SourceClaim.objects.exists())
        first=self.call("expense",renewal=a,splits=self.data["splits"][:1],**values)
        other=dict(values,renewal=b,splits=[self.data["splits"][1],
            dict(kind="site",id=str(sites[2].pk),amount="30")])
        warning=self.call("expense",409,**other)
        self.assertEqual(warning["candidates"][0]["reference"],first["reference"])
        second=self.call("expense",duplicateReason="Separate customer agreement",**other)
        self.assertEqual(SourceClaim.objects.count(),2)
        self.assertEqual(self.call("summary")["costs"],0)
        self.assertEqual(self.call("review")["mismatchCount"],0)
        Project.objects.filter(pk=self.b).update(site=sites[0])
        # A later addition cannot rewrite the earlier snapshot.
        Coverage.objects.create(service=RenewalDecision.objects.get(pk=b).service,site=sites[0])
        self.assertEqual(self.call("review")["mismatchCount"],1)
        self.call("post",400,**second,**dict(other,draft=False,confirmed=True,allowRemainder=True,
                                            paid=self.day,duplicateReason="Second bill"))
        self.assertEqual(Expense.objects.get(pk=second["id"]).version,1)
        self.assertEqual(self.call("summary")["costs"],0)
        self.client.force_login(self.power)
        self.call("choices",kind="project",renewal=b)

    def test_renewal_source_is_unique_and_independent(self):
        from projects.models import Website, RenewalDecision
        from projects.terms import endpoint

        site = Website.objects.create(
            customer=self.customer, name="Site", domain="site.example.org", platform="Static"
        )
        for payer in ("Customer", "Jasper"):
            endpoint(
                dict(
                    action="saveTerm",
                    site=str(site.pk),
                    intent=token(),
                    sites=[dict(id=str(site.pk))],
                    category="Hosting",
                    resource="Plan",
                    cost="35",
                    payer=payer,
                    renewal=str(today() + timedelta(days=20)),
                ),
                self.actor,
            )
            row = RenewalDecision.objects.get(service__payer=payer)
            endpoint(
                dict(
                    action="reviewRenewal",
                    site=str(site.pk),
                    intent=token(),
                    decision=str(row.pk),
                    service=str(row.service_id),
                    version=1,
                    outcome="Renewed",
                    evidence="Synthetic evidence",
                    cancellation="",
                    expires="",
                    renewal=str(today() + timedelta(days=370)),
                ),
                self.actor,
            )
            self.assertFalse(Expense.objects.exists())
            data = dict(
                self.data,
                renewal=str(row.pk),
                site=str(site.pk),
                intent=token(),
                splits=[dict(kind="site", id=str(site.pk), amount="48")],
            )
            if payer == "Customer":
                self.call("expense", 400, **data)
                continue
            posted = self.call("expense", **data)
            self.assertEqual(self.call("expense", **data), posted)
            self.call("expense", 409, **dict(data, intent=token()))
            self.assertEqual(Expense.objects.count(), 1)
            self.assertEqual(self.call("summary", project=self.a)["costs"], 0)
            self.call("reverse", **posted, reason="Correction")
            row.refresh_from_db()
            self.assertEqual(row.state, "Resolved")
            self.call("schedule",vendor="Hosting",category="Hosting",amount="48",anchor=self.day,interval=12)
            periods()
            item=self.call("review")["occurrences"][0]
            draft=self.call("expense",draft=True,occurrence=item["id"],occurrenceVersion=item["version"],**self.data)
            warning=self.call("expense",409,**dict(data,intent=token(),draft=True,duplicateReason="  "))
            self.assertEqual(warning["code"],"possible_duplicate")
            other=self.call("expense",**dict(data,intent=token(),draft=True,duplicateReason="Other site"))
            conflict=self.call("expense",409,**dict(data,intent=token(),draft=True,duplicateReason="Other"))
            self.assertEqual(conflict["code"],"source_reserved")
            self.call("discard",**other,reason="Use existing payment")
            saved=self.call("post",**draft,**self.data)
            link=dict(**saved,renewal=str(row.pk),site=str(site.pk),intent=token())
            self.call("link",400,**link)
            self.assertEqual(self.call("choices",kind="project",renewal=str(row.pk))["count"],0)
            Project.objects.filter(pk__in=[self.a,self.b]).update(kind="Website",site=site)
            self.assertEqual(self.call("choices",kind="project",renewal=str(row.pk))["count"],2)
            linked=self.call("link",**link)
            self.assertEqual(self.call("review")["mismatchCount"],0)
            Project.objects.filter(pk=self.b).update(kind="Infrastructure",site=None)
            self.assertEqual(self.call("review")["mismatchCount"],1)
            self.assertEqual(self.call("link",**link),linked)
            self.assertEqual(self.call("review")["history"][0]["expense"]["reference"],saved["reference"])
            self.assertEqual(self.call("summary")["costs"],4800)
            self.call("reverse",**linked,reason="Mistaken posting")
            self.assertEqual(self.call("summary")["costs"],0)
            item=self.call("review")["occurrences"][0]
            replaced=self.call("expense",**dict(data,intent=token(),amount="49",allowRemainder=True))
            self.call("link",**replaced,occurrence=item["id"],occurrenceVersion=item["version"])
            self.assertEqual(self.call("summary")["costs"],4900)

    def test_posted_evidence_and_negative_access(self):
        from django.db import transaction, DatabaseError
        from .models import Allocation

        row = self.call("expense", **self.data)
        for operation in [
            lambda: Expense.objects.all().delete(),
            lambda: Revision.objects.update(reason="Overwrite"),
            lambda: Allocation.objects.create(
                expense_id=row["id"], revision=1, overhead=True, cents=601
            ),
        ]:
            with self.assertRaises(DatabaseError), transaction.atomic():
                operation()
        self.client.force_login(self.power)
        self.assertEqual(self.call("choices", kind="expense")["items"][0]["id"], row["id"])
        self.call("link", 400, **row)
        self.power.is_active = False
        self.power.save()
        self.call("summary", 403)

    def test_work_overlap_and_dst(self):
        d = dict(project=self.a, category="Build", start="2026-03-08T01:30", end="2026-03-08T03:30")
        self.call("time", **d)
        self.call("time", 409, **d)
        self.call("time", 400, **dict(d, start="2026-03-08T02:30"))
        self.assertEqual(self.call("summary", month="2026-03")["labor"]["seconds"], 3600)
        self.call("time", **dict(d, start="2026-04-30T23:30", end="2026-05-01T00:30"))
        self.assertEqual(self.call("summary", month="2026-04")["labor"]["seconds"], 1800)
        self.assertEqual(self.call("summary", month="2026-05")["labor"]["seconds"], 1800)


from django.test import TransactionTestCase


class Competition(TransactionTestCase):
    def test_repeated_post_and_competing_timers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections
        from rest_framework.test import APIRequestFactory, force_authenticate
        from .api import finance

        user = User.objects.create_superuser("owner")
        customer = Customer.objects.create(name="Studio", kind="Business", status="Client")
        project = Project.objects.create(customer=customer, name="Lab", kind="Infrastructure")

        def run(action, **d):
            barrier = Barrier(2)

            def submit(i):
                try:
                    request = APIRequestFactory().post(
                        "/api/finance",
                        {"action": action, "intent": token(), **d},
                        format="json",
                        secure=True,
                    )
                    force_authenticate(request, user=user)
                    barrier.wait(timeout=10)
                    return finance(request).status_code
                finally:
                    connections.close_all()

            with ThreadPoolExecutor(max_workers=2) as pool:
                return sorted(pool.map(submit, range(2)))

        self.assertEqual(
            run(
                "expense",
                intent=token(),
                vendor="Lab",
                amount="8", allowRemainder=True,
                paid=str(today()),
                category="Hosting",
                confirmed=True,
            ),
            [200, 200],
        )
        self.assertEqual(Expense.objects.count(), 1)
        from .models import Schedule
        schedule=Schedule.objects.create(vendor="Annual",category="Hosting",cents=4800,
            anchor=today(),interval=12,next_due=today())
        periods()
        item=Occurrence.objects.get(schedule=schedule)
        self.assertEqual(run("expense",occurrence=str(item.pk),occurrenceVersion=1,amount="48",allowRemainder=True,
                             vendor="Annual",paid=str(today()),category="Hosting",confirmed=True),[200,409])
        self.assertEqual(run("start", project=str(project.pk), category="Work"), [200, 409])
        self.assertEqual(Work.objects.count(), 1)
