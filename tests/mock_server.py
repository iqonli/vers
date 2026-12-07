#!/usr/bin/env python3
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, unquote
from pathlib import Path
CASES = json.loads(Path(__file__).with_name("conformance.json").read_text(encoding="utf-8"))
TRANSPORT = json.loads(Path(__file__).with_name("transport.json").read_text(encoding="utf-8"))

REMOTE = {
    "schemaVer": 1,
    "app": "demo",
    "name": "Demo App",
    "verCode": 2,
    "verDate": "2026-12-07",
    "verName": "1.2-3+4_5",
    "verFull": "1.10.0_2",
    "note": "from-json",
}
REMOTE_TEXT = json.dumps(REMOTE, ensure_ascii=False, separators=(",", ":"))
ALL_TEXT = json.dumps({
    "schemaVer": 1,
    "apps": {"demo": {k: v for k, v in REMOTE.items() if k != "schemaVer"}}
}, ensure_ascii=False, separators=(",", ":"))

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith("/transport/"):
            c = TRANSPORT[int(path.split("/")[2])]
            self.send(c["status"], c["all" if path.endswith("all.json") else "app"])
        elif path == "/demo/ids.txt":
            self.send(200, Path(__file__).with_name("identifiers.json").read_text(encoding="utf-8"))
        elif path == "/demo/transport.txt":
            self.send(200, json.dumps(TRANSPORT))
        elif path.startswith("/case/"):
            index = int(path.split("/")[2])
            self.send(200, json.dumps(CASES[index]["remote"], ensure_ascii=False))
        elif path in ("/conformance.json", "/demo/cases.txt"):
            self.send(200, json.dumps(CASES, ensure_ascii=False))
        elif path.startswith("/fields/"):
            record = dict(schemaVer=1, app="demo", stamp="2024-01-01T00:00:00Z")
            if path.startswith("/fields/good/"):
                record.update({"": "empty-key", "flag": False, "nil": None, "list": [False, None, {"a": 1}]})
            if path.endswith("all.json"):
                record.pop("schemaVer")
                record = {"schemaVer":1,"apps":{"demo":record}}
            self.send(200, json.dumps(record))
        elif path == "/redirect/demo.json":
            self.send_response(302)
            self.send_header("Location", "/demo.json")
            self.end_headers()
        elif path == "/bad/demo.json":
            self.send(200, '{"schemaVer":999,"app":"demo"}')
        elif path == "/bad/all.json":
            self.send(200, '{"schemaVer":999,"apps":{}}')
        elif path == "/demo.json":
            self.send(200, REMOTE_TEXT)
        elif path == "/vers.json":
            self.send(200, '{"schemaVer":1,"app":"vers","verCode":7}')
        elif path == "/all.json":
            self.send(200, ALL_TEXT)
        elif path == "/demo/name.txt":
            self.send(200, "Demo App TXT\n")
        elif path == "/demo/note.txt":
            self.send(200, "plain text; not JSON\n")
        elif path == "/demo/empty.txt":
            self.send(200, "")
        else:
            self.send(404, "not found")

    def send(self, status, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
