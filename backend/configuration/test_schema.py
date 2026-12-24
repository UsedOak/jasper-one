import copy
import json
import math
import unittest

from configuration import schema as S


class SchemaValidation(unittest.TestCase):
    def setUp(self):
        self.doc = S.seed_document()

    def broken(self, mutate):
        doc = copy.deepcopy(self.doc)
        mutate(doc)
        return doc

    def test_seed_matches_current_behavior(self):
        doc = self.doc
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["business"]["display_name"], "Jasper IT Solutions")
        self.assertEqual(
            doc["locale"],
            {"timezone": "America/New_York", "currency": "USD", "locale": "en-US"},
        )
        self.assertEqual(doc["branding"], {"accent": "default"})
        for day in S.WEEKDAYS:
            self.assertEqual(
                doc["hours"]["week"][day], [{"start": "00:00", "end": "24:00"}]
            )
        self.assertEqual(doc["hours"]["holidays"], [])
        self.assertEqual(doc["defaults"]["terms"], "")
        self.assertIsNone(doc["defaults"]["deposit_percent"])
        self.assertIsNone(doc["defaults"]["quote_validity_days"])
        self.assertTrue(all(v is None for v in doc["defaults"]["pricing"].values()))
        self.assertEqual(
            {k: v["prefix"] for k, v in doc["numbering"].items()}, S.SEED_PREFIXES
        )
        self.assertTrue(all(v["min_width"] == 6 for v in doc["numbering"].values()))
        self.assertEqual(doc["categories"], [])
        self.assertEqual(doc["tags"], [])
        self.assertEqual(doc["fields"], [])
        self.assertEqual(doc["preview_policy"]["base_domain"], "projects.example.test")
        self.assertEqual(S.digest(S.validate_document(doc)), S.digest(doc))

    def test_unknown_and_missing_keys_fail(self):
        for doc in (
            self.broken(lambda d: d.update(extra=True)),
            self.broken(lambda d: d["business"].update(extra="x")),
            self.broken(lambda d: d["locale"].update(extra="x")),
            self.broken(lambda d: d.pop("hours")),
            self.broken(lambda d: d["branding"].update(logo="x")),
        ):
            with self.assertRaises(ValueError):
                S.validate_document(doc)

    def test_schema_and_locale_rules(self):
        for value in (2, True, "1", None):
            with self.assertRaises(ValueError):
                S.validate_document(self.broken(lambda d, v=value: d.update(schema=v)))
        for zone in ("America/New_York", "Europe/Berlin", "Asia/Tokyo", "UTC"):
            doc = self.broken(lambda d, z=zone: d["locale"].update(timezone=z))
            self.assertEqual(S.validate_document(doc)["locale"]["timezone"], zone)
        for zone in ("Mars/Phobos", "", "America/New_York/Extra", 5):
            with self.assertRaises(ValueError):
                S.validate_document(
                    self.broken(lambda d, z=zone: d["locale"].update(timezone=z))
                )
        for currency in ("EUR", "usd", "", None):
            with self.assertRaises(ValueError):
                S.validate_document(
                    self.broken(lambda d, c=currency: d["locale"].update(currency=c))
                )
        with self.assertRaises(ValueError):
            S.validate_document(
                self.broken(lambda d: d["locale"].update(locale="en-GB"))
            )

    def test_business_identity_and_markup(self):
        doc = self.broken(
            lambda d: d["business"].update(
                legal_name="Jasper IT Solutions LLC",
                email="hello@example.test",
                phone="555-0100",
                website="jasper.example.test",
                address_lines=["1 Example Way", "Suite 2"],
            )
        )
        clean = S.validate_document(doc)
        self.assertEqual(clean["business"]["website"], "https://jasper.example.test")
        self.assertEqual(
            clean["business"]["address_lines"], ["1 Example Way", "Suite 2"]
        )
        for change in (
            {"display_name": "   "},
            {"display_name": "<b>Bad</b>"},
            {"email": "not-an-email"},
            {"website": "javascript:alert(1)"},
            {"website": "http://a"},
            {"phone": "555\n0100"},
            {"address_lines": ["x"] * 5},
            {"address_lines": [""]},
        ):
            with self.assertRaises(ValueError):
                S.validate_document(
                    self.broken(lambda d, c=change: d["business"].update(**c))
                )

    def test_accents_are_allowlisted_and_contrast_safe(self):
        for key in S.ACCENTS:
            doc = self.broken(lambda d, k=key: d["branding"].update(accent=k))
            self.assertEqual(S.validate_document(doc)["branding"]["accent"], key)
            preset = S.ACCENTS[key]
            self.assertGreaterEqual(S._contrast(preset["light"], S.LIGHT_SURFACE), 4.5)
            self.assertGreaterEqual(S._contrast(preset["dark"], S.DARK_SURFACE), 4.5)
        with self.assertRaises(ValueError):
            S.validate_document(
                self.broken(lambda d: d["branding"].update(accent="#000000"))
            )

    def test_hours_and_holidays(self):
        doc = self.broken(
            lambda d: d["hours"]["week"].update(
                mon=[
                    {"start": "08:00", "end": "12:00"},
                    {"start": "13:00", "end": "17:00"},
                ],
                sun=[],
            )
        )
        clean = S.validate_document(doc)
        self.assertEqual(clean["hours"]["week"]["sun"], [])
        self.assertEqual(len(clean["hours"]["week"]["mon"]), 2)
        doc = self.broken(
            lambda d: d["hours"].update(
                holidays=[
                    {"date": "2026-12-25", "label": "Holiday"},
                    {"date": "2026-01-01", "label": "New Year"},
                ]
            )
        )
        self.assertEqual(
            [h["date"] for h in S.validate_document(doc)["hours"]["holidays"]],
            ["2026-01-01", "2026-12-25"],
        )
        bad_week = [
            [{"start": "24:00", "end": "24:00"}],
            [{"start": "22:00", "end": "02:00"}],
            [{"start": "12:00", "end": "17:00"}, {"start": "08:00", "end": "11:00"}],
            [{"start": "08:00", "end": "12:00"}, {"start": "11:00", "end": "17:00"}],
            [
                {"start": "08:00", "end": "12:00"},
                {"start": "13:00", "end": "17:00"},
                {"start": "18:00", "end": "19:00"},
            ],
            [{"start": "8:00", "end": "17:00"}],
            [{"start": "08:00", "end": "25:00"}],
        ]
        for intervals in bad_week:
            with self.assertRaises(ValueError):
                S.validate_document(
                    self.broken(lambda d, v=intervals: d["hours"]["week"].update(mon=v))
                )
        bad_holidays = [
            [
                {"date": "2026-12-25", "label": "A"},
                {"date": "2026-12-25", "label": "B"},
            ],
            [{"date": "2026-02-30", "label": "Bad"}],
            [{"date": "2026-1-1", "label": "Bad"}],
            [{"date": "2026-01-01", "label": "<b>Bad</b>"}],
            [{"date": f"2026-01-{i:02d}", "label": ""} for i in range(1, 32)] * 5,
        ]
        for holidays in bad_holidays:
            with self.assertRaises(ValueError):
                S.validate_document(
                    self.broken(lambda d, v=holidays: d["hours"].update(holidays=v))
                )

    def test_numbering_rules_and_examples(self):
        doc = self.broken(
            lambda d: d["numbering"].update(customer={"prefix": "JOB", "min_width": 8})
        )
        clean = S.validate_document(doc)
        self.assertEqual(S.numbering_examples(clean)["customer"], "JOB-00000001")
        self.assertEqual(S.numbering_examples(clean)["project"], "PRJ-000001")
        for change in (
            {"prefix": "cus", "min_width": 6},
            {"prefix": "C", "min_width": 6},
            {"prefix": "1234", "min_width": 6},
            {"prefix": "JO7", "min_width": 6},
            {"prefix": "SYS", "min_width": 6},
            {"prefix": "CUSX", "min_width": 5},
            {"prefix": "CUSX", "min_width": 19},
            {"prefix": "CUSX", "min_width": True},
        ):
            with self.assertRaises(ValueError):
                S.validate_document(
                    self.broken(lambda d, c=change: d["numbering"].update(customer=c))
                )
        with self.assertRaises(ValueError):
            S.validate_document(
                self.broken(
                    lambda d: d["numbering"].update(
                        equipment={"prefix": "CUS", "min_width": 6}
                    )
                )
            )

    def test_categories_tags_and_fields(self):
        doc = self.broken(
            lambda d: d.update(
                categories=[
                    {
                        "key": "priority-service",
                        "scope": "service_ticket",
                        "label": "Priority service",
                        "archived": False,
                    },
                    {
                        "key": "priority-service",
                        "scope": "customer",
                        "label": "Priority customer",
                        "archived": False,
                    },
                ],
                tags=[
                    {
                        "key": "vip",
                        "scope": "customer",
                        "label": "VIP",
                        "archived": True,
                    }
                ],
                fields=[
                    {
                        "key": "site_notes",
                        "scope": "customer",
                        "label": "Site notes",
                        "type": "short_text",
                        "required": False,
                        "archived": False,
                        "constraints": {"max_length": 240},
                    },
                    {
                        "key": "visit_day",
                        "scope": "project",
                        "label": "Visit day",
                        "type": "date",
                        "required": True,
                        "archived": False,
                    },
                    {
                        "key": "tier",
                        "scope": "service_order",
                        "label": "Tier",
                        "type": "single_choice",
                        "required": False,
                        "archived": False,
                        "constraints": {"choices": ["Standard", "Priority"]},
                    },
                    {
                        "key": "hours_est",
                        "scope": "project",
                        "label": "Hours",
                        "type": "number",
                        "required": False,
                        "archived": False,
                        "constraints": {"min": 0, "max": 500},
                    },
                    {
                        "key": "on_site",
                        "scope": "project",
                        "label": "On site",
                        "type": "yes_no",
                        "required": False,
                        "archived": False,
                        "constraints": {},
                    },
                ],
            )
        )
        clean = S.validate_document(doc)
        self.assertEqual(len(clean["categories"]), 2)
        self.assertEqual(clean["fields"][0]["constraints"], {"max_length": 240})
        duplicate_cases = [
            (
                "categories",
                [
                    {
                        "key": "dup",
                        "scope": "customer",
                        "label": "One",
                        "archived": False,
                    },
                    {
                        "key": "dup",
                        "scope": "customer",
                        "label": "Two",
                        "archived": False,
                    },
                ],
            ),
            (
                "categories",
                [
                    {
                        "key": "one",
                        "scope": "customer",
                        "label": "Same",
                        "archived": False,
                    },
                    {
                        "key": "two",
                        "scope": "customer",
                        "label": "same",
                        "archived": False,
                    },
                ],
            ),
            (
                "categories",
                [
                    {
                        "key": "Bad Key",
                        "scope": "customer",
                        "label": "Bad",
                        "archived": False,
                    }
                ],
            ),
            (
                "categories",
                [{"key": "bad", "scope": "invoice", "label": "Bad", "archived": False}],
            ),
            (
                "tags",
                [{"key": "vip", "scope": "customer", "label": "VIP", "archived": "no"}],
            ),
            (
                "fields",
                [
                    {
                        "key": "f",
                        "scope": "customer",
                        "label": "F",
                        "type": "file",
                        "required": False,
                        "archived": False,
                    }
                ],
            ),
            (
                "fields",
                [
                    {
                        "key": "f",
                        "scope": "customer",
                        "label": "F",
                        "type": "single_choice",
                        "required": False,
                        "archived": False,
                    }
                ],
            ),
            (
                "fields",
                [
                    {
                        "key": "f",
                        "scope": "customer",
                        "label": "F",
                        "type": "single_choice",
                        "required": False,
                        "archived": False,
                        "constraints": {"choices": ["A", "a"]},
                    }
                ],
            ),
            (
                "fields",
                [
                    {
                        "key": "f",
                        "scope": "customer",
                        "label": "F",
                        "type": "number",
                        "required": False,
                        "archived": False,
                        "constraints": {"min": 5, "max": 1},
                    }
                ],
            ),
            (
                "fields",
                [
                    {
                        "key": "f",
                        "scope": "customer",
                        "label": "F",
                        "type": "number",
                        "required": False,
                        "archived": False,
                        "constraints": {"min": math.nan},
                    }
                ],
            ),
            (
                "fields",
                [
                    {
                        "key": "f",
                        "scope": "customer",
                        "label": "F",
                        "type": "short_text",
                        "required": False,
                        "archived": False,
                        "constraints": {"max_length": 2001},
                    }
                ],
            ),
            (
                "fields",
                [
                    {
                        "key": "f",
                        "scope": "customer",
                        "label": "F",
                        "type": "date",
                        "required": False,
                        "archived": False,
                        "constraints": {"max_length": 10},
                    }
                ],
            ),
        ]
        for section, value in duplicate_cases:
            with self.assertRaises(ValueError):
                S.validate_document(
                    self.broken(lambda d, s=section, v=value: d.update({s: v}))
                )

    def test_defaults_and_dependencies(self):
        doc = self.broken(
            lambda d: d.update(
                categories=[
                    {
                        "key": "priority",
                        "scope": "service_ticket",
                        "label": "Priority",
                        "archived": False,
                    }
                ],
            )
        )
        doc["defaults"]["service"].update(
            priority="High", category="priority", follow_up_days=7
        )
        doc["defaults"]["pricing"].update(
            labor_rate_cents=12500,
            after_hours_rate_cents=0,
            service_call_fee_cents=7500,
        )
        doc["defaults"].update(
            deposit_percent=25, quote_validity_days=30, terms="Plain terms text."
        )
        clean = S.validate_document(doc)
        self.assertEqual(clean["defaults"]["service"]["category"], "priority")
        bad_defaults = [
            {
                "service": {
                    "priority": "Urgent",
                    "category": None,
                    "follow_up_days": None,
                }
            },
            {
                "service": {
                    "priority": None,
                    "category": "missing",
                    "follow_up_days": None,
                }
            },
            {"service": {"priority": None, "category": None, "follow_up_days": -1}},
            {
                "pricing": {
                    "labor_rate_cents": -1,
                    "after_hours_rate_cents": None,
                    "service_call_fee_cents": None,
                }
            },
            {
                "pricing": {
                    "labor_rate_cents": 1.5,
                    "after_hours_rate_cents": None,
                    "service_call_fee_cents": None,
                }
            },
            {
                "pricing": {
                    "labor_rate_cents": True,
                    "after_hours_rate_cents": None,
                    "service_call_fee_cents": None,
                }
            },
            {"deposit_percent": 0},
            {"deposit_percent": 101},
            {"quote_validity_days": 0},
            {"quote_validity_days": 366},
            {"terms": "<script>alert(1)</script>"},
            {"terms": "x" * 10001},
        ]
        for change in bad_defaults:
            doc = self.broken(lambda d, c=change: d["defaults"].update(c))
            if "service" in change:
                doc["categories"] = [
                    {
                        "key": "priority",
                        "scope": "service_ticket",
                        "label": "Priority",
                        "archived": False,
                    }
                ]
            with self.assertRaises(ValueError):
                S.validate_document(doc)
        archived_default = self.broken(
            lambda d: d.update(
                categories=[
                    {
                        "key": "priority",
                        "scope": "service_ticket",
                        "label": "Priority",
                        "archived": True,
                    }
                ],
            )
        )
        archived_default["defaults"]["service"]["category"] = "priority"
        with self.assertRaises(ValueError):
            S.validate_document(archived_default)

    def test_preview_policy_is_local_and_reserved(self):
        doc = self.broken(
            lambda d: d.update(
                preview_policy={
                    "base_domain": "dev.example.org",
                    "target_pattern": "{slug}.dev.example.org",
                }
            )
        )
        self.assertEqual(
            S.validate_document(doc)["preview_policy"]["base_domain"], "dev.example.org"
        )
        for policy in (
            {
                "base_domain": "preview.example.com",
                "target_pattern": "{slug}.preview.example.com",
            },
            {
                "base_domain": "projects.example.test",
                "target_pattern": "fixed.example.test",
            },
            {
                "base_domain": "bad..example.test",
                "target_pattern": "{slug}.bad..example.test",
            },
            {
                "base_domain": "Projects.example.test",
                "target_pattern": "{slug}.Projects.example.test",
            },
        ):
            with self.assertRaises(ValueError):
                S.validate_document(
                    self.broken(lambda d, p=policy: d.update(preview_policy=p))
                )

    def test_portable_export_and_import_shape(self):
        doc = self.broken(
            lambda d: d.update(
                categories=[
                    {
                        "key": "priority",
                        "scope": "service_ticket",
                        "label": "Priority",
                        "archived": False,
                    }
                ],
            )
        )
        doc["defaults"]["service"]["category"] = "priority"
        exported = S.portable_export(doc)
        self.assertEqual(exported["format"], S.EXPORT_FORMAT)
        self.assertEqual(exported["schema"], 1)
        self.assertNotIn("preview_policy", exported)
        for section in S.PORTABLE_SECTIONS:
            self.assertIn(section, exported)
        text = S.export_json(doc)
        self.assertNotIn("projects.example.test", text)
        self.assertNotIn("preview_policy", text)
        roundtrip = S.validate_export(json.loads(text))
        self.assertEqual(roundtrip["business"], exported["business"])
        self.assertEqual(roundtrip["numbering"], exported["numbering"])
        self.assertNotIn("uuid", text.lower())
        bad = []
        broken = S.portable_export(doc)
        broken["extra"] = True
        bad.append(broken)
        broken = S.portable_export(doc)
        broken.pop("hours")
        bad.append(broken)
        broken = S.portable_export(doc)
        broken["format"] = "other"
        bad.append(broken)
        broken = S.portable_export(doc)
        broken["schema"] = 2
        bad.append(broken)
        broken = S.portable_export(doc)
        broken["preview_policy"] = {**S.SEED_PREVIEW_POLICY}
        bad.append(broken)
        broken = S.portable_export(doc)
        broken["business"]["extra"] = "x"
        bad.append(broken)
        broken = S.portable_export(doc)
        broken["categories"].append(dict(broken["categories"][0], label="Other"))
        bad.append(broken)
        broken = S.portable_export(doc)
        broken["defaults"]["service"]["category"] = "missing"
        bad.append(broken)
        for item in bad:
            with self.assertRaises(ValueError):
                S.validate_export(item)


if __name__ == "__main__":
    unittest.main()
