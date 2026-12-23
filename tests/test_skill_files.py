import json
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(REPO, "fund-or-not")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class SkillFileTests(unittest.TestCase):
    def test_frontmatter(self):
        with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as fh:
            head = fh.read().split("\n---", 1)[0]
        self.assertIn("name: fund-or-not", head)
        desc = re.search(r"^description: (.+)$", head, re.M).group(1)
        self.assertLessEqual(len(desc), 1024)
        self.assertNotRegex(desc, r"[<>]")

    def test_referenced_files_exist(self):
        with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as fh:
            text = fh.read()
        for ref in set(re.findall(r"`((?:references|scripts|schemas|assets)/[\w./-]+)`", text)):
            if "<" in ref:
                continue
            self.assertTrue(os.path.exists(os.path.join(SKILL, ref)), ref)

    def test_bundled_example_matches_repo_example(self):
        a = load(os.path.join(SKILL, "assets", "example-portfolio.json"))
        b = load(os.path.join(REPO, "examples", "vertigoat-next-year", "portfolio.json"))
        self.assertEqual(a, b)

    def test_example_matches_schema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema not installed")
        schema = load(os.path.join(SKILL, "schemas", "portfolio.schema.json"))
        for name in ("vertigoat-next-year", "track-team-bets"):
            jsonschema.validate(load(os.path.join(REPO, "examples", name, "portfolio.json")), schema)


if __name__ == "__main__":
    unittest.main()
