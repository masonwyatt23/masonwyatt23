import hashlib
import importlib.util
import json
import tempfile
from unittest.mock import patch
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

spec = importlib.util.spec_from_file_location("metrics", Path(__file__).with_name("update-metrics.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def repo(name, stars=0, **kwargs):
    return {"name": name, "stargazers_count": stars, "private": False, "fork": False, "archived": False, **kwargs}

class MetricsTests(unittest.TestCase):
    def test_scope(self):
        row = m.snapshot([repo("spool", 11), repo("another", 5), repo("private", 500, private=True), repo("fork", 700, fork=True), repo("archive", 900, archived=True)], "2026-12-28")
        self.assertEqual((row["repositories"], row["total"], row["spool"]), (2,16,11))
    def test_missing_and_duplicate(self):
        with self.assertRaises(ValueError):
            m.snapshot([repo("other", 1)], "2026-12-28")
        with self.assertRaises(ValueError):
            m.snapshot([repo("spool", 1), repo("spool", 2)], "2026-12-28")
    def test_history_replaces_same_day_and_preserves_prior(self):
        first = m.snapshot([repo("spool", 1)], "2026-12-27")
        later = m.snapshot([repo("spool", 2)], "2026-12-28")
        newest = m.snapshot([repo("spool", 3)], "2026-12-28")
        self.assertEqual(m.update_history([first, later], newest), [first, newest])
        with self.assertRaises(ValueError):
            m.update_history([first, newest], first)
    def test_plain_text_summary(self):
        row = m.snapshot([repo("spool", 11)], "2026-12-28")
        text = "before\n<!-- metrics-summary:start -->\nstale\n<!-- metrics-summary:end -->\nafter"
        updated = m.markdown_summary(text,[row])
        self.assertIn("First measured snapshot (2026-12-28 UTC)",updated)
        self.assertIn("11 combined stars",updated)
        self.assertTrue(updated.startswith("before"))
        self.assertTrue(updated.endswith("after"))
        self.assertEqual(m.markdown_summary(updated,[row]),updated)
        with self.assertRaises(ValueError):
            m.markdown_summary("bad", [row])

    def test_archive_refresh_leaves_profile_readme_bytes_untouched(self):
        # Run the actual entry point with synthetic public inventory and no network.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            out = root / "assets/profile"
            out.mkdir(parents=True)
            history = out / "stars-history.json"
            original = "<p>Minimal profile · Spool</p>\r\n".encode("utf-8")
            readme = root / "README.md"
            readme.write_bytes(original)
            input_file = root / "inventory.json"
            input_file.write_text(json.dumps([repo("spool", 12), repo("another", 3)]))
            with patch.object(m, "ROOT", root), patch.object(m, "OUT", out), \
                    patch.object(m, "HISTORY", history), \
                    patch.object(m.sys, "argv", ["update-metrics.py", str(input_file)]), \
                    patch.object(m, "repos", side_effect=AssertionError("Unexpected network collection")):
                m.main()
                self.assertEqual(readme.read_bytes(), original)
                first_history = history.read_bytes()
                first_card = (out / "community.svg").read_bytes()
                latest = json.loads(first_history)[-1]
                self.assertEqual((latest["spool"], latest["total"]), (12, 15))
                ET.fromstring(first_card)
                m.main()
                self.assertEqual(readme.read_bytes(), original)
                self.assertEqual(history.read_bytes(), first_history)
                self.assertEqual((out / "community.svg").read_bytes(), first_card)

    def test_zero_and_nonzero_render(self):
        row = m.snapshot([repo("spool")], "2026-12-28")
        self.assertIn("Tracking starts today", m.chart([row]))
        ET.fromstring(m.chart([row]))
        later = m.snapshot([repo("spool", 2)], "2026-12-29")
        ET.fromstring(m.chart([row,later]))


    def test_refresh_only_publishes_changes_or_new_days(self):
        row = m.snapshot([repo("spool", 9)], "2026-12-28")
        before = m.record([], row, "2026-12-28T15:01:02Z")
        # A rerun must not create a timestamp-only commit.
        self.assertEqual(before, m.record(before, row, "2026-12-28T16:00:00Z"))
        with self.assertRaises(ValueError):
            m.record(before, row, "2026-12-28T15:01:01Z")
        changed = m.snapshot([repo("spool", 8)], "2026-12-28")
        after = m.record(before, changed, "2026-12-28T17:00:00Z")
        self.assertEqual(len(after), 1)
        self.assertEqual(after[0]["spool"], 8)
        later = m.record(after, dict(changed, date="2026-12-30"), "2026-12-30T01:00:00Z")
        self.assertEqual([r["date"] for r in later], ["2026-12-28", "2026-12-30"])
        self.assertEqual(later[0], after[0])

    def test_card_and_summary_share_observation_and_image_version(self):
        first = m.snapshot([repo("spool", 10)], "2026-12-28")
        current = m.snapshot([repo("spool", 8), repo("phantom", 4)], "2026-12-30")
        rows = m.record([first], current, "2026-12-30T01:02:03Z")
        svg = m.chart(rows)
        root = ET.fromstring(svg)
        self.assertIn("Since 2026-12-28", svg)
        self.assertIn("Ashlr +2", svg)
        self.assertIn("Spool -2", svg)
        self.assertFalse(any(el.tag.endswith(("script", "image")) for el in root.iter()))
        old = "<!-- metrics-summary:start -->old<!-- metrics-summary:end -->"
        new = m.markdown_summary(old, rows)
        for result in (svg, new):
            self.assertIn("2026-12-30 01:02:03 UTC", result)
        tag = "community.svg?v=" + hashlib.sha256((svg + "\n").encode()).hexdigest()[:12]
        self.assertIn(tag, new)
        self.assertNotIn(tag, m.markdown_summary(old, [first]))
        self.assertEqual(m.markdown_summary(new, rows), new)

if __name__ == "__main__":
    unittest.main()
