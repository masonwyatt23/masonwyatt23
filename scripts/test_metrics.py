import importlib.util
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

    def test_zero_and_nonzero_render(self):
        row = m.snapshot([repo("spool")], "2026-12-28")
        self.assertIn("Tracking starts today", m.chart([row]))
        ET.fromstring(m.chart([row]))
        later = m.snapshot([repo("spool", 2)], "2026-12-29")
        ET.fromstring(m.chart([row,later]))

if __name__ == "__main__":
    unittest.main()
