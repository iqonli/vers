#!/usr/bin/env python3
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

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
        if path == "/bad/demo.json":
            self.send(200, '{"schemaVer":999,"app":"demo"}')
        elif path == "/bad/vers.json":
            self.send(200, '{"schemaVer":999,"apps":{}}')
        elif path == "/demo.json":
            self.send(200, REMOTE_TEXT)
        elif path == "/vers.json":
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
