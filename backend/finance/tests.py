from datetime import date, datetime, UTC, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo
from django.test import SimpleTestCase

from .calculations import summarize, evidence, occurrence, local_time, seconds_in_period


class Evidence(SimpleTestCase):
    def test_snapshot_is_never_a_cash_date(self):
        checked = datetime(2028,2,3,tzinfo=UTC)
        job = SimpleNamespace(identity="invoice",checked=checked,subject="project",target="project",
                              problem="",failures=0,stream_id="stream",snapshot_id="snapshot")
        data = {"kind":"invoice","purpose":"deposit"}
        facts = dict(applied={"payment":20000},state="paid",total=20000,
                     paymentTimes={"payment":"2028-01-01"})
        row = (data,facts,job)
        result = evidence("account",[row,row],{},checked)
        self.assertEqual(result["undated"],20000)
        self.assertIsNone(result["collections"])
        self.assertEqual(result["oldest"],checked)
        self.assertEqual(result["payments"][0]["project"],"project")
        self.assertIsNone(evidence("account",[(data,dict(facts,trial=True),job)],{},checked)["undated"])
        changed = (data,dict(facts,applied={"payment":18000}),job)
        self.assertIsNone(evidence("account",[row,changed],{},checked)["undated"])
        job.subject="opportunity"
        result=evidence("account",[row],{"project":["a","b"]},checked)
        self.assertIsNone(result["payments"][0]["project"])
        self.assertIn("allocation_review",result["reasons"])

    def test_financial_reference(self):
        costs = 1299+4800+1445
        self.assertEqual(summarize(40000,costs,28800),dict(contribution=32456,margin="81.14",hourly=4057))
        self.assertEqual(summarize(40000,costs+2000,28800)["contribution"],30456)
        self.assertEqual(summarize(35000,costs,28800)["hourly"],3432)
        self.assertEqual(summarize(35000,costs,28800)["contribution"],27456)
        self.assertEqual(summarize(20000,costs,0)["contribution"],12456)
        self.assertEqual(summarize(20000,0,0)["contribution"],20000)
        self.assertEqual(summarize(40000,1445,0)["contribution"],38555)
        self.assertEqual(summarize(10000,11000,7200),dict(contribution=-1000,margin="-10.00",hourly=-500))
        self.assertIsNone(summarize(0,1000,3600)["margin"])
        self.assertIsNone(summarize(10,0,0)["hourly"])
        self.assertIsNone(summarize(None,10,600)["contribution"])
        self.assertIsNone(summarize(10,0,600,running=True)["hourly"])

    def test_anchors_and_dst(self):
        anchor=date(2027,1,31)
        self.assertEqual(occurrence(anchor,1,1),date(2027,2,28))
        self.assertEqual(occurrence(anchor,1,2),date(2027,3,31))
        self.assertEqual(occurrence(date(2024,2,29),12,4),date(2028,2,29))
        z=ZoneInfo("America/New_York")
        start=local_time("2027-03-14T01:30",z)
        end=local_time("2027-03-14T03:30",z)
        self.assertEqual((end-start).total_seconds(),3600)
        for text in ("2027-03-14T02:30","2027-11-07T01:30"):
            with self.assertRaises(ValueError):
                local_time(text,z)
        self.assertEqual(local_time("2027-11-07T01:30",z,1)-local_time("2027-11-07T01:30",z,0),timedelta(hours=1))
        start=local_time("2027-01-31T23:30",z)
        end=local_time("2027-02-01T01:00",z)
        self.assertEqual(seconds_in_period(start,end,anchor,date(2027,2,1),z),1800)
        self.assertEqual(seconds_in_period(start,end,date(2027,2,1),date(2027,3,1),z),3600)
