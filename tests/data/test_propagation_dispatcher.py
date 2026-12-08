# MIT License
#
# Copyright (c) 2026 IQ Online Studio
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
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
