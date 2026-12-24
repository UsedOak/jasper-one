import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from . import rules as r


def pinned(zone="America/New_York", week=None, holidays=None):
    return r.validate_calendar(
        {
            "settings": None,
            "timezone": zone,
            "week": week
            or {day: [{"start": "09:00", "end": "17:00"}] for day in r.WEEKDAYS},
            "holidays": holidays or [],
        }
    )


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


class PinnedCalendar(unittest.TestCase):
    def test_calendar_days_and_business_days_across_dst(self):
        cal = pinned()
        start = r.local("2026-03-06T10:00", calendar=cal)

        def delta(unit, amount, day=None, calendar=None):
            at = day or start
            cfg = {"unit": unit, "amount": amount, "anchor": "Event", "holidays": []}
            return (r.due(cfg, at, calendar=calendar or cal) - at) / timedelta(hours=1)

        self.assertEqual(delta("Calendar days", 3), 71)
        self.assertEqual(delta("Weeks", 1), 167)
        self.assertEqual(delta("Business days", 1), 71)
        evening = r.local("2026-03-06T18:00", calendar=cal)
        rolled = r.due(
            {"unit": "Business days", "amount": 1, "anchor": "Event", "holidays": []},
            evening,
            calendar=cal,
        )
        self.assertEqual(r.local_text(rolled, cal), "2026-03-10T09:00-04:00")
        holiday = pinned(holidays=["2026-03-09"])
        self.assertEqual(
            r.local_text(
                r.due(
                    {
                        "unit": "Business days",
                        "amount": 1,
                        "anchor": "Event",
                        "holidays": [],
                    },
                    start,
                    calendar=holiday,
                ),
                holiday,
            ),
            "2026-03-10T10:00-04:00",
        )

    def test_dst_gaps_overlaps_and_other_zone(self):
        cal = pinned()
        with self.assertRaises(ValueError):
            r.local("2026-03-08T02:30", calendar=cal)
        earlier = r.local("2026-11-01T01:30", calendar=cal)
        self.assertEqual(earlier.hour, 5)
        berlin = pinned("Europe/Berlin")
        start = r.local("2026-03-27T10:00", calendar=berlin)
        due = r.due(
            {"unit": "Business days", "amount": 1, "anchor": "Event", "holidays": []},
            start,
            calendar=berlin,
        )
        self.assertEqual((due - start) / timedelta(hours=1), 71)
        self.assertEqual(r.local_text(due, berlin), "2026-03-30T10:00+02:00")
        with self.assertRaises(ValueError):
            r.local("2026-03-29T02:30", calendar=berlin)
        resolved = r._resolve_local(
            ZoneInfo("America/New_York"), datetime(2026, 3, 8, 2, 30)
        )
        self.assertEqual(resolved.strftime("%H:%M"), "03:00")
        self.assertEqual(resolved.utcoffset(), timedelta(hours=-4))

    def test_calendar_and_escalation_validation(self):
        good = pinned()
        self.assertEqual(r.validate_calendar(good), good)
        for broken in (
            {**good, "timezone": "Mars/Phobos"},
            {**good, "week": {}},
            {**good, "week": {**good["week"], "mon": [{"start": "17:00", "end": "09:00"}]}},
            {**good, "week": {**good["week"], "mon": [{"start": "09:00", "end": "12:00"}, {"start": "11:00", "end": "13:00"}]}},
            {**good, "holidays": ["2026-01-01", "2026-01-01"]},
            {"timezone": "UTC"},
        ):
            with self.assertRaises(ValueError):
                r.validate_calendar(broken)
        for escalation, valid in (
            ({"unit": "Hours", "amount": 1, "anchor": "Deadline"}, True),
            ({"unit": "Business days", "amount": 3660, "anchor": "Activation"}, True),
            ({"unit": "Hours", "amount": 0, "anchor": "Deadline"}, False),
            ({"unit": "Hours", "amount": 1, "anchor": "Event"}, False),
            ({"unit": "Weeks", "amount": 1, "anchor": "Deadline"}, False),
            ({"unit": "Hours", "amount": True, "anchor": "Deadline"}, False),
            ({"unit": "Hours", "amount": 3661, "anchor": "Deadline"}, False),
        ):
            if valid:
                self.assertEqual(r.validate_escalation(escalation), escalation)
            else:
                with self.assertRaises(ValueError):
                    r.validate_escalation(escalation)
        deadline = datetime(2026, 3, 6, 15, 0, tzinfo=r.UTC)
        config = {"escalation": {"unit": "Hours", "amount": 2, "anchor": "Deadline"}}
        self.assertEqual(
            r.escalation_due(config, deadline, calendar=pinned()),
            deadline + timedelta(hours=2),
        )
        config = {"escalation": {"unit": "Business days", "amount": 1, "anchor": "Deadline"}}
        self.assertEqual(
            r.escalation_due(config, deadline, calendar=pinned()),
            r.local("2026-03-09T10:00", calendar=pinned()),
        )
        self.assertIsNone(
            r.escalation_due(
                {"escalation": {"unit": "Hours", "amount": 1, "anchor": "Activation"}},
                deadline,
                None,
                calendar=pinned(),
            )
        )

    def test_simulation_levels_and_parallel_conditions(self):
        calendar = pinned()
        raw = spec(
            outcome("domain", condition="Needs domain"),
            outcome("hosting", condition="Needs hosting"),
            outcome("both", condition="Always", unit="Hours", amount=2,
                    escalation={"unit": "Hours", "amount": 1, "anchor": "Deadline"}),
        )
        raw["calendar"] = calendar
        parsed = r.validate(raw)
        occurred = datetime(2026, 3, 6, 15, 0, tzinfo=r.UTC)
        for domain, hosting, expected in (
            (True, True, {"both"}),
            (True, False, {"hosting", "both"}),
            (False, True, {"domain", "both"}),
            (False, False, {"domain", "hosting", "both"}),
        ):
            rows = r.plan(parsed, {"domain": domain, "hosting": hosting}, occurred, occurred)
            ready = {row["config"]["key"] for row in rows if row["state"] == "Ready"}
            skipped = {row["config"]["key"] for row in rows if row["state"] == "Skipped"}
            self.assertEqual(ready, expected)
            self.assertEqual(ready | skipped, {"domain", "hosting", "both"})
        rows = r.plan(parsed, {"domain": True, "hosting": True}, occurred, occurred)
        both = next(row for row in rows if row["config"]["key"] == "both")
        self.assertEqual(both["deadline_local"], "2026-03-06T12:00-05:00")
        self.assertEqual(both["escalation_local"], "2026-03-06T13:00-05:00")
        self.assertIsNone(both["skipped_reason"])
        self.assertEqual(both["dependencies"], [])
        with self.assertRaises(ValueError):
            r.validate({**raw, "rows": [outcome("bad", escalation={"unit": "Hours", "amount": 0, "anchor": "Deadline"})]})
        with self.assertRaises(ValueError):
            r.validate({**raw, "calendar": {**calendar, "timezone": "Mars/Phobos"}})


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
