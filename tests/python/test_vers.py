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

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath("lib/python"))
from vers import VersClient, VersError, valid_app

BASE = os.environ.get("VERS_TEST_URL", "http://127.0.0.1:8765")
CLIENT = VersClient([BASE + "/bad", BASE], timeout=2)
REMOTE = {
    "schemaVer": 1, "app": "demo", "name": "Demo App", "verCode": 2,
    "verDate": "2026-12-07", "verName": "1.2-3+4_5",
    "verFull": "1.10.0_2", "note": "from-json"
}

class VersTests(unittest.TestCase):
    def test_sources(self):
        from unittest.mock import patch
        c = VersClient()
        with patch.object(c, '_request') as request:
            self.assertEqual(c.check({'schemaVer':1, 'app':'demo', 'verCode':1})['status'], 'ERROR')
            request.assert_not_called()
        values = [BASE + '/bad/']
        c.set_sources(values)
        values.clear()
        self.assertEqual(c.sources, (BASE+'/bad',))
        c.add_sources([BASE+'/'])
        self.assertEqual(c.sources, (BASE+'/bad',BASE))
        self.assertEqual(c.get_app('demo'), REMOTE)
        c.add_sources([])
        self.assertEqual(len(c.sources),2)
        c.set_sources([])
        with self.assertRaisesRegex(VersError, 'no data sources configured'):
            c.get_app('demo')
        self.assertEqual(VersClient().sources, ())

    def test_identifier_validation(self):
        self.assertTrue(valid_app("demo.app_1"))
        for value in ("", ".", "..", "Demo", "demo/", "con", "com1", "name."):
            self.assertFalse(valid_app(value))

    def test_fetch_interfaces_and_fallback(self):
        self.assertEqual(CLIENT.get_app("demo"), REMOTE)
        self.assertEqual(CLIENT.get_raw_app("demo"), json.dumps(REMOTE, separators=(",", ":")))
        self.assertEqual(CLIENT.get_field("demo", "note"), "from-json")
        self.assertEqual(CLIENT.get_field_text("demo", "note"), "plain text; not JSON\n")
        self.assertEqual(CLIENT.get_field_text("demo", "empty"), "")
        self.assertEqual(CLIENT.get_all()["apps"]["demo"]["app"], "demo")
        self.assertIn('"schemaVer":1', CLIENT.get_raw_all())

    def test_vers_app_and_all_are_distinct(self):
        self.assertEqual(CLIENT.get_app("vers")["verCode"], 7)
        self.assertIn("apps", CLIENT.get_all())

    def test_version_direction_and_priority(self):
        local = dict(REMOTE, verCode=1, verDate="1900-01-01", verFull="0")
        result = CLIENT.check(json.dumps(local))
        self.assertEqual((result["status"], result["comparedBy"]), ("UPDATE", "verCode"))
        local["verCode"] = 3
        self.assertEqual(CLIENT.check(json.dumps(local))["status"], "OLDER")
        local["verCode"] = 2
        self.assertEqual(CLIENT.check(json.dumps(local))["status"], "SAME")

    def test_fallback_fields_and_separator_order(self):
        local = {"schemaVer": 1, "app": "demo", "verCode": -1,
                 "verDate": "invalid", "verName": "1.2+3-4_5", "verFull": "1.9.0_1"}
        result = CLIENT.check(json.dumps(local))
        self.assertEqual((result["status"], result["comparedBy"]), ("UPDATE", "verFull"))
        local["verFull"] = "1.11.0_1"
        result = CLIENT.check(json.dumps(local))
        self.assertEqual((result["status"], result["comparedBy"]), ("OLDER", "verFull"))

    def test_date_offset_and_incomparable(self):
        local = {"schemaVer": 1, "app": "demo", "verCode": -1,
                 "verDate": "2026-12-07T01:00:00+01:00"}
        result = CLIENT.check(json.dumps(local))
        self.assertEqual((result["status"], result["comparedBy"]), ("SAME", "verDate"))
        result = CLIENT.check('{"schemaVer":1,"app":"demo"}')
        self.assertEqual(result["status"], "ERROR")
        self.assertIsNotNone(result["source"])

    def test_invalid_input(self):
        with self.assertRaises(VersError):
            CLIENT.get_app("../demo")
        self.assertEqual(CLIENT.check("{}")["status"], "ERROR")


class ConformanceTests(unittest.TestCase):
    def test_shared_cases(self):
        from pathlib import Path
        cases = json.loads(Path("tests/conformance.json").read_text(encoding="utf-8"))
        for i, case in enumerate(cases):
            with self.subTest(case=case["name"]):
                client = VersClient([BASE + "/case/" + str(i), BASE], timeout=2)
                result = client.check(case["local"])
                self.assertEqual((result["status"], result["comparedBy"]), (case["status"], case["field"]))
                self.assertEqual(result["source"], BASE + "/case/" + str(i))
                self.assertEqual(result["remote"], case["remote"])

    def test_shared_identifiers(self):
        from pathlib import Path
        ids = json.loads(Path("tests/identifiers.json").read_text(encoding="utf-8"))
        for value in ids['valid']:
            self.assertTrue(valid_app(value), repr(value))
        for value in ids['invalid']:
            self.assertFalse(valid_app(value), repr(value))

    def test_transport_fallback(self):
        from pathlib import Path
        for i, c in enumerate(json.loads(Path("tests/transport.json").read_text(encoding="utf-8"))):
            with self.subTest(case=c["name"]):
                client = VersClient([BASE+"/transport/"+str(i), BASE])
                self.assertEqual(client.get_app("demo"), REMOTE)
                self.assertEqual(client.get_all()["apps"]["demo"]["verCode"], 2)
                with self.assertRaises(VersError):
                    VersClient([BASE+"/transport/"+str(i)]).get_app("demo")

    def test_fields(self):
        c = VersClient([BASE + "/fields/missing", BASE + "/fields/good"])
        for key, expected in {"": "empty-key", "flag": False, "nil": None, "list": [False, None, {"a": 1}]}.items():
            self.assertEqual(c.get_field("demo", key), expected)
        self.assertEqual(c.get_all()["apps"]["demo"]["stamp"], "2024-01-01T00:00:00Z")
        self.assertEqual(VersClient([BASE+"/redirect"]).get_app("demo")["app"], "demo")

if __name__ == "__main__":
    unittest.main()
