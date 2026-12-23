import copy
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "fund-or-not", "scripts"))
import portfolio as P  # noqa: E402


def sample(name="vertigoat-next-year"):
    return P.load(os.path.join(REPO, "examples", name, "portfolio.json"))


def get(d, pid):
    return next(q for q in d["products"] if q["id"] == pid)


class Base(unittest.TestCase):
    def problem(self, d, text):
        found = P.check(d)
        self.assertTrue(any(text in p for p in found), f"{text!r} not in {found}")


class Balance(Base):
    def test_may_add_and_conflicts_are_checked(self):
        d = sample()
        get(d, "track")["may_add"] = {"value": "2M"}
        get(d, "route")["may_add"] = {"value": 1, "basis": "guess"}
        d["conflicts"] = [{"what": "Track revenue", "used": "€5M"}]
        text = "\n".join(P.check(d))
        self.assertIn("may_add needs a number", text)
        self.assertIn("only Fund has it", text)
        self.assertIn("conflicts[0].other is missing", text)

    def test_evidence_without_a_source_rating_is_pointed_out(self):
        d = sample()
        self.assertEqual(P.evidence_notes(d), [])
        d["evidence"][0]["strength"] = 0
        self.assertIn(d["evidence"][0]["source"], P.evidence_notes(d)[0])

    def test_samples_are_valid(self):
        self.assertEqual(P.check(sample()), [])
        self.assertEqual(P.check(sample("track-team-bets")), [])

    def test_totals(self):
        t = P.totals(sample())
        self.assertEqual((t["now"], t["assigned"], t["held"], t["moved"], t["freed"], t["added"]), (60, 55, 5, 11, 11, 6))
        self.assertEqual(P.revenue_total(sample()), 24)

    def test_handing_out_too_much_is_refused_even_when_rough(self):
        for status in ("rough", "draft"):
            d = sample()
            d["status"] = status
            get(d, "track")["next"] = 22
            self.problem(d, "take 4 away")

    def test_leftovers_must_be_held_back_on_purpose(self):
        d = sample()
        del d["held_back"]
        self.problem(d, "5 is not accounted for")

    def test_a_changed_total_has_to_be_said(self):
        d = sample()
        d["total"] = 66
        d["held_back"]["amount"] = 11
        self.problem(d, "set total_now to 60")
        d["total_now"] = 60
        self.assertEqual(P.check(d), [])

    def test_wrong_total_today(self):
        d = sample()
        d["total_now"] = 63
        self.problem(d, "add up to 60, but total_now says 63")

    def test_decimals_add_up(self):
        d = sample()
        get(d, "track")["next"], get(d, "route")["next"] = 18.1, 19.9
        self.assertEqual(P.check(d), [])

    def test_missing_number_is_asked_for(self):
        d = sample()
        get(d, "connect")["now"] = None
        self.problem(d, "ask for it")

    def test_shrinking_total_counts_only_real_moves(self):
        d = sample()
        d["total"], d["total_now"], d["held_back"] = 55, 60, None
        self.assertEqual(P.totals(d)["moved"], 6)


class Calls(Base):
    def test_call_has_to_match_the_numbers(self):
        for pid, key, value, text in (("track", "next", 12, "Fund means more"), ("route", "next", 24, "more is Fund"),
                                      ("ask-billy", "next", 0, "that is Stop"), ("summit-live", "next", 12, "Stop but gets more")):
            d = sample()
            get(d, pid)[key] = value
            self.problem(d, text)

    def test_stop_needs_a_full_exit(self):
        d = sample()
        del get(d, "summit-live")["exit"]["contracts"]
        self.problem(d, "exit is missing contracts")

    def test_stop_with_a_dependent_product(self):
        d = sample()
        self.assertEqual(P.check(d), [])
        del get(d, "summit-live")["exit"]["dependents"]
        self.problem(d, "track depends on it")

    def test_fix_and_fund_need_something_to_show(self):
        for pid in ("track", "connect", "ask-billy"):
            d = sample()
            del get(d, pid)["must_show"]
            self.problem(d, "must_show")
        d = sample()
        del get(d, "connect")["cause"]
        self.problem(d, "cause is missing")

    def test_options_include_todays_split(self):
        d = sample()
        del d["options"][3]["last_year"]
        self.problem(d, "last_year")
        d["options"] = d["options"][:2]
        self.problem(d, "at least 3")

    def test_unknown_references(self):
        d = sample()
        get(d, "connect")["evidence"] = ["E99"]
        get(d, "connect")["needed_by"] = ["nope"]
        self.problem(d, "E99")
        self.problem(d, "nope")

    def test_bad_shapes_are_reported_not_raised(self):
        for bad in ([], "x", {}, {"products": "x"}, {"products": [1]}, {"products": [{}, {}, {}], "total": 1, "options": [{}]},
                    {"held_back": 3, "total": 5}, {"unit": 5}, {"products": [{"revenue": 5, "must_show": 1, "exit": 1, "fixed": 1, "evidence": "E1"}]}):
            self.assertTrue(P.check(bad))

    def test_skipped_must_stay_empty(self):
        d = sample()
        d["skipped"] = ["decider"]
        self.problem(d, "skipped by the user")


class Rough(Base):
    def test_missing_parts_become_open_questions(self):
        d = sample("track-team-bets")
        gaps = " ".join(P.auto_gaps(d))
        self.assertIn("exit plan for Tip your courier: contracts, revenue given up, closing date", gaps)
        self.assertIn("Revenue for Tracking and alerts", gaps)
        self.assertIn("9 months old", gaps)
        self.assertIn(P.ROUGH_NOTE, P.auto_warnings(d))
        d["status"] = "draft"
        self.problem(d, "exit is missing")


class Warnings(unittest.TestCase):
    def warns(self, d, text):
        found = P.auto_warnings(d)
        self.assertTrue(any(text in w for w in found), found)

    def test_sample_is_quiet(self):
        self.assertEqual(P.auto_warnings(sample()), [])

    def test_funding_on_an_opinion(self):
        d = sample()
        get(d, "track")["evidence"] = ["E6"]
        self.warns(d, "Track gets more on opinion-level evidence")

    def test_stopping_a_new_bet_points_to_its_tests(self):
        d = sample()
        q = get(d, "summit-live")
        q["kind"], q["evidence"] = "bet", ["E6"]
        self.warns(d, "judge a new bet on its tests")

    def test_deep_cut_on_something_others_need(self):
        d = sample()
        get(d, "route")["next"] = 11
        self.warns(d, "Track and Connect and Ask Billy")

    def test_nothing_moves(self):
        d = sample()
        for q in d["products"]:
            q["next"] = q["now"]
        self.warns(d, "Nothing moves")

    def test_decided_beforehand_on_weak_evidence(self):
        self.warns(sample("track-team-bets"), "decided beforehand by the Head of Sales")


class Sharing(unittest.TestCase):
    def test_sample_is_clean(self):
        self.assertEqual(P.sharing_flags(sample()), [])

    def test_flags(self):
        for text in ("Layoffs are planned for May", "Two people will be laid off", "write to ana@example.com", "between us, he is slow", "before the acquisition"):
            d = sample()
            d["products"][0]["risk"] = text
            self.assertTrue(P.sharing_flags(d), text)

    def test_company_readers_and_a_stop(self):
        d = copy.deepcopy(sample())
        d["readers"] = "company"
        self.assertTrue(any("told first" in f for f in P.sharing_flags(d)))


if __name__ == "__main__":
    unittest.main()
