import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import occal  # noqa: E402

GOOD = {
    "id": "eu-test-rule", "title": "Test", "jurisdiction": "EU", "regulation": "Reg X",
    "date": dt.date(2027, 1, 1), "status": "in_force", "applies_to": "Everyone",
    "obligation": "Do it", "source_url": "https://example.org", "last_verified": dt.date(2026, 12, 1),
}
TODAY = dt.date(2026, 12, 10)


def check(**changes):
    entry = {**GOOD, **changes}
    entry = {k: v for k, v in entry.items() if v is not None}
    return occal.validate([("t.yaml", entry)], today=TODAY)


class TestValidate(unittest.TestCase):
    def test_real_dataset_is_valid(self):
        errors, _ = occal.validate(occal.load_entries())
        self.assertEqual(errors, [])

    def test_good_entry(self):
        self.assertEqual(check(), ([], []))

    def test_missing_field(self):
        errors, _ = check(source_url=None)
        self.assertTrue(any("source_url" in e for e in errors))

    def test_bad_status(self):
        self.assertTrue(check(status="maybe")[0])

    def test_in_force_needs_date(self):
        self.assertTrue(check(date=None)[0])

    def test_delayed_without_date_ok(self):
        self.assertEqual(check(date=None, status="delayed")[0], [])

    def test_http_rejected(self):
        self.assertTrue(check(source_url="http://example.org")[0])

    def test_bad_id_and_jurisdiction(self):
        self.assertTrue(check(id="Bad ID")[0])
        self.assertTrue(check(jurisdiction="Europe")[0])

    def test_unknown_field(self):
        self.assertTrue(check(colour="red")[0])

    def test_stale_warning(self):
        _, warnings = check(last_verified=dt.date(2025, 1, 1))
        self.assertTrue(warnings)

    def test_duplicate_id(self):
        errors, _ = occal.validate([("a.yaml", dict(GOOD)), ("b.yaml", dict(GOOD))], today=TODAY)
        self.assertTrue(any("duplicate" in e for e in errors))

    def test_unsafe_tags(self):
        for bad in ("../../x", 'x"><img src=x>', "a b", "Tax", ""):
            self.assertTrue(check(tags=[bad])[0], bad)
        self.assertEqual(check(tags=["supply-chain", "tax"])[0], [])

    def test_unsafe_source_url(self):
        for bad in ("https://a.example\nATTENDEE:x", "https://a.example/\r", 'https://a.example/"x', "http://a.example", "https://a b"):
            self.assertTrue(check(source_url=bad)[0], repr(bad))


class TestBuild(unittest.TestCase):
    def test_line_breaks_cannot_add_calendar_lines(self):
        entry = {**GOOD, "title": "One\r\nATTENDEE:x\rATTENDEE:y"}
        ics = occal.to_ics([entry], "Test", dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc))
        self.assertNotIn("\nATTENDEE", ics)
        self.assertNotIn("\rATTENDEE", ics)

    def test_ics_and_json(self):
        stamp = dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc)
        recurring = {**GOOD, "id": "ca-annual", "jurisdiction": "CA", "recurring": "annual",
                     "tags": ["supply-chain"], "title": "Annual; report, with commas"}
        vacated = {**GOOD, "id": "us-gone", "jurisdiction": "US", "status": "vacated"}
        ics = occal.to_ics([GOOD, recurring, vacated], "Test", stamp)
        self.assertEqual(ics.count("BEGIN:VEVENT"), 2)
        self.assertIn("RRULE:FREQ=YEARLY", ics)
        self.assertIn("DTSTART;VALUE=DATE:20270101", ics)
        self.assertIn("Annual\\; report\\, with commas", ics)
        for line in ics.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)

    def test_full_build(self):
        with tempfile.TemporaryDirectory() as d:
            files = occal.build(Path(d), [e for _, e in occal.load_entries()])
            names = {f.name for f in files}
            self.assertIn("all.ics", names)
            self.assertIn("deadlines.json", names)
            self.assertIn("eu.ics", names)


if __name__ == "__main__":
    unittest.main()
