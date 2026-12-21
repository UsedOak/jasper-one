import unittest
from datetime import timedelta
from . import rules as r


def outcome(key, **kw):
    return dict(dict(key=key, title=key, unit="Immediately", amount=1, type="Action",
        condition="Always", priority="High", party="Operator", criteria="Manual",
        anchor="Activation", deps=[]), **kw)


def spec(*rows, trigger="Work requested"):
    return r.validate(dict(module="Projects", category="Any", trigger=trigger,
        condition="Always", name="Synthetic", enabled=True, rows=list(rows)))


class Calendar(unittest.TestCase):
    def test_dst(self):
        at=r.local("2026-03-06T10:00")
        def delta(unit,n,holidays=None):
            cfg=outcome("x",unit=unit,amount=n,anchor="Event",holidays=holidays or [])
            return (r.due(cfg,at)-at)/timedelta(hours=1)
        self.assertEqual(delta("Hours",72),72)
        self.assertEqual(delta("Calendar days",3),71)
        self.assertEqual(delta("Business days",1),71)
        self.assertEqual(delta("Business days",1,["2026-03-09"]),95)
        self.assertEqual(delta("Weeks",1),167)
        with self.assertRaises(ValueError):r.local("2026-03-08T02:30")
        self.assertEqual(r.timing(at,at),"Due immediately")
        self.assertEqual(r.timing(at,at+timedelta(seconds=1)),"Overdue")

    def test_cycle(self):
        with self.assertRaises(ValueError):spec(outcome("bad",deps=["bad"]))
        with self.assertRaises(ValueError):
            r.cycles([spec(outcome("a",type="Event",title="Preview ready"),trigger="Preview ready")])
        with self.assertRaises(ValueError):spec(outcome("bad",type="Event",title="Deposit verified"))

    def test_parallel(self):
        cfg=spec(outcome("a",condition="Needs domain"),outcome("b",condition="Needs hosting"),
            outcome("c",anchor="Event",unit="Hours",amount=72,priority="Standard"))
        occurred=r.local("2026-11-01T00:20")
        now=occurred+timedelta(hours=5)
        a,b,c=r.plan(cfg,dict(domain=True,hosting=False),occurred,now)
        self.assertEqual((a["state"],b["deadline"],c["deadline"]),("Skipped",now,occurred+timedelta(hours=72)))
        self.assertEqual(c["config"]["priority"],"Standard")


class KickoffTemplate(unittest.TestCase):
    def test_only_internal_actions_and_valid_deposits(self):
        base = {**spec(outcome("plan")), "category": "Website", "trigger": r.KICKOFF}
        settings = {"percent": 25, "platform": "Static"}
        valid = {**base, "kickoff": settings}
        self.assertEqual(r.validate(valid)["kickoff"], settings)
        for percent in (0, -1, 101, True, 0.5, "25"):
            with self.assertRaises(ValueError):
                r.validate({**valid, "kickoff": {**settings, "percent": percent}})
        for override in (
            {"category": "Infrastructure"}, {"category": "Any"},
            {"rows": [outcome("plan", party="Customer")]},
            {"rows": [outcome("plan", criteria="Deposit verified")]},
            {"rows": [outcome("Preview ready", type="Event")]},
        ):
            with self.assertRaises(ValueError):
                r.validate({**valid, **override})
