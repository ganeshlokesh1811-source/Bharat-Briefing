"""Unit tests. Run from the analysis folder:  python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from openpyxl import load_workbook  # noqa: E402

from fa import checks, excel, store  # noqa: E402
from fa.concepts import concept  # noqa: E402
from fa.extract import Row, Statement, classify, parse_rows  # noqa: E402
from fa.numbers import parse_amount, parse_periods, parse_unit  # noqa: E402


def statement(kind, lines, basis="standalone", unit="crore", periods=("2026-03-31", "2025-03-31")):
    rows = [Row(label, [a, b], [f"{a:.2f}", f"{b:.2f}"], 1) for label, a, b in lines]
    return Statement(kind, basis, [1], unit, list(periods), rows)


BALANCE = [("Property, plant and equipment", 60, 50), ("Inventories", 10, 10), ("", 70, 60),
           ("Cash and cash equivalents", 30, 20), ("", 30, 20), ("Total assets", 100, 80),
           ("Equity share capital", 40, 40), ("Other equity", 60, 40), ("Total equity and liabilities", 100, 80)]


def statuses(results):
    return [r["status"] for r in results]


class Numbers(unittest.TestCase):
    def test_amounts(self):
        self.assertEqual(parse_amount("1,33,252.70"), 133252.70)
        self.assertEqual(parse_amount("(4,828.54)"), -4828.54)
        self.assertEqual(parse_amount("-"), 0.0)
        self.assertIsNone(parse_amount("#"))
        self.assertIsNone(parse_amount("17 (i)"))

    def test_units_are_never_assumed(self):
        self.assertEqual(parse_unit("(` in crore)"), "crore")
        self.assertEqual(parse_unit("(₹ in Lakhs)"), "lakh")
        self.assertIsNone(parse_unit("Balance Sheet as at 31 March"))

    def test_periods(self):
        self.assertEqual(parse_periods("As at 31st March, 2026   31st March, 2025"), ["2026-03-31", "2025-03-31"])
        self.assertEqual(parse_periods("as at 31/03/2026 31/03/2025"), ["2026-03-31", "2025-03-31"])
        self.assertEqual(parse_periods("For the year"), [None, None])


class Reading(unittest.TestCase):
    def words(self, lines):
        out = []
        for i, line in enumerate(lines):
            for x1, text in line:
                out.append({"text": text, "x0": x1 - 6 * len(text), "x1": x1, "top": 20.0 * i})
        return out

    def test_note_numbers_are_not_amounts(self):
        lines = [[(120, "Inventories"), (300, "15"), (400, "1,200.00"), (500, "900.00")]] * 5
        rows, _ = parse_rows(self.words(lines), 1)
        self.assertEqual(rows[0].label, "Inventories")
        self.assertEqual(rows[0].values, [1200.0, 900.0])

    def test_contents_page_is_not_a_statement(self):
        self.assertIsNone(classify("Balance Sheet 74\nStatement of Profit and Loss 76\nTotal Assets"))

    def test_concepts(self):
        self.assertEqual(concept("BS", "(i) Trade receivables"), "trade_receivables")
        self.assertEqual(concept("CF", "Net cash generated/(used) in operating activities (A)"), "cfo")
        self.assertIsNone(concept("CF", "Cash from operating activities before working capital"))


class Checks(unittest.TestCase):
    def test_balanced_sheet_passes(self):
        results = checks.balance_sheet(statement("BS", BALANCE), 0)
        self.assertEqual(set(statuses(results)), {"PASS"})

    def test_a_missed_line_fails(self):
        lines = [l for l in BALANCE if l[0] != "Inventories"]
        self.assertIn("FAIL", statuses(checks.balance_sheet(statement("BS", lines), 0)))

    def test_a_wrong_subtotal_fails_once(self):
        lines = [("", 75, 60) if l == ("", 70, 60) else l for l in BALANCE]
        self.assertEqual(statuses(checks.balance_sheet(statement("BS", lines), 0)).count("FAIL"), 1)

    def test_profit_and_loss(self):
        lines = [("Revenue from operations", 100, 90), ("Other income", 5, 5), ("Total income", 105, 95),
                 ("Employee benefits expense", 40, 35), ("Other expenses", 45, 40), ("Total expenses", 85, 75),
                 ("Profit before tax", 20, 20), ("Total tax expense", 5, 5), ("Profit for the year", 15, 15)]
        self.assertEqual(set(statuses(checks.profit_and_loss(statement("PL", lines), 0))), {"PASS"})

    def test_missing_figure_is_not_checked_rather_than_guessed(self):
        results = checks.profit_and_loss(statement("PL", [("Revenue from operations", 100, 90)]), 0)
        self.assertEqual(set(statuses(results)), {"NOT CHECKED"})

    def test_cash_flow(self):
        lines = [("Net cash from operating activities", 50, 40), ("Net cash used in investing activities", -30, -20),
                 ("Net cash used in financing activities", -10, -10), ("Net increase in cash", 10, 10),
                 ("Cash at the beginning of the year", 20, 10), ("Cash at the end of the year", 30, 20)]
        self.assertEqual(set(statuses(checks.cash_flow(statement("CF", lines), 0))), {"PASS"})


class StorageAndExcel(unittest.TestCase):
    def test_restatement_is_kept_and_workbook_built(self):
        with tempfile.TemporaryDirectory() as folder:
            company = store.Company(folder, "Test Co")
            older = statement("BS", [(label, b, b) for label, _, b in BALANCE], unit="lakh",
                              periods=("2025-03-31", "2024-03-31"))
            newer = statement("BS", BALANCE, unit="lakh")  # its comparative year restates the older report
            newer.rows[0].values = [60, 55]
            for i, s in enumerate((older, newer)):
                pdf = Path(folder) / f"r{i}.pdf"
                pdf.write_bytes(b"%PDF " + bytes([48 + i]))
                self.assertTrue(company.add(pdf, pdf.name, [s], checks.run([s]), 1))
                self.assertFalse(company.add(pdf, pdf.name, [s], checks.run([s]), 1))  # same file again
            path = excel.build("=Test Co", company, Path(folder) / "out.xlsx")
            company.close()
            book = load_workbook(path)
            self.assertEqual(book["Restatements"].max_row, 2)
            self.assertEqual(book["BS standalone"]["C2"].value, 0.5)  # 50 lakh shown in crore
            self.assertNotEqual(book["Summary"]["B9"].data_type, "f")  # text from input never becomes a formula


if __name__ == "__main__":
    unittest.main()
