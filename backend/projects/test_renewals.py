from datetime import date, timedelta
from django.test import SimpleTestCase
from .renewals import checkpoint, provider_deadline, coverage_gap


class DeadlineTests(SimpleTestCase):
    def test_provider_deadline_is_independent_of_promise(self):
        due = date(2028, 1, 8)
        expires = date(2028, 1, 15)
        promised = date(2028, 1, 31)
        self.assertEqual(provider_deadline(due, expires, expires), due)
        self.assertEqual(coverage_gap(expires, promised), 16)
        self.assertIsNone(coverage_gap(None, promised))
        self.assertIsNone(provider_deadline(None, None, None))

    def test_catch_up_returns_only_current_band(self):
        today = date(2027, 12, 27)
        for days, expected in [(91,None),(90,90),(61,90),(60,60),(31,60),
                               (30,30),(12,30),(8,30),(7,7),(1,7),(0,0),(-1,-1),(-99,-1)]:
            with self.subTest(days=days):
                self.assertEqual(checkpoint(today+timedelta(days=days), today), expected)


from uuid import uuid4
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from customers.models import Customer
from configuration.calendar import today
from notifications.models import Notification
from .models import Website, RenewalDecision, ProviderService, TermRevision
from .renewals import run, delivery_state
from .terms import endpoint


class TermsTests(TestCase):
    def setUp(self):
        self.actor = User.objects.create_superuser("operator")
        self.site = Website.objects.create(customer=Customer.objects.create(
            name="Meadow",kind="Business",status="Client"),name="Lab",domain="meadow.example.org",platform="Static")
        self.due = today()+timedelta(days=12)
        self.data = dict(action="saveTerm",site=str(self.site.pk),intent=str(uuid4()),
                         sites=[dict(id=str(self.site.pk), included_through=(self.due+timedelta(days=23)).isoformat())],
                         category="Hosting",resource="Plan",cost="48.00",renewer="Jasper",
                         cancellation=self.due.isoformat(),expires=(self.due+timedelta(days=7)).isoformat())

    def test_waiting_held_and_early_followups(self):
        from .renewals import alerts
        from unittest.mock import patch
        start=timezone.now().replace(year=2027,month=12,day=28,hour=16)
        follow=date(2028,1,5)
        for i,(status,due) in enumerate([("Waiting for customer","2028-01-08"),
                                        ("On hold","2028-01-08"),("Resume","2028-09-01")]):
            with patch("django.utils.timezone.now",return_value=start):
                endpoint(dict(self.data, intent=str(uuid4()),resource=f"Hosting {i}", cancellation=due,
                              expires="",sites=[dict(id=str(self.site.pk))]),self.actor)
                row=RenewalDecision.objects.get(service__resource=f"Hosting {i}")
                def update(action,version):
                    endpoint(dict(action="reviewRenewal",intent=str(uuid4()),site=str(self.site.pk),
                        service=str(row.service_id),version=version,decision=str(row.pk),reason="Review later",
                        outcome=action,follow_up=str(follow)),self.actor)
                update("Remind me later",1)
                update(status,2)
            at=start+timedelta(days=8)
            run(at)
            row.refresh_from_db()
            if status=="On hold":
                self.assertEqual(row.follow_up,follow)
                self.assertTrue(any("Follow-up due · on hold" in a["timing"] for a in alerts(at)))
                with patch("django.utils.timezone.now",return_value=at):
                    update("Resume",3)
            run(at)
            row.refresh_from_db()
            notice=Notification.objects.get(source_id=row.pk,resolved_at=None)
            self.assertFalse(delivery_state(notice,at)["resolution"])
            self.assertIn(str(row.pk),notice.target)
            self.assertEqual(str(row.due),due)
            self.assertIsNone(row.follow_up)
            self.assertTrue(any(a["sourceId"]==str(row.pk) and "Follow up today" in a["timing"] for a in alerts(at)))
            if not i:
                self.assertEqual(row.state,"Waiting")

    def test_shared_restricted_followup_retries_without_moving_contract(self):
        from notifications.center import restrict_customer
        from notifications.models import PushDelivery
        from notifications.test_push import PushBase
        from notifications import push
        from unittest.mock import patch
        from rest_framework.exceptions import PermissionDenied
        from core.models import Account
        fixture=PushBase()
        fixture.addCleanup=self.addCleanup
        fixture.assertEqual=self.assertEqual
        fixture.setUpPush()
        self.client.force_login(self.actor)
        fixture.subscribe(self.client)
        Account.objects.filter(user=self.actor).update(notifications={
            "push_enabled":True,"categories":{"reminders":True}})
        customer=Customer.objects.create(name="Second",kind="Business",status="Client")
        other=Website.objects.create(customer=customer,name="Second",domain="second.example.org",platform="Static")
        endpoint(dict(self.data,sites=[dict(id=str(x.pk)) for x in (self.site,other)]),self.actor)
        row=RenewalDecision.objects.get(coverage=None)
        def review(version,action,days):
            endpoint(dict(action="reviewRenewal",intent=str(uuid4()),site=str(self.site.pk),
                service=str(row.service_id),version=version,decision=str(row.pk),reason="Contact review",
                outcome=action,follow_up=str(today()+timedelta(days=days))),self.actor)
        review(1,"Waiting for customer",2)
        for version,days in enumerate([2,4,2],2):
            review(version,"Remind me later",days)
        customer.status="Do Not Engage"
        customer.save()
        restrict_customer(customer)
        with self.assertRaises(PermissionDenied):
            review(5,"Remind me later",5)
        later=timezone.now()+timedelta(days=3)
        run(later)
        row.refresh_from_db()
        self.assertEqual(row.follow_up,today()+timedelta(days=2))
        self.assertFalse(PushDelivery.objects.filter(status="queued").exists())
        customer.status="Client"
        customer.save()
        restrict_customer(customer)
        with patch("django.utils.timezone.now",return_value=later):
            run(later)
            run(later)
        current=PushDelivery.objects.get(status="queued")
        self.assertEqual(current.notification.subject,"Follow up on waiting renewal")
        self.assertIn(str(row.pk),current.notification.target)
        self.assertEqual(push.run_push_worker(at=later,transport=lambda **kw:push.PushReply(503))["queued"],1)
        current.refresh_from_db()
        self.assertEqual(push.run_push_worker(at=current.next_attempt,transport=lambda **kw:push.PushReply(201))["sent"],1)
        row.refresh_from_db()
        self.assertEqual((row.state,row.due),("Waiting",self.due))
        self.assertEqual(PushDelivery.objects.filter(status="sent").count(),1)

    def test_defer_independent_followup(self):
        from foundation.policy import Conflict
        endpoint(self.data,self.actor)
        row=RenewalDecision.objects.get(coverage=None)
        change=dict(action="reviewRenewal",intent=str(uuid4()),site=str(self.site.pk),
                    service=str(row.service_id),version=1,decision=str(row.pk),reason="Review later")
        with self.assertRaises(Conflict):
            endpoint(dict(change,outcome="Rescheduled",renewal=str(self.due),expires="",cancellation="",
                          evidence="Legacy date"),self.actor)
        follow=today()+timedelta(days=2)
        endpoint(dict(change,outcome="Remind me later",follow_up=str(follow)),self.actor)
        row.refresh_from_db()
        self.assertEqual((row.due,row.next_check,row.cycle),(self.due,follow,1))
        at=timezone.now()+timedelta(days=2)
        run(at)
        run(at)
        self.assertEqual(Notification.objects.filter(source_id=row.pk,resolved_at=None).count(),1)
        row.refresh_from_db()
        self.assertIsNone(row.follow_up)
        self.assertEqual(row.service.cancellation,self.due)
        endpoint(dict(change,intent=str(uuid4()),version=2,outcome="Remind me later",
                      follow_up=str(self.due+timedelta(days=2))),self.actor)
        run(timezone.now()+timedelta(days=12))
        self.assertTrue(Notification.objects.filter(source_id=row.pk,resolved_at=None).exists())

    def test_renewal_scale(self):
        from .models import Coverage
        from .renewals import alerts
        from django.test.utils import CaptureQueriesContext
        from django.db import connection
        from time import monotonic
        service=ProviderService.objects.create(category="Hosting",resource="Shared",state="Active")
        Coverage.objects.create(service=service,site=self.site)
        RenewalDecision.objects.bulk_create([RenewalDecision(service=service,due=self.due,cycle=i+1)
                                             for i in range(507)])
        start=monotonic()
        with CaptureQueriesContext(connection) as queries:
            items=list(alerts(timezone.now()))
        print("BENCH renewals",len(items),len(queries),round(monotonic()-start,3))
        self.assertEqual(len(items),507)
        self.assertLess(len(queries),12)
        from notifications.alerts import required_alerts
        last=required_alerts(page=6)
        self.assertEqual((last.total,len(last)),(507,7))

    def test_independent_cycles_and_replay(self):
        result = endpoint(self.data,self.actor).data["items"][0]
        endpoint(self.data,self.actor)
        self.assertEqual(result["gap"],16)
        self.assertEqual(result["expected_cents"],4800)
        self.assertEqual(TermRevision.objects.count(),1)
        provider = RenewalDecision.objects.get(coverage=None)
        self.assertEqual(provider.due,self.due)
        run()
        self.assertEqual(Notification.objects.filter(source_type="renewal").count(),2)
        original = Notification.objects.get(source_id=provider.pk)
        self.assertEqual(original.priority,"High")
        self.assertFalse(delivery_state(original,timezone.now())["resolution"])
        data = dict(action="reviewRenewal",intent=str(uuid4()),site=str(self.site.pk),
                    service=str(provider.service_id),version=1,decision=str(provider.pk),
                    evidence="Synthetic renewal confirmation",outcome="Renewed",
                    renewal=(self.due+timedelta(days=365)).isoformat(),cancellation="",expires="")
        endpoint(data,self.actor)
        endpoint(data,self.actor)
        self.assertTrue(delivery_state(original,timezone.now())["resolution"])
        self.assertEqual(RenewalDecision.objects.filter(state="Resolved").count(),1)
        self.assertEqual(RenewalDecision.objects.count(),3)
        self.assertEqual(ProviderService.objects.get().cycle,2)
        snapshot = TermRevision.objects.get(action="Renewed").snapshot
        self.assertEqual(snapshot["reviewed"]["id"],str(provider.pk))
        self.assertEqual(snapshot["reviewed"]["cycle"],1)

    def test_correction_supersedes_queue_and_rejects_invalid_chronology(self):
        from rest_framework.exceptions import ValidationError
        endpoint(dict(self.data,effective=today().isoformat()),self.actor)
        row = RenewalDecision.objects.get(coverage=None)
        original = Notification.objects.get(source_id=row.pk)
        change = dict(action="reviewRenewal",intent=str(uuid4()),site=str(self.site.pk),
                      service=str(row.service_id),version=1,decision=str(row.pk),
                      outcome="Corrected",evidence="Updated provider notice",
                      expires="",renewal=(today()-timedelta(days=1)).isoformat(),cancellation="")
        with self.assertRaises(ValidationError):
            endpoint(change,self.actor)
        endpoint(dict(change,renewal=(today()+timedelta(days=4)).isoformat()),self.actor)
        self.assertTrue(delivery_state(original,timezone.now())["resolution"])
        self.assertEqual(Notification.objects.filter(source_id=row.pk,resolved_at=None).count(),1)
        self.assertEqual(RenewalDecision.objects.get(coverage=None).pk,row.pk)
        endpoint(dict(change,version=2,intent=str(uuid4()),renewal=row.due.isoformat()),self.actor)
        row.refresh_from_db()
        self.assertEqual(row.cycle,1)
        self.assertEqual(Notification.objects.filter(source_id=row.pk,resolved_at=None).count(),1)
        self.assertTrue(delivery_state(original,timezone.now())["resolution"])


    def test_decision_link_pins_service_and_pages_other_terms(self):
        from .models import Coverage
        for index in range(25):
            service = ProviderService.objects.create(category="SSL",resource=str(index),state="Active")
            Coverage.objects.create(site=self.site,service=service)
        endpoint(self.data,self.actor)
        request = dict(action="terms",site=str(self.site.pk))
        row = RenewalDecision.objects.get(coverage=None)
        first = endpoint(dict(request,focus=str(row.pk)),self.actor).data
        self.assertTrue(first["more"])
        self.assertEqual(first["items"][0]["id"],row.service_id)
        second = endpoint(dict(request,page=2,focus=str(row.pk)),self.actor).data
        self.assertFalse(second["more"])
        self.assertEqual(len(second["items"]),1)
        from .api import websites
        self.assertEqual(websites(dict(attention="missing"))["count"],1)

    def test_shared_hosting(self):
        other = Website.objects.create(customer=Customer.objects.create(
            name="Other",kind="Business",status="Client"),name="Other",domain="other.example.org",platform="Static")
        self.data["sites"].append(dict(id=str(other.pk)))
        endpoint(self.data,self.actor)
        self.assertEqual(ProviderService.objects.count(),1)
        self.assertEqual(RenewalDecision.objects.filter(coverage=None).count(),1)

    def test_power_user_projection_and_mass_assignment(self):
        from core.test_accounts import operator
        from rest_framework.exceptions import PermissionDenied
        power = operator()
        endpoint(dict(self.data, notes="private", agreement="private"),self.actor)
        with self.assertRaises(PermissionDenied):
            endpoint(dict(self.data,intent=str(uuid4()),reason="New terms"),power)
        data = dict(action="terms",site=str(self.site.pk))
        item = endpoint(data,power).data["items"][0]
        for key in ("expected_cents","notes","agreement","sites","history"):
            self.assertNotIn(key,item)
        provider = RenewalDecision.objects.get(coverage=None)
        endpoint(dict(data,action="reviewRenewal",service=str(provider.service_id),version=1,
                      intent=str(uuid4()),decision=str(provider.pk),outcome="Waiting for customer",
                      cost="0",payer="Other",reason="Awaiting confirmation"),power)
        provider.refresh_from_db()
        self.assertEqual(provider.state,"Waiting")
        self.assertEqual(provider.service.expected_cents,4800)
        self.assertEqual(provider.service.payer,"Unknown")

    def test_scheduler_catches_up_and_revalidates(self):
        from .renewals import alerts
        endpoint(self.data,self.actor)
        provider = RenewalDecision.objects.get(coverage=None)
        original = Notification.objects.get(source_id=provider.pk)
        later = timezone.now()+timedelta(days=13)
        for _ in range(4):
            run(later,limit=1)
        self.assertEqual(Notification.objects.filter(source_id=provider.pk).count(),2)
        self.assertTrue(delivery_state(original,later)["resolution"])
        self.assertEqual(alerts(later)[0]["priority"],"Critical")
        self.assertEqual(Notification.objects.filter(source_id=provider.pk,kind="overdue").count(),1)
        self.site.customer.status = "Do Not Engage"
        self.site.customer.save()
        notice = Notification.objects.get(source_id=provider.pk,kind="overdue")
        self.assertTrue(delivery_state(notice,later)["resolution"])

    def test_notification_and_customer_boundaries(self):
        from notifications.center import serialize, _valid_path
        endpoint(self.data,self.actor)
        provider = RenewalDecision.objects.get(coverage=None)
        notice = Notification.objects.get(source_id=provider.pk)
        self.assertEqual(serialize(notice)["nextAction"]["url"],
                         f"/websites/{self.site.pk}?decision={provider.pk}")
        self.assertFalse(_valid_path(notice.target+"&next=https://example.org"))
        self.client.force_login(self.actor)
        customer = self.site.customer
        target = Customer.objects.create(name="Survivor",kind="Business",status="Client")
        result = self.client.post(f"/api/customers/{target.pk}/merge",
            dict(source=customer.reference,action="preview",version=target.version),
            content_type="application/json",secure=True)
        self.assertEqual(result.status_code,409)
        result = self.client.patch(f"/api/customers/{customer.pk}",
            dict(data=dict(status="Archived"),version=customer.version),
            content_type="application/json",secure=True)
        self.assertEqual(result.status_code,409)
        self.client.logout()
        self.assertEqual(self.client.get("/api/notifications",secure=True).status_code,403)

    def test_protected_revisions_and_coverage_pair(self):
        from django.db import DatabaseError, transaction
        from .models import RenewalCheckpoint
        endpoint(self.data,self.actor)
        other = ProviderService.objects.create(category="Hosting",resource="Other")
        coverage = RenewalDecision.objects.exclude(coverage=None).get().coverage
        with self.assertRaises(DatabaseError), transaction.atomic():
            RenewalDecision.objects.create(service=other,coverage=coverage,cycle=1,due=today())
        with self.assertRaises(DatabaseError), transaction.atomic():
            TermRevision.objects.update(evidence="changed")
        with self.assertRaises(DatabaseError), transaction.atomic():
            RenewalCheckpoint.objects.all().delete()

    def test_gallery(self):
        from .api import websites
        endpoint(self.data,self.actor)
        row = websites(dict(attention="soon", responsibility="Jasper"))["items"][0]
        self.assertEqual((row["days"],row["obligation"]),(12,"Hosting"))
        self.assertFalse(websites(dict(attention="overdue"))["items"])

    def test_discontinuing_customer_promise_keeps_provider_open(self):
        endpoint(self.data,self.actor)
        promise = RenewalDecision.objects.get(coverage__isnull=False)
        endpoint(dict(action="reviewRenewal",decision=str(promise.pk),site=str(self.site.pk),
                      service=str(promise.service_id),version=1,intent=str(uuid4()),
                      evidence="Promise ended by agreement",outcome="Discontinued"),self.actor)
        self.assertEqual(ProviderService.objects.get().state,"Active")
        self.assertEqual(RenewalDecision.objects.exclude(state="Resolved").get().coverage,None)

    def test_hold_and_restore_without_repeating_delivery(self):
        endpoint(self.data,self.actor)
        provider=RenewalDecision.objects.get(coverage=None)
        for i,outcome in enumerate(("On hold","Resume","Corrected","Corrected")):
            endpoint(dict(action="reviewRenewal",intent=str(uuid4()),site=str(self.site.pk),
                          version=i+1,decision=str(provider.pk),service=str(provider.service_id),
                          outcome=outcome,evidence="Corrected deadline",renewal="",expires="",
                          cancellation=str(self.due+timedelta(days=1 if i==2 else 0))),self.actor)
        notice=Notification.objects.get(source_id=provider.pk,resolved_at=None)
        self.assertFalse(delivery_state(notice,timezone.now())["resolution"])
        self.assertEqual(provider.renewalcheckpoint_set.count(),2)

    def test_shared_transfer_preserves_remaining_provider_work(self):
        other = Website.objects.create(customer=Customer.objects.create(
            name="Other",kind="Business",status="Client"),name="Other",domain="other.example.org",platform="Static")
        self.data["sites"].append(dict(id=str(other.pk)))
        endpoint(self.data,self.actor)
        service = ProviderService.objects.get()
        provider = RenewalDecision.objects.get(coverage=None)
        endpoint(dict(action="endCoverage",site=str(other.pk),service=str(service.pk),version=1,
                      intent=str(uuid4()),outcome="Transferred",evidence="Transfer verified"),self.actor)
        self.assertEqual(service.coverage_set.filter(ended=None).get().site_id,self.site.pk)
        self.assertEqual(RenewalDecision.objects.get(coverage=None).pk,provider.pk)
        self.assertEqual(Notification.objects.filter(source_id=provider.pk).count(),1)


from django.test import TransactionTestCase


class ConcurrentRenewals(TransactionTestCase):
    def concurrent(self, call):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections
        barrier = Barrier(2)
        def invoke(index):
            try:
                barrier.wait(timeout=10)
                return call(index)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as workers:
            return list(workers.map(invoke,range(2)))

    def test_probe_single_flight_and_changed_domain(self):
        from .api import foreground_check
        from unittest.mock import patch
        from threading import Event
        from concurrent.futures import ThreadPoolExecutor
        from django.db import connections
        from rest_framework.exceptions import ValidationError

        customer=Customer.objects.create(name="Lab",kind="Business",status="Client")
        site=Website.objects.create(customer=customer,name="Test",domain="meadow-demo.org",lifecycle="Live",platform="Static")
        data=dict(id=str(site.pk),domain=site.domain,version=site.version,refresh=True)
        started,finish=Event(),Event()
        def transport(host):
            started.set()
            self.assertTrue(finish.wait(8))
            return {"status":204}
        def first():
            try:
                return foreground_check(data)
            finally:
                connections.close_all()
        with patch("projects.api.test_site",side_effect=transport) as probe, ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(first)
            self.assertTrue(started.wait(5))
            try:
                self.assertEqual(foreground_check(data).data["category"],"busy")
                Website.objects.filter(pk=site.pk).update(domain="changed.example.org",version=2)
            finally:
                finish.set()
            with self.assertRaises(ValidationError):
                pending.result()
            self.assertEqual(probe.call_count,1)

    def test_registration_and_scheduler_races(self):
        from .api import manage_site
        from foundation.policy import Conflict
        from .models import RenewalCheckpoint, Coverage

        actor = User.objects.create_superuser("owner")
        customer = Customer.objects.create(name="Studio",kind="Business",status="Client")
        def register(i):
            data = dict(customer=str(customer.pk),intent=str(uuid4()),domain=["Example.org","example.org"][i],
                        siteName="Studio",platform="Static")
            try:
                manage_site(data,actor,"registerSite")
                return True
            except Conflict:
                return False
        self.assertEqual(sum(self.concurrent(register)),1)
        service = ProviderService.objects.create(category="Hosting",resource="Plan",state="Active")
        Coverage.objects.create(service=service,site=Website.objects.get())
        RenewalDecision.objects.create(service=service,cycle=1,due=today(),next_check=today())
        self.concurrent(lambda i:run())
        self.assertEqual(RenewalCheckpoint.objects.count(),1)
        self.assertEqual(Notification.objects.filter(source_type="renewal").count(),1)


class SchedulerRecovery(TestCase):
    def test_multiple_batches_and_retry(self):
        from .models import Coverage, RenewalCheckpoint
        from core.platform.health import renewal_facts
        site = Website.objects.create(customer=Customer.objects.create(
            name="One",kind="Business",status="Client"),name="One",domain="one.example.org",platform="Static")
        for i in range(5):
            service = ProviderService.objects.create(category="Hosting",resource="Plan",state="Active")
            if i:
                Coverage.objects.create(service=service,site=site)
            RenewalDecision.objects.create(service=service,cycle=1,due=today(),next_check=today()-timedelta(days=5-i))
        for _ in range(3):
            run(limit=2)
        self.assertEqual(RenewalCheckpoint.objects.count(),4)
        self.assertEqual(renewal_facts()["renewal_failures"],1)
        failed = RenewalDecision.objects.get(failures=1)
        Coverage.objects.create(service=failed.service, site=site)
        run(failed.retry_at+timedelta(seconds=1))
        self.assertEqual(renewal_facts()["renewal_failures"],0)
        self.assertEqual(RenewalCheckpoint.objects.count(),5)

    def test_dst_local_days(self):
        from datetime import datetime, UTC
        from zoneinfo import ZoneInfo
        from unittest.mock import patch
        from .models import Coverage, RenewalCheckpoint
        site = Website.objects.create(customer=Customer.objects.create(
            name="One",kind="Business",status="Client"),name="One",domain="one.example.org",platform="Static")
        service = ProviderService.objects.create(category="Hosting",resource="Plan",state="Active")
        Coverage.objects.create(service=service,site=site)
        RenewalDecision.objects.create(service=service,cycle=1,due=date(2027,3,14),next_check=date(2027,3,13))
        with patch("projects.renewals.zone",return_value=ZoneInfo("America/New_York")):
            for day,hour in [(14,4),(14,5),(14,7),(15,3),(15,4)]:
                run(datetime(2027,3,day,hour,tzinfo=UTC))
        self.assertEqual(list(RenewalCheckpoint.objects.order_by("created").values_list("band",flat=True)),[7,0,-1])
