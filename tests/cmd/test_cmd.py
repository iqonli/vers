# by IQ Online Studio, github.com/iqonli/vers

"""Exercise the actual CMD -> Windows PowerShell entry point."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import urllib.request

BASE = "http://127.0.0.1:8765"
WRAPPER = str(Path("lib/cmd/vers.cmd"))


def invoke(command, *args, source=BASE):
    result = subprocess.run([os.environ["COMSPEC"], "/d", "/c", WRAPPER,
                             "-Command", command, "-Sources", source, *args],
                            capture_output=True, check=True)
    return result.stdout


assert json.loads(invoke("app", "-App", "demo"))["name"] == "Demo App"
assert invoke("raw-app", "-App", "demo") == urllib.request.urlopen(BASE+"/demo.json").read()
assert invoke("raw-all") == urllib.request.urlopen(BASE+"/all.json").read()
assert invoke("field-text", "-App", "demo", "-Field", "empty") == b""
assert invoke("field-text", "-App", "demo", "-Field", "note") == b"plain text; not JSON\n"
assert json.loads(invoke("field", "-App", "demo", "-Field", "note")) == "from-json"
assert json.loads(invoke("all"))["apps"]["demo"]["verCode"] == 2

cases = json.loads(Path("tests/conformance.json").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory(prefix="vers-cmd-") as directory:
    local = Path(directory)/"local.json"
    for i, c in enumerate(cases):
        local.write_text(json.dumps(c["local"], ensure_ascii=True), encoding="utf-8")
        source = BASE+"/case/"+str(i)
        got = json.loads(invoke("check", "-LocalJson", str(local), source=source))
        assert (got["Status"], got["ComparedBy"], got["Source"]) == (c["status"], c["field"], source), (c["name"], got)
print(f"CMD: PASS ({len(cases)} shared cases)")

empty = subprocess.run([os.environ['COMSPEC'],'/d','/c',WRAPPER,'-Command','app','-App','demo'],capture_output=True)
assert empty.returncode != 0
assert b'no data sources configured' in empty.stderr
assert json.loads(invoke('app','-App','demo','-AddSources',BASE,source=BASE+'/bad'))['verCode'] == 2
