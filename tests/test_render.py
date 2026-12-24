import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "fund-or-not", "scripts"))
import portfolio as P  # noqa: E402
import render as R  # noqa: E402
import theme as T  # noqa: E402
from test_portfolio import get, sample  # noqa: E402

SAMPLE = os.path.join(REPO, "examples", "vertigoat-next-year", "portfolio.json")


def page(d, **kw):
    return R.render(d, T.default(), **kw)


class Page(unittest.TestCase):
    def test_page_one_weighs_revenue_given_up_against_revenue_added(self):
        d = sample()
        html = page(d)
        self.assertIn("Up to</span> <b>€1M</b>", html)
        self.assertIn("About</span> <b>€2M</b>", html)
        self.assertNotIn("gives up more revenue", html)
        track = next(q for q in d["products"] if q["id"] == "track")
        track["may_add"]["value"] = 0.4
        self.assertIn("gives up more revenue", page(d))
        del track["may_add"]
        html = page(d)
        self.assertIn("Nobody has estimated it for Track", html)
        self.assertIn("How much revenue the extra people on Track would bring in", html)
        self.assertNotIn("gives up more revenue", html)

    def test_numbers_that_disagree_show_on_page_one(self):
        d = sample()
        self.assertNotIn("Numbers that disagree", page(d))
        before = len(R.all_gaps(d))
        d["conflicts"] = [{"what": "Track revenue", "used": "€5M (finance)", "other": "€5.6M (board deck)", "effect": "Track is Fund with either."}]
        html = page(d)
        self.assertLess(html.index("Numbers that disagree"), html.index('id="split"'))
        self.assertIn("This page uses €5M (finance). Another source says €5.6M (board deck). Track is Fund with either.", html)
        self.assertEqual(len(R.all_gaps(d)), before + 1)

    def test_paper_does_not_ask_to_open_a_row(self):
        html = page(sample())
        self.assertIn('<span class="on-screen">Open a row', html)
        self.assertIn('<span class="on-paper">The reasoning and sources are under each row.', html)

    def test_data_about_something_else_does_not_hide_the_warning(self):
        d = sample()
        track = next(q for q in d["products"] if q["id"] == "track")
        d["evidence"] += [{"id": "X1", "claim": "A paid pilot depends on it", "source": "Notes", "strength": 2},
                          {"id": "X2", "claim": "The contract is worth €20,000", "source": "Finance", "strength": 3}]
        track["evidence"] = ["X1", "X2"]
        self.assertTrue(any(".about is missing" in x for x in P.check(d)))
        d["evidence"][-1]["about"] = "other"
        self.assertEqual(P.check(d), [])
        self.assertIn("Track gets more on anecdote-level evidence only", page(d))
        track["evidence"] = ["X2"]
        html = page(d)
        self.assertIn("Track gets more on evidence that doesn&#x27;t show use or growth", html)
        self.assertIn("No evidence on use or growth", html)
        d["evidence"][-1]["about"] = "use"
        self.assertNotIn("Track gets more on", page(d))

    def test_a_target_bigger_than_any_known_number_is_pointed_out(self):
        d = sample()
        self.assertEqual(P.target_notes(d), [])
        track = next(q for q in d["products"] if q["id"] == "track")
        d["evidence"].append({"id": "X1", "claim": "40 of 210 employees tried it", "source": "Notes", "strength": 3})
        track["must_show"]["measure"] = "A test with 200 people shows a gain"
        self.assertEqual(P.target_notes(d), [])
        track["must_show"]["measure"] = "A test with at least 4,000 people shows a gain"
        self.assertIn("4,000 people, but the most in the evidence is 210", P.target_notes(d)[0])
        track["must_show"]["needs"] = "Testers from outside"
        self.assertEqual(P.target_notes(d), [])
        self.assertIn("Needs first: Testers from outside", page(d))

    def test_a_stop_that_keeps_people_says_until_when(self):
        d = sample()
        stop = next(q for q in d["products"] if q["call"] == "stop")
        self.assertIn(f"2 stay until {R.fmt_date(stop['exit']['by'])}", page(d))
        stop["next"] = 0
        self.assertNotIn(f"stay until {R.fmt_date(stop['exit']['by'])}", page(d))

    def test_what_teams_asked_for_shows_next_to_the_total(self):
        d = sample()
        self.assertNotIn("sked for", page(d))
        for q, n in zip(d["products"], (20, 14, 24, 9, 11)):
            q["asked"] = n
        html = page(d)
        self.assertIn("Teams asked for 78, 18 more than there are.", html)
        self.assertIn("out of 60, by 1 May 2027. Teams asked for 78", html)
        self.assertIn("Asked for 20", html)
        del d["products"][0]["asked"]
        self.assertNotIn("Teams asked for", page(d))

    def test_no_revenue_column_when_nobody_knows_any(self):
        d = sample()
        self.assertIn("Yearly revenue", page(d))
        for q in d["products"]:
            q.pop("revenue", None)
            q.pop("may_add", None)
        html = page(d)
        self.assertNotIn("Yearly revenue", html)
        self.assertNotIn('class="rev2"', html)
        self.assertEqual(html.count("What revenue each of them brings in"), 1)

    def test_unconfirmed_evidence_is_marked(self):
        d = sample()
        d["reasons"] = [{"text": "Sales expects resorts to wait", "evidence": ["E5", "E6"]}, {"text": "Track grows", "evidence": ["E1"]}]
        html = page(d)
        why = html[html.index('class="reasons"'):html.index("What would change our mind")]
        self.assertEqual(why.count("Not confirmed: E6"), 1)
        self.assertEqual(why.count("Not confirmed"), 1)

    def test_made_up_numbers_are_said_on_page_one(self):
        d = sample()
        d.pop("made_up", None)
        self.assertNotIn("Example page", page(d))
        d["made_up"] = True
        html = page(d)
        self.assertLess(html.index("Example page: all numbers are made up"), html.index("<h1>"))

    def test_closing_something_without_revenue_moves_no_customers(self):
        d = sample()
        self.assertIn("Closed, with every customer moved or released", page(d))
        get(d, "summit-live")["revenue"]["value"] = 0
        html = page(d)
        self.assertNotIn("every customer moved", html)
        self.assertIn("Closed, with every step of the exit done", html)

    def test_todays_split_is_not_said_twice(self):
        d = sample()
        last = next(o for o in d["options"] if o.get("last_year"))
        for title, tags in (("Keep today’s split", 0), ("Keep this year's split", 0), ("Change nothing", 1)):
            last["option"] = title
            self.assertEqual(page(d).count('<span class="tag">Today\'s split</span>'), tags, title)

    def test_headline_comes_from_the_numbers(self):
        u = R.unit_of(sample())
        self.assertEqual(R.headline(sample(), u), ("Move 11 people", "out of 60, by 1 May 2027"))
        d = sample()
        for q in d["products"]:
            q["next"] = q["now"]
        d["held_back"] = None
        self.assertEqual(R.headline(d, u)[0], "Keep today's split")
        d["total"], d["total_now"] = 64, 60
        get(d, "track")["next"] = 16
        self.assertEqual(R.headline(d, u)[0], "Add 4 people")

    def test_every_product_shows_the_five_questions(self):
        out = page(sample())
        for q in R.QUESTION.values():
            self.assertEqual(out.count(R.e(q)), 5, q)

    def test_unknown_answers_and_revenue_are_shown_as_unknown(self):
        out = page(sample("track-team-bets"))
        self.assertIn("Not known yet", out)
        self.assertNotIn('id="shares"', out)   # a share of a partial total would mislead
        self.assertIn('id="shares"', page(sample()))

    def test_money(self):
        d = sample()
        d["unit"] = {"kind": "money", "prefix": "€", "suffix": "M"}
        out = page(d)
        self.assertIn("Move €11M", out)
        self.assertIn("Budget today", out)

    def test_numbers(self):
        self.assertEqual(R.fmt_num(1234567), "1,234,567")
        self.assertEqual(R.fmt_num(0.1 + 0.2), "0.3")
        self.assertEqual(R.fmt_num(-2.5, {"prefix": "€", "suffix": "M"}), "−€2.5M")

    def test_escapes_text(self):
        d = sample()
        d["products"][0]["why"] = d["title"] = d["goals"][0] = "<script>alert(1)</script>"
        d["evidence"][0]["url"] = "javascript:alert(1)"
        out = page(d)
        self.assertNotIn("<script>alert", out)
        self.assertNotIn("javascript:", out)

    def test_self_contained(self):
        out = page(sample())
        self.assertFalse(re.findall(r'(?:src|href)="https?://', out))

    def test_links_point_somewhere(self):
        out = page(sample())
        ids = set(re.findall(r'id="([^"]+)"', out))
        for target in re.findall(r'href="#([^"]+)"', out):
            self.assertIn(target, ids)

    def test_earlier_decision_and_beforehand_are_visible(self):
        d = sample()
        q = get(d, "ask-billy")
        q["related"] = [{"title": "AI assistant pilot", "call": "Build smaller, or test first", "date": "2026-09-01"}]
        q["fixed"] = {"by": "CEO", "why": "Promised to the board"}
        out = page(d)
        for text in ("Earlier decision, 1 Sep 2026", "AI assistant pilot: Build smaller", "Decided beforehand by CEO"):
            self.assertIn(text, out)

    def test_print_version_has_every_row_open(self):
        out = page(sample(), for_print=True)
        self.assertEqual(out.count("<details"), len(re.findall(r"<details[^>]* open>", out)))

    def test_document_line_keeps_short_values_whole(self):
        out = page(sample(), version=2)
        for k in ("Status", "Date", "Version"):
            self.assertIn(f'<div class="short"><dt>{k}</dt>', out)
        for k in ("Company", "Period", "For"):
            self.assertIn(f"<div><dt>{k}</dt>", out)

    def test_footer_note_takes_two_rows(self):
        self.assertEqual(R.two_rows("One here. Two <b> here."), "One here. <br>Two &lt;b&gt; here.")
        self.assertEqual(R.two_rows("Only one sentence"), "Only one sentence")
        self.assertIn("five questions. <br>Evidence strength", page({**sample(), "footnote": ""}))

    def test_brand_style(self):
        out = R.render(sample(), T.resolve(style={"primary": "#5B2A86", "accent": "#FCAB01"}))
        self.assertIn("v-move in-brand", out)
        self.assertIn('<body class="brand own-marks">', out)
        self.assertIn('<body class="brand">', R.render(sample(), T.resolve(style={"primary": "#5B2A86"}), verdict_colours="semantic"))
        self.assertIn("<body>", page(sample()))
        self.assertNotIn("v-move in-brand", page(sample()))

    def _css_pack(self, tmp, dark_accent, extra=""):
        os.makedirs(os.path.join(tmp, "css"))
        with open(os.path.join(tmp, "brand.json"), "w") as fh:
            json.dump({"brand": {"name": "Peak"}}, fh)
        with open(os.path.join(tmp, "css", "brand.css"), "w") as fh:
            fh.write(":root { " + extra + "--color-brand-night: #14213D; --color-brand-snow: #F7FAFC; --color-brand-glacier: #CFE3EF; "
                     "--color-primary: #14213D; --color-accent: #B84300; --color-surface: #FDFEFF; --color-background: #F7FAFC; "
                     "--color-text: #14213D; --color-text-muted: #435C7A; }\n"
                     '[data-theme="dark"] { --color-accent: %s; }' % dark_accent)
        return T.resolve(brand=tmp)["vars"]

    def test_panels_use_the_brands_own_pale_shade(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self._css_pack(tmp, "#FF6B1A")["tint"], "#CFE3EF")

    def test_bright_accent_fills_and_darker_accent_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = self._css_pack(tmp, "#FF6B1A")
        self.assertEqual((v["accent"], v["accent-ink"]), ("#FF6B1A", "#B84300"))
        self.assertGreaterEqual(T.contrast(v["on-accent"], v["accent"]), 4.5)

    def test_unrelated_dark_accent_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self._css_pack(tmp, "#22CC88")["accent"], "#B84300")

    def test_call_is_in_the_accent_on_the_primary(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = self._css_pack(tmp, "#FF6B1A")
        self.assertEqual((v["badge-ink"], v["on-primary"]), ("#FF6B1A", "#FDFEFF"))

    def test_call_stays_readable_for_any_brand(self):
        for primary, accent in (("#5B2A86", "#C2185B"), ("#1B7F79", "#FCAB01"), ("#111111", "#2563EB"), ("#C2185B", "#C2185B")):
            v = T.resolve(style={"primary": primary, "accent": accent})["vars"]
            for ink in ("badge-ink", "on-primary"):
                self.assertGreaterEqual(T.contrast(v[ink], v["primary"]), 4.5, (primary, accent, ink))

    def test_labels_use_the_brands_own_middle_shade(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = self._css_pack(tmp, "#FF6B1A")
            self.assertTrue(T.contrast(v["tint"], v["bg"]) < T.contrast(v["shade"], v["bg"]) < T.contrast(v["primary"], v["bg"]))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self._css_pack(tmp, "#FF6B1A", "--color-brand-ridge: #2F6096;")["shade"], "#2F6096")

    def test_middle_shade_is_never_a_shade_of_the_accent(self):
        v = T.resolve(brand=os.path.join(REPO, "fund-or-not", "evals", "_shared", "acme-brand"))["vars"]
        self.assertNotIn(v["shade"], (v["accent"], v["accent-ink"]))
        self.assertGreater(T.contrast(v["primary"], v["shade"]), 1.5)

    def test_labels_stay_readable_for_any_brand(self):
        for primary, accent in (("#111111", "#FCAB01"), ("#1B7F79", "#E4572E"), ("#F2C230", "#1D3D8F"), ("#C2185B", "#C2185B"), ("#666666", "#666666")):
            v = T.resolve(style={"primary": primary, "accent": accent})["vars"]
            for ink, fill in (("on-shade", "shade"), ("on-accent", "accent"), ("text", "tint")):
                self.assertGreaterEqual(T.contrast(v[ink], v[fill]), 4.5, (primary, ink))

    def test_text_stays_readable_on_the_tint(self):
        for primary in ("#111111", "#F2C230", "#1B7F79", "#D9D9D9", "#C2185B"):
            v = T.resolve(style={"primary": primary, "accent": "#FCAB01"})["vars"]
            self.assertGreaterEqual(T.contrast(v["text"], v["tint"]), 7, primary)
            self.assertGreaterEqual(T.contrast(v["muted"], v["tint"]), 4.5, primary)
            self.assertGreaterEqual(T.contrast(v["muted-on-tint"], v["tint"]), 7, primary)
            self.assertTrue(1.5 <= T.contrast(v["line-on-tint"], v["tint"]) <= 4, primary)


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.path = os.path.join(self.tmp, "portfolio.json")
        shutil.copyfile(SAMPLE, self.path)

    def run_render(self, *args, pdf=False):
        args = args if pdf else (*args, "--no-pdf")
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = R.main([self.path, *args])
        return code, out.getvalue() + err.getvalue()

    def edit(self, **fields):
        with open(self.path, encoding="utf-8") as fh:
            d = json.load(fh)
        d.update(fields)
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(d, fh)

    def test_version_goes_up_only_on_change(self):
        self.run_render()
        self.assertIn("nothing changed since v1", self.run_render()[1])
        self.edit(decider="Board")
        self.run_render()
        self.assertEqual(sorted(f for f in os.listdir(self.tmp) if f != "portfolio.json"),
                         ["vertigoat-next-year-sample-portfolio-v1.html", "vertigoat-next-year-sample-portfolio-v1.json",
                          "vertigoat-next-year-sample-portfolio-v2.html", "vertigoat-next-year-sample-portfolio-v2.json"])

    def test_every_versioned_page_comes_with_a_pdf(self):
        made = []
        real, R.save_pdf = R.save_pdf, lambda page, pdf: made.append(os.path.basename(pdf))
        self.addCleanup(setattr, R, "save_pdf", real)
        self.run_render(pdf=True)
        self.assertEqual(made, ["vertigoat-next-year-sample-portfolio-v1.pdf"])
        self.run_render()
        self.run_render("-o", os.path.join(self.tmp, "exact.html"), pdf=True)
        self.assertEqual(len(made), 1)

    def test_brand_question_until_a_style_is_chosen(self):
        self.assertIn("brand question", self.run_render()[1])
        self.assertNotIn("brand question", self.run_render("--default-look")[1])
        style = os.path.join(self.tmp, "style.json")
        with open(style, "w", encoding="utf-8") as fh:
            json.dump({"primary": "#14213D"}, fh)
        self.assertNotIn("brand question", self.run_render("--style", style)[1])
        self.assertNotIn("brand question", self.run_render("--look", "alpine")[1])

    def test_a_rough_page_says_what_the_reply_needs(self):
        self.assertNotIn("reply note", self.run_render()[1])
        self.edit(status="rough", conflicts=[{"what": "People today", "used": "15, the sum of the list", "other": "14, the total given"}])
        text = self.run_render()[1]
        self.assertIn("People today: 15, the sum of the list, not 14, the total given", text)
        self.assertIn("end with what the open questions note says", text)
        self.assertIn("Whether resorts that lose Summit Live also leave Route", text)

    def test_offers_the_open_questions_until_answered(self):
        d = P.load(self.path)
        gaps, facts = len(R.all_gaps(d)), len(d["flip_facts"])
        text = self.run_render()[1]
        self.assertIn(f"{gaps} open questions, and {facts} facts that could change the split", text)
        self.assertIn("Yes, one at a time / Ask me later / No", text)
        for answer in ("no", "done"):
            self.edit(open_questions=answer)
            self.assertNotIn("open questions note", self.run_render()[1])
        self.edit(open_questions="later")
        self.assertIn("Offer once more before the page is final", self.run_render()[1])
        self.edit(status="rough")
        self.assertIn("accept, challenge a call, or add context", self.run_render()[1])
        self.edit(status="final")
        self.assertNotIn("open questions note", self.run_render()[1])

    def test_a_single_open_question_is_asked_straight_away(self):
        self.assertIn("Ask it straight away", R.open_note({"flip_facts": [{"fact": "Price holds"}]}))
        self.assertIsNone(R.open_note({}))

    def test_the_answer_is_not_a_new_version_and_not_on_the_page(self):
        self.run_render()
        before = P.load(self.path)["file_version"]
        self.edit(open_questions="no")
        self.run_render()
        self.assertEqual(P.load(self.path)["file_version"], before)
        self.edit(open_questions="maybe")
        self.assertTrue(any("open_questions" in x for x in P.check(P.load(self.path))))

    def test_brand_question_names_the_installed_packs(self):
        self.assertIn("No brand pack found", R.brand_offer(self.tmp))
        pack = os.path.join(self.tmp, "hive-brand")
        os.makedirs(os.path.join(pack, "css"))
        with open(os.path.join(pack, "brand.json"), "w", encoding="utf-8") as fh:
            json.dump({"brand": {"name": "Hive"}}, fh)
        with open(os.path.join(pack, "css", "brand.css"), "w", encoding="utf-8") as fh:
            fh.write(":root{}")
        self.assertIn(f"Installed brand packs: Hive ({pack})", R.brand_offer(self.tmp))

    def test_refuses_an_unbalanced_split(self):
        self.edit(total=50)
        code, text = self.run_render()
        self.assertEqual(code, 1)
        self.assertIn("take 10 away", text)
        self.assertEqual(os.listdir(self.tmp), ["portfolio.json"])


class AlpineLook(unittest.TestCase):
    def test_initials(self):
        for name, letters in (("Blue Lantern", "BL"), ("The Blue Lantern Ltd.", "BL"), ("Paperkite", "P"), ("ECS", "ECS"), ("3M", "3M"),
                              ("Fern & Copper GmbH", "FC"), ("\u017duta Dunja d.o.o.", "\u017dD"), ("Bank of Nowhere", "BN"),
                              ("Northern Lakes Cooperative Housing Association", "NL"), ("7-Eleven", "7E"), ("Company", "C"), ("Blue Lantern (UK)", "BL"),
                              ("\u041c\u043b\u0435\u043a\u0430\u0440\u0430 \u0428\u0430\u0431\u0430\u0446", "\u041c\u0428"), ("\u5c71\u7530\u5546\u5e97", "\u5c71"),
                              ("Super Sonic", "S"), ("\U0001F680", ""), ("", ""), (None, "")):
            self.assertEqual(T.initials(name), letters, name)

    def page(self, **kw):
        return R.render(sample(), T.resolve(look="alpine", **kw))

    def test_initials_and_name_stand_in_for_the_logo(self):
        page = self.page(company="Fern & Copper")
        self.assertIn('<span class="co-mark n2" aria-hidden="true">FC</span><span class="co-name">Fern &amp; Copper</span>', page)
        self.assertNotIn('class="logo"', page)
        self.assertIn('font-family:"Archivo"', page)
        self.assertNotIn("fonts.googleapis.com", page)

    def test_no_company_name_means_no_mark(self):
        self.assertNotIn('class="co"', self.page())

    def test_the_user_can_choose_the_letters(self):
        self.assertIn(">XY</span>", self.page(company="Blue Lantern", letters="XY"))
        page = self.page(company="Blue Lantern", letters="")
        self.assertNotIn('class="co-mark', page)
        self.assertIn("Blue Lantern", page)

    def test_the_example_company_stays_out_of_the_look(self):
        self.assertNotIn("vertigoat", json.dumps(T.alpine("Blue Lantern")).lower())

    def test_the_company_shows_once(self):
        self.assertNotIn("<dt>Company</dt>", self.page(company="Blue Lantern"))
        self.assertIn("<dt>Company</dt>", self.page())

    def test_one_look_at_a_time(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            R.main(["x.json", "--look", "alpine", "--style", "s.json"])


class PdfLayout(unittest.TestCase):
    """Page 1 carries the whole summary, and no box is cut across two pages."""

    def setUp(self):
        with open(os.path.join(REPO, "fund-or-not", "assets", "page.css"), encoding="utf-8") as fh:
            self.css = fh.read().split("@media print {\n  @page")[1]

    def test_summary_cards_print_side_by_side_and_whole(self):
        self.assertRegex(self.css, r"\.page > \.grid2 { display: grid; [^}]*break-inside: avoid; }")

    def test_very_long_cards_print_one_under_the_other(self):
        self.assertEqual(R.grid_class("<li>short</li>", "<li>short</li>"), "grid2")
        self.assertEqual(R.grid_class("<li>short</li>", "<li>" + "long text " * 200 + "</li>"), "grid2 stack")
        self.assertEqual(R.grid_class('<li title="' + "x" * 2000 + '">short</li>'), "grid2")
        self.assertRegex(self.css, r"\.grid2\.stack > \.card { break-inside: avoid;")

    def test_tables_can_break_and_titles_stay_with_what_follows(self):
        self.assertIn(".tablewrap { overflow: visible; }", self.css)
        self.assertRegex(self.css, r"\.part-h, summary, h2, h3[^{]*{ break-after: avoid; }")
        self.assertIn("#gaps { break-before: avoid; break-inside: avoid; }", self.css)

    def test_facts_are_rows_and_revenue_has_a_label_on_phones(self):
        html = page(sample())
        self.assertIn('class="facts rows"', html)
        self.assertEqual(html.count('<span class="rev-l">Yearly revenue</span>'), len(sample()["products"]))


if __name__ == "__main__":
    unittest.main()
