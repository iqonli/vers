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
import test_source_propagation as checker


def document(body, status=200):
    body = body if isinstance(body, bytes) else body.encode("utf-8")
    return {
        "source": "",
        "filename": "",
        "url": "",
        "final_url": "",
        "status": status,
        "ok": status == 200,
        "bytes": len(body),
        "sha256": "",
        "body": body,
        "error": "" if status == 200 else f"HTTP {status}",
        "ms": 1.0,
    }


class SourcePropagationTests(unittest.TestCase):
    def setUp(self):
        self.raw = checker.RAW_BASE
        self.mirror_a = "https://mirror-a.example"
        self.mirror_b = "https://mirror-b.example"
        self.mirror_c = "https://mirror-c.example"
        self.bodies = {
            (self.raw, "ezcd.json"): document('{"app":"ezcd","verCode":24}'),
            (self.raw, "all.json"): document('{"schemaVer":1,"apps":{"ezcd":{"verCode":24}}}'),
        }

    def fetcher(self, mapping):
        def fetch(source, filename, batch_id, timeout):
            value = mapping.get((source, filename))
            if value is None:
                return document("unavailable", 503)
            result = dict(value)
            result["source"] = source
            result["filename"] = filename
            result["url"] = f"{source}/{filename}"
            return result
        return fetch

    def test_any_stale_successful_payload_prevents_early_stop(self):
        mapping = dict(self.bodies)
        for filename in checker.FILES:
            mapping[(self.mirror_a, filename)] = document(self.bodies[(self.raw, filename)]["body"])
            mapping[(self.mirror_b, filename)] = document(self.bodies[(self.raw, filename)]["body"])
        mapping[(self.mirror_b, "all.json")] = document('{"schemaVer":1,"apps":{}}')
        result = checker.run_test(
            [self.raw, self.mirror_a, self.mirror_b, self.mirror_c],
            "test-1", fetcher=self.fetcher(mapping),
        )
        self.assertFalse(result["all_match"])
        self.assertEqual(result["accessible_mirror_count"], 2)
        stale = next(row for row in result["sources"] if row["source"] == self.mirror_b)
        self.assertFalse(stale["documents"]["all.json"]["matches_authority"])

    def test_all_successful_mirror_payloads_matching_allows_early_stop(self):
        mapping = dict(self.bodies)
        for filename in checker.FILES:
            mapping[(self.mirror_a, filename)] = document(self.bodies[(self.raw, filename)]["body"])
        mapping[(self.mirror_b, "ezcd.json")] = document(self.bodies[(self.raw, "ezcd.json")]["body"])
        mapping[(self.mirror_b, "all.json")] = document("not available", 404)
        result = checker.run_test(
            [self.raw, self.mirror_a, self.mirror_b],
            "test-2", fetcher=self.fetcher(mapping),
        )
        self.assertTrue(result["all_match"])
        self.assertEqual(result["accessible_mirror_count"], 1)
        self.assertEqual(result["successful_mirror_payload_count"], 3)

    def test_raw_only_does_not_satisfy_mirror_propagation(self):
        result = checker.run_test(
            [self.raw], "test-3", fetcher=self.fetcher(self.bodies)
        )
        self.assertFalse(result["all_match"])

    def test_authority_failure_prevents_comparison_success(self):
        mapping = dict(self.bodies)
        mapping[(self.raw, "all.json")] = document("raw unavailable", 503)
        for filename in checker.FILES:
            mapping[(self.mirror_a, filename)] = document("anything")
        result = checker.run_test(
            [self.raw, self.mirror_a], "test-4", fetcher=self.fetcher(mapping)
        )
        self.assertFalse(result["authority_ok"])
        self.assertFalse(result["all_match"])

    def test_report_contains_actual_response_body_and_hash(self):
        mapping = dict(self.bodies)
        for filename in checker.FILES:
            mapping[(self.mirror_a, filename)] = document(self.bodies[(self.raw, filename)]["body"])
        result = checker.run_test(
            [self.raw, self.mirror_a], "test-5", fetcher=self.fetcher(mapping)
        )
        markdown = checker.report_markdown(result)
        self.assertIn('{"app":"ezcd","verCode":24}', markdown)
        self.assertIn("SHA-256", markdown)
        self.assertIn("MATCH", markdown)


if __name__ == "__main__":
    unittest.main()
