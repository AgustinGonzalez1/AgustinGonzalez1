import datetime as dt
import os
import sys
import unittest
import xml.dom.minidom

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import today
from src.classify import GENERATED, TEXT, FrameworkMap, language_of, python_frameworks
from src.github_api import GitHubAPIError
from src.scan import CACHE_VERSION, count_lines, scan_commits, summarize
from src.stats import account_age


class Classify(unittest.TestCase):
    def test_generated_files_are_ignored(self):
        for path in ("package-lock.json", "yarn.lock", "app/dist/a.js", "node_modules/x/i.js", "a.min.js", "README.md"):
            self.assertIn(language_of(path), (GENERATED, TEXT), path)
        self.assertEqual(language_of("package-lock.json"), GENERATED)
        self.assertEqual(language_of("cache/commits_cache.json"), GENERATED)
        self.assertEqual(language_of("clases/clase1.mdx"), TEXT)
        self.assertEqual(language_of("src/builder.tsx"), "TypeScript")

    def test_one_framework_per_file(self):
        repo = FrameworkMap(node={"web": ["Next.js", "React"], "api": ["Express"]}, python={"": ["Django"]})
        self.assertEqual(repo.framework_of("web/app/page.tsx"), "Next.js")
        self.assertEqual(repo.framework_of("api/src/index.js"), "Express")
        self.assertEqual(repo.framework_of("tools/run.py"), "Django")
        self.assertIsNone(repo.framework_of("scripts/x.js"))

    def test_frappe_app_with_vue(self):
        repo = FrameworkMap(node={"": ["Vue.js"]}, is_frappe=True)
        self.assertEqual(repo.framework_of("app/sales/doctype/order/order.js"), "Frappe")
        self.assertEqual(repo.framework_of("app/public/js/vue/Tool/store.js"), "Vue.js")
        self.assertEqual(repo.framework_of("app/front/Tool/store.js"), "Vue.js")
        self.assertEqual(repo.framework_of("app/api.py"), "Frappe")

    def test_python_requirements(self):
        self.assertEqual(python_frameworks("requests\nDjango==4.2\n"), ["Django"])
        self.assertEqual(python_frameworks('dependencies = [\n  "fastapi[all]>=0.1",\n]'), ["FastAPI"])
        self.assertEqual(python_frameworks("django-cors-headers==1"), [])


class Summary(unittest.TestCase):
    def test_percentages_add_up_to_100_and_commits_count_once(self):
        langs = ["Python|Frappe", "JavaScript|", "Vue|Vue.js", "HTML|", "CSS|", "SQL|", "Shell|", "PHP|", "Go|", "Java|", "Rust|"]
        counts = {key: [i * 7 + 3, 1] for i, key in enumerate(langs)}
        result = summarize({"a": {"commits": {"1": counts}}, "b": {"commits": {"1": counts}}})
        self.assertEqual(result["commits"], 1)
        self.assertEqual(result["loc_added"], sum(c[0] for c in counts.values()))
        self.assertAlmostEqual(sum(r["percent"] for r in result["technologies"]), 100)
        self.assertEqual(result["technologies"][-1]["name"], "Other")

    def test_each_line_counts_for_one_technology(self):
        counts = {"Vue|Vue.js": [40, 0], "JavaScript|Vue.js": [20, 0], "TypeScript|React": [30, 0], "JavaScript|": [10, 0]}
        result = summarize({"a": {"commits": {"1": counts}}})
        self.assertEqual({r["name"]: r["percent"] for r in result["technologies"]}, {"Vue.js": 60, "React": 30, "JavaScript": 10})

    def test_excluded_commit_keeps_no_lines(self):
        result = summarize({"a": {"commits": {"1": {"Python|": [9, 0]}, "2": {"Vue|": [1, 0]}}}}, {"1"})
        self.assertEqual((result["commits"], result["loc_added"]), (2, 1))

    def test_count_lines(self):
        files = [("a.py", 5, 1), ("b.py", 2, 0), ("package-lock.json", 9000, 0)]
        self.assertEqual(count_lines(files, FrameworkMap()), {"Python|": [7, 1], "~generated|": [9000, 0]})

    def test_text_counts_in_totals_but_not_in_percentages(self):
        scanned = {"a": {"commits": {"1": {"Python|": [10, 0], "~text|": [5, 2], "~generated|": [900, 0]}}}}
        result = summarize(scanned)
        self.assertEqual((result["loc_added"], result["loc_deleted"]), (15, 2))
        self.assertEqual(result["technologies"], [{"name": "Python", "percent": 100.0}])
        self.assertEqual(summarize(scanned, count_generated=True)["loc_added"], 915)


class FailingAPI:
    def graphql(self, *args):
        raise GitHubAPIError("boom")


class Scan(unittest.TestCase):
    repo = {"id": "R", "nameWithOwner": "o/n", "branch_oid": "x", "count": 2, "head": "new"}

    def test_failed_repo_keeps_old_data(self):
        old = {"head": "old", "count": 1, "commits": {"1": {}}}
        cached = {"_version": CACHE_VERSION, "repos": {"R": old}}
        self.assertEqual(scan_commits(FailingAPI(), "me", [self.repo], cached, None), {"R": old})

    def test_never_publishes_incomplete_numbers(self):
        with self.assertRaises(GitHubAPIError):
            scan_commits(FailingAPI(), "me", [self.repo], {}, None)


class Card(unittest.TestCase):
    def test_account_age(self):
        age = lambda a, b: account_age(dt.date(*a), dt.date(*b))
        self.assertEqual(age((2022, 12, 15), (2026, 12, 28)), "4 years, 13 days")
        self.assertEqual(age((2022, 12, 15), (2026, 12, 14)), "3 years, 11 months, 29 days")
        self.assertEqual(age((2024, 1, 31), (2024, 3, 1)), "1 month, 1 day")

    def test_readme_links_to_every_contact(self):
        with open(os.path.join(today.ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for contact in (today.CONTACT_PORTFOLIO, today.CONTACT_LINKEDIN, "mailto:" + today.CONTACT_EMAIL):
            self.assertIn(contact + '"', readme)
        for name, (label, value) in today.BUTTONS.items():
            self.assertIn(f"/buttons/{name}_dark.svg", readme)
            xml.dom.minidom.parseString(today.render_button(label, value, 2, "light"))

    def test_svgs_are_valid_and_deterministic(self):
        for mode in ("dark", "light"):
            svg = today.render_svg(today.mock_stats(), mode)
            xml.dom.minidom.parseString(svg)
            self.assertEqual(svg, today.render_svg(today.mock_stats(), mode))


if __name__ == "__main__":
    unittest.main()
