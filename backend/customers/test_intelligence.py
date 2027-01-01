from datetime import date, timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from django.utils.timezone import now
from .models import Customer
from .financial import reconcile


class Intelligence(TestCase):
    def setUp(self):
        self.customer=Customer.objects.create(name="Sample",kind="Business",status="Client")
        self.owner=User.objects.create_superuser("owner")
        self.client.force_login(self.owner)
        self.url="/api/customers/"+str(self.customer.pk)+"/intelligence"

    def test_invoice_reconciliation(self):
        day=date(2028,1,12)
        a=dict(key="a",total=425000,applied={"deposit":400000},state="partially_paid",
               checked=now(),due=day-timedelta(days=1),customer="a",title="First",url="/",kind="invoice")
        b=dict(a,key="b",total=420000,applied={"final":395000},due=day)
        result=reconcile([a,b,a],"a",day)
        self.assertEqual([result[k] for k in ("invoiced","applied","outstanding","pastDue")],[845000,795000,50000,25000])
        self.assertIsNone(reconcile([dict(a,due=None)],"a",day)["pastDue"])
        for broken in [dict(b,customer="b"),dict(b,stale=True),dict(b,applied={"id":500000}),
                       dict(b,state="voided"),dict(b,trial=True),dict(b,adjustments=400),
                       dict(b,applied={"deposit":1000}),dict(b,state="disputed")]:
            self.assertIn(reconcile([a,broken],"a",day)["outstanding"],(None,25000))
            self.assertGreater(reconcile([a,broken],"a",day)["excluded"],0)
        self.assertIsNone(reconcile([a,dict(a,total=5)],"a",day)["invoiced"])

    def test_finance_is_private(self):
        from core.test_accounts import operator
        result=self.client.get(self.url+'?panel=financial',secure=True)
        self.assertEqual(result.status_code,200)
        self.assertIsNone(result.json()["invoiced"])
        self.client.force_login(operator("power"))
        self.assertEqual(self.client.get(self.url+'?panel=financial',secure=True).status_code,200)
        result=self.client.get(self.url,secure=True)
        self.assertEqual(result.status_code,200)
        for key in (b"invoiced",b"applied",b"financial",b"expense"):
            self.assertNotIn(key,result.content)

    def test_mixed_profile_paging_and_query_budget(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from .models import Opportunity
        from projects.models import Website, Project
        from configuration.calendar import today
        customer=self.customer
        other=Customer.objects.create(name="Other",kind="Business",status="Client")
        Opportunity.objects.create(customer=other,name="Foreign",stage="Consultation",follow_up=today())
        Project.objects.create(customer=customer,name="Studio",kind="Infrastructure",details={"checklist":[{"done":True},{"done":False}]})

        def sample(n):
            Website.objects.bulk_create([Website(customer=customer,domain=f"sample{n}-{i}.example.org",platform="Static") for i in range(n)])
            Opportunity.objects.bulk_create([Opportunity(customer=customer,name=f"Approval {n}-{i}",stage="Consultation",follow_up=today()) for i in range(n)])
            with CaptureQueriesContext(connection) as queries:
                summary=self.client.get(self.url,secure=True).json()
                previews=self.client.get(self.url+"?panel=environment",secure=True).json()
                self.assertEqual(len(previews["websites"]),min(n,3))
                first=self.client.get(self.url+'?panel=commitments',secure=True).json()
            self.assertEqual(summary["projects"][0]["done"],1)
            self.assertEqual(summary["maintenance"]["total"],first["count"])
            self.assertNotIn("Foreign",str(first))
            return len(queries),first
        small,_=sample(1)
        large,first=sample(99)
        self.assertLessEqual(large,small)
        self.assertEqual(first["count"],100)
        ids={row["id"] for row in first["items"]}
        for page in range(2,6):
            result=self.client.get(self.url+f'?panel=commitments&party=Jasper&page={page}',secure=True).json()
            ids.update(row["id"] for row in result["items"])
        self.assertEqual(len(ids),100)
        print("Customer summary and commitments queries (1, 100)",small,large)

    def test_customer_share_and_credit_use_current_allocations(self):
        from projects.models import Project
        from finance.models import Expense,Allocation
        from configuration.calendar import today
        other=Customer.objects.create(name="Second",kind="Business",status="Client")
        a,b=[Project.objects.create(customer=c,name=c.name,kind="Infrastructure") for c in (self.customer,other)]
        shared=Expense.objects.create(reference="Expense one",vendor="Shared",category="Hosting",
                                      cents=4800,status="Posted",paid=today())
        credit=Expense.objects.create(reference="Credit",vendor="Shared",category="Hosting",
                                      cents=600,status="Posted",paid=today(),credit=shared)
        for expense,project,cents in [(shared,a,3000),(shared,b,1200),(credit,a,600)]:
            Allocation.objects.create(expense=expense,revision=1,cents=cents,project=project)
        result=self.client.get(self.url+"?panel=financial&section=costs",secure=True).json()
        self.assertEqual(result["allocated"],2400)
        self.assertEqual(result["trend"][0]["cents"],2400)
        self.assertEqual(sorted(s["amount"] for s in result["costs"]),[-600,3000])
        self.assertNotIn("Second",str(result))

    def test_eligible_provider_evidence_through_api(self):
        from unittest.mock import patch
        from types import SimpleNamespace as Object
        from uuid import uuid4
        floor=now()-timedelta(days=100)
        stream=Object(eligible_from=floor,pk=uuid4())
        checked=now()
        def source(account,kind,purposes,scope):
            job=Object(snapshot=Object(created=checked,stream_id=account.pk),checked=checked,
                       failures=0,problem="",identity="one",subject="project",target=uuid4())
            binding={"customer":str(self.customer.pk)}
            facts=dict(created=checked.isoformat(),state="paid" if kind=="invoice" else "accepted",total=500,applied={"one":500})
            return [(binding,facts,job)]*2,None,0
        with patch("customers.financial.configuration",return_value=(None,stream)),patch(
                "customers.financial._provider_records",side_effect=source):
            result=self.client.get(self.url+"?panel=financial",secure=True).json()
            self.assertEqual((result["applied"],result["outstanding"],result["quoteCount"]),(500,0,1))
            self.assertEqual(result["invoices"][0]["applications"],[500])
            checked-=timedelta(hours=1)
            result=self.client.get(self.url+"?panel=financial",secure=True).json()
            self.assertIsNone(result["applied"])
            self.assertEqual(result["quoteCount"],0)

    def test_work_index_filters_before_paging(self):
        from projects.models import Project
        from .models import Location
        place=Location.objects.create(customer=self.customer,name="Gallery",address="Fictional")
        for i in range(22):
            Project.objects.create(customer=self.customer,kind="Infrastructure",name=f"Studio {i}",
                                   location=place if i==1 else None,status="Completed")
        url=self.url+"?panel=work"
        self.assertEqual(len(self.client.get(url+"&page=2",secure=True).json()["items"]),2)
        self.assertEqual(self.client.get(url+f"&place={place.pk}",secure=True).json()["count"],1)
        self.assertEqual(self.client.get(url+f"&place={self.customer.pk}",secure=True).status_code,400)
