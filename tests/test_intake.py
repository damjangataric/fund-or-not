import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "fund-or-not", "scripts"))
import intake as I  # noqa: E402
from test_portfolio import sample  # noqa: E402

VERT = os.path.join(REPO, "examples", "vertigoat-next-year")


def xlsx(path, rows):
    """A minimal workbook, written by hand so the tests need no library."""
    m = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    body = ""
    for i, row in enumerate(rows, 1):
        cells = "".join(f'<c r="{chr(65 + j)}{i}"><v>{v}</v></c>' if isinstance(v, (int, float)) else
                        f'<c r="{chr(65 + j)}{i}" t="inlineStr"><is><t>{v}</t></is></c>' for j, v in enumerate(row) if v != "")
        body += f'<row r="{i}">{cells}</row>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {m} xmlns:r="{r}"><sheets><sheet name="Plan" sheetId="1" r:id="rId1"/><sheet name="Old" sheetId="2" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{r}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {m}><sheetData>{body}</sheetData></worksheet>')


class Numbers(unittest.TestCase):
    def test_ways_people_write_numbers(self):
        for text, want in (("8", 8), ("€2.9M", 2.9), ("1,234,567", 1234567), ("1.234.567", 1234567), ("1.234,5", 1234.5), ("1,234.5", 1234.5),
                           ("2,5", 2.5), ("(300)", -300), ("−12%", -12), ("1 200", 1200), ("14 people", 14)):
            self.assertEqual(I.parse_number(text)[0], want, text)

    def test_unknown_is_not_zero(self):
        for text in ("", "n/a", "TBD", "?", "-"):
            self.assertIsNone(I.parse_number(text)[0])

    def test_two_readings_are_pointed_out(self):
        self.assertIn("can mean", I.parse_number("2,900")[2])
        self.assertEqual(I.parse_number("5-7")[0], None)


class TmpFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path


class Tables(TmpFiles):
    def test_two_files_join_by_product(self):
        d, notes, unread = I.build([os.path.join(VERT, "headcount.csv"), os.path.join(VERT, "revenue.csv")])
        self.assertEqual([(q["name"], q["now"], (q.get("revenue") or {}).get("value")) for q in d["products"]],
                         [("Route", 22, 14), ("Track", 12, 5), ("Connect", 10, 4), ("Summit Live", 11, 1), ("Ask Billy", 5, None)])
        self.assertEqual((d["total_now"], unread), (60, []))
        self.assertEqual(next(q for q in d["products"] if q["name"] == "Ask Billy")["kind"], "bet")
        self.assertTrue(all(q["call"] is None and q["next"] is None for q in d["products"]))

    def test_odd_numbers_are_reported_not_repaired(self):
        a = self.write("a.csv", "Plan 2026\n\nProduct,FTE\nA,5\nB,\nC,7\nTotal,15\n")
        b = self.write("b.md", "| Product | People |\n|---|---|\n| A | 6 |\n| B | 3 |\n")
        d, notes, _ = I.build([a, b])
        text = "\n".join(notes)
        self.assertIn("adds up to 12, but the total row says 15", text)
        self.assertIn("no FTE for B", text)
        self.assertIn("A: now is 5 in a.csv and 6 in b.md", text)
        self.assertEqual([q["now"] for q in d["products"]], [5, 3, 7])

    def test_requests_are_not_the_plan(self):
        a = self.write("a.md", "| Bet | People today | People requested |\n|---|---|---|\n| Core | 5 | 5 |\n| Tutor | 3 | 6 |\n")
        d, _, _ = I.build([a])
        self.assertEqual([(q["now"], q["asked"], q["next"]) for q in d["products"]], [(5, 5, None), (3, 6, None)])

    def test_xlsx(self):
        path = os.path.join(self.tmp, "plan.xlsx")
        xlsx(path, [["Team plan"], ["Product", "Headcount", "YoY growth"], ["Core", 2.375, 0.48], ["New app", 4, ""]])
        d, notes, _ = I.build([path])
        self.assertEqual([q["now"] for q in d["products"]], [2.38, 4])
        self.assertEqual(d["products"][0]["trend_note"], "+48%")
        self.assertIn("there is also Old", "\n".join(notes))

    def test_column_can_be_named_by_hand(self):
        a = self.write("a.csv", "Squad,Bodies\nA,5\nB,2\n")
        self.assertEqual(I.build([a])[0]["products"], [])
        d, _, _ = I.build([a], forced={"squad": "name", "bodies": "now"})
        self.assertEqual([q["now"] for q in d["products"]], [5, 2])

    def test_other_files_are_left_for_claude(self):
        path = self.write("strategy.pdf", "x")
        note = self.write("notes.txt", "Payroll is a mess\nwe should talk")
        self.assertEqual(I.build([path, note])[2], ["strategy.pdf", "notes.txt"])

    def test_sheet_comments_stay_off_the_page(self):
        a = self.write("a.csv", "Product,People,Comments\nA,5,Ana is slow\nB,2,\n")
        d, notes, _ = I.build([a])
        self.assertNotIn("Ana", json.dumps(d))
        self.assertIn("Ana is slow", "\n".join(notes))

    def test_never_overwrites(self):
        out = self.write("portfolio.json", "{}")
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(I.main([os.path.join(VERT, "headcount.csv"), "-o", out]), 1)


class OtherSkills(TmpFiles):
    def test_build_and_ship_decisions(self):
        ev = [{"id": "E1", "claim": "7 of 10 kept it", "source": "Pilot", "strength": 2}]
        a = self.write("b.json", json.dumps({"title": "SSO", "level": "epic", "date": "2026-11-01", "verdict": {"call": "build-smaller", "confidence": "medium"}, "evidence": ev}))
        b = self.write("s.json", json.dumps({"title": "Bot", "mode": "bar", "failure_modes": [{}], "evidence": ev, "gaps": ["Cost"]}))
        d, _, _ = I.build([os.path.join(VERT, "headcount.csv"), a, b])
        self.assertEqual([r["call"] for r in d["unplaced_decisions"]], ["Build smaller, or test first (medium confidence)", "Quality bar set, not reviewed yet"])
        self.assertEqual([x["id"] for x in d["evidence"]], ["E1", "E2"])
        self.assertTrue(any("not placed yet" in p for p in I.P.check(d)))

    def test_last_portfolio_brings_its_promises(self):
        a = self.write("old.json", json.dumps(sample()))
        d, notes, _ = I.build([a])
        by = {q["id"]: q for q in d["products"]}
        self.assertEqual(by["track"]["now"], 18)
        self.assertIn("Revenue reaches €7M (today €5M)", by["track"]["related"][0]["title"])


if __name__ == "__main__":
    unittest.main()
