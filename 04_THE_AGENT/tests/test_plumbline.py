"""Correctness tests for the claims Plumbline makes.

Run: python3 -m unittest discover -s tests -v   (from the agent/ directory)
"""
import datetime as dt
import os
import sys
import tempfile
import unittest
from decimal import Decimal as D

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from plumbline.xsd import Schema
from plumbline import ingest, nyxml, deadlines
from plumbline.wages import infer_convention, AnnualizationInput, WageRule
from plumbline.classify import Classifier

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
XSD = os.path.join(ROOT, "schema", "extracted", "NYDOL_CertPayroll UPDATED.xsd")
SAMPLE = os.path.join(ROOT, "schema", "extracted", "CertPayroll_Sample UPDATED.xml")
from plumbline.pipeline import find_data
TAX = find_data("work_categories.json")


class TestSchema(unittest.TestCase):
    def test_official_sample_validates(self):
        self.assertEqual(Schema(XSD).validate(SAMPLE), [])

    def test_prc_must_be_exactly_ten(self):
        issues = []
        nyxml.build_rollup("2026001234-1", dt.date(2026, 11, 8), [], {}, issues)
        self.assertTrue(issues, "portal PRC suffix must be flagged, not silently emitted")
        self.assertIn("exactly 10", issues[0])

    def test_week_ending_stamp_format(self):
        self.assertEqual(nyxml.week_ending_stamp(dt.date(2026, 11, 8)),
                         "2026-11-08T00:00:00.000Z")

    def test_plain_date_is_rejected_by_schema(self):
        s = Schema(XSD)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.xml")
            root = nyxml.build_rollup("2026001234", dt.date(2026, 11, 8), [], {}, [])
            root.find("weekEndingDate").text = "2026-11-08"
            nyxml.write_xml(root, p)
            errs = s.validate(p)
            self.assertTrue(any("pattern" in e for e in errs))


class TestOvertimeConventions(unittest.TestCase):
    def test_convention_a_supplements_in_rate(self):
        conv, exp = infer_convention(D("68.50"), D("89.50"), D("42.00"), D("26.50"))
        self.assertTrue(conv.startswith("A"))
        self.assertEqual(exp, D("89.50"))

    def test_convention_b_supplements_separate_is_not_an_error(self):
        # base 27.00 + supp 40.28 -> ST 67.28, OT 40.50 (1.5 x base only)
        conv, exp = infer_convention(D("67.28"), D("40.50"), D("27.00"), D("40.28"))
        self.assertTrue(conv.startswith("B"),
                        "OT < ST is legitimate when supplements are reported separately")

    def test_neither_convention_flags(self):
        conv, _ = infer_convention(D("67.28"), D("55.00"), D("27.00"), D("40.28"))
        self.assertEqual(conv, "unresolved")


class TestAnnualization(unittest.TestCase):
    def test_default_2080_when_hours_undocumented(self):
        a = AnnualizationInput(D("20800"), None)
        credit, note = a.hourly_credit()
        self.assertEqual(credit, D("10"))
        self.assertIn("2080", note)

    def test_seven_hour_day_uses_1820(self):
        a = AnnualizationInput(D("18200"), None, seven_hour_day=True)
        credit, note = a.hourly_credit()
        self.assertEqual(credit, D("10"))
        self.assertIn("1820", note)

    def test_actual_hours_preferred(self):
        a = AnnualizationInput(D("20800"), D("2600"))
        credit, note = a.hourly_credit()
        self.assertEqual(credit, D("8"))
        self.assertIn("actual", note)


class TestIngest(unittest.TestCase):
    def test_header_abbreviations_collapse(self):
        self.assertEqual(ingest._norm("Reg Hrs"), ingest._norm("Regular Hours"))
        self.assertEqual(ingest._norm("OT Hrs"), ingest._norm("Overtime Hours"))

    def test_state_column_is_address_not_tax(self):
        m, _ = ingest.map_headers(["State", "State Tax", "FICA", "Reg Hrs"])
        self.assertEqual(m["State"], "state_name")
        self.assertEqual(m["State Tax"], "state_tax")
        self.assertEqual(m["FICA"], "fica")
        self.assertEqual(m["Reg Hrs"], "st_hours")

    def test_parenthesised_negative_amount(self):
        self.assertEqual(ingest.parse_num("(1,234.50)"), D("-1234.50"))


class TestDeadlines(unittest.TestCase):
    def test_grace_boundary(self):
        start = dt.date(2026, 9, 1)
        # first period closes 2026-10-01; grace ends 2026-10-15
        s = deadlines.evaluate("2026001234", "T", start, None, None, dt.date(2026, 10, 15))
        self.assertEqual(s.penalty_days, 0)
        self.assertEqual(s.state, "in_grace")
        s2 = deadlines.evaluate("2026001234", "T", start, None, None, dt.date(2026, 10, 25))
        self.assertEqual(s2.penalty_days, 10)
        self.assertEqual(s2.exposure, D("1000"))

    def test_filed_period_is_ok(self):
        s = deadlines.evaluate("2026001234", "T", dt.date(2026, 9, 1), None,
                               dt.date(2026, 10, 4), dt.date(2026, 10, 20))
        self.assertEqual(s.state, "ok")
        self.assertEqual(s.exposure, D("0"))

    def test_weekly_contract_is_stricter(self):
        s = deadlines.evaluate("2026001234", "T", dt.date(2026, 10, 1), None,
                               None, dt.date(2026, 11, 11), weekly_contract=True)
        self.assertEqual(s.cadence, "weekly (contract)")
        self.assertGreater(s.penalty_days, 0)


class TestClassifier(unittest.TestCase):
    @unittest.skipUnless(os.path.exists(TAX), "taxonomy not downloaded")
    def test_project_type_changes_the_answer(self):
        c = Classifier(TAX)
        b = c.map("OPER", project_type="Building")
        h = c.map("OPER", project_type="Heavy & Highway")
        self.assertNotEqual(b.category, h.category,
                            "same code must resolve differently by project type")
        self.assertIn("Heavy", h.category)

    @unittest.skipUnless(os.path.exists(TAX), "taxonomy not downloaded")
    def test_ambiguous_code_goes_to_review_not_silent_guess(self):
        c = Classifier(TAX)
        m = c.map("LAB", project_type="Building")
        self.assertIn(m.status, ("review", "blocked"))

    @unittest.skipUnless(os.path.exists(TAX), "taxonomy not downloaded")
    def test_exact_trade_auto_accepts(self):
        c = Classifier(TAX)
        self.assertEqual(c.map("ELEC-3", project_type="Building").status, "auto")


class TestSharding(unittest.TestCase):
    def test_over_500_employees_shards(self):
        class Stub:
            first_name, last_name, middle_name = "A", "B", ""
            ssn_last4, dob, address1, address2 = "1234", "", "1 St", ""
            city, state_name, postal_code, postal_ext = "Albany", "New York", "12207", ""
            apprentice = False
            gross = net = D("100.00")
            base_rate = D("20.00")
            deductions, supplements = {}, {}
            employee_name = "A B"
            days = [ingest.DayEntry(dt.date(2026, 11, 2), "Electrician",
                                    D("8.00"), D("0.00"), "2026001234")]
        with tempfile.TemporaryDirectory() as d:
            paths, issues = nyxml.generate("2026001234", dt.date(2026, 11, 8),
                                           [Stub() for _ in range(501)], {}, d, "t")
            self.assertEqual(len(paths), 2)
            s = Schema(XSD)
            for p in paths:
                self.assertEqual(s.validate(p), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
