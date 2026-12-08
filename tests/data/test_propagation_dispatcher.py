# by IQ Online Studio, github.com/iqonli/vers

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import dispatch_source_propagation as dispatcher


class DispatcherTests(unittest.TestCase):
    def test_finds_only_the_exact_batch_run(self):
        runs = [
            {"display_title": "Source propagation #123-01", "id": 1},
            {"display_title": "Source propagation #123-02", "id": 2},
        ]
        self.assertEqual(dispatcher.find_child_run(runs, "123-02")["id"], 2)
        self.assertIsNone(dispatcher.find_child_run(runs, "123-03"))

    def test_only_successful_propagation_matched_job_stops_dispatch(self):
        self.assertTrue(dispatcher.has_matching_job([
            {"name": "Test", "conclusion": "success"},
            {"name": "Propagation matched", "conclusion": "success"},
        ]))
        self.assertFalse(dispatcher.has_matching_job([
            {"name": "Propagation matched", "conclusion": "skipped"},
        ]))
        self.assertFalse(dispatcher.has_matching_job([
            {"name": "Test", "conclusion": "success"},
        ]))


if __name__ == "__main__":
    unittest.main()
