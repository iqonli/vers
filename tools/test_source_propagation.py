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

"""Compare live ezcd.json and all.json responses from GLOBAL sources with GitHub Raw."""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

RAW_BASE = "https://raw.githubusercontent.com/iqonli/vers/main/a"
FILES = ("ezcd.json", "all.json")


def local_time():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def request_url(source, filename, batch_id):
    query = urllib.parse.urlencode({
        "__vers_source_propagation": f"{batch_id}-{time.time_ns()}"
    })
    return f"{source.rstrip('/')}/{filename}?{query}"


def fetch_document(source, filename, batch_id, timeout=8):
    url = request_url(source, filename, batch_id)
    started = time.perf_counter()
    result = {
        "source": source, "filename": filename, "url": url, "final_url": "",
        "status": None, "ok": False, "bytes": 0, "sha256": "", "body": b"",
        "error": "", "ms": 0.0,
    }
    request = urllib.request.Request(url, headers={
        "Accept": "application/json, */*;q=0.8",
        "Accept-Encoding": "identity",
        "Cache-Control": "no-cache, no-store, max-age=0",
        "Pragma": "no-cache",
        "User-Agent": "iqonli-vers-source-propagation-test/1",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result["status"] = response.status
            result["final_url"] = response.geturl()
            result["body"] = response.read()
            result["ok"] = response.status == 200
            if not result["ok"]:
                result["error"] = f"Expected HTTP 200, received {response.status}"
    except urllib.error.HTTPError as error:
        result["status"] = error.code
        result["final_url"] = error.geturl()
        try:
            result["body"] = error.read()
        except Exception:
            pass
        result["error"] = f"HTTP {error.code}: {error.reason}"
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"

    result["bytes"] = len(result["body"])
    if result["body"]:
        result["sha256"] = hashlib.sha256(result["body"]).hexdigest()
    result["ms"] = (time.perf_counter() - started) * 1000
    return result


def fetch_pair(source, batch_id, timeout, fetcher):
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {
            filename: pool.submit(fetcher, source, filename, batch_id, timeout)
            for filename in FILES
        }
        return {filename: future.result() for filename, future in futures.items()}


def compare_document(document, authority):
    result = dict(document)
    result["matches_authority"] = bool(
        document["ok"] and authority["ok"] and document["body"] == authority["body"]
    )
    return result


def probe_source(source, baseline, batch_id, timeout, fetcher):
    if source.rstrip("/") == RAW_BASE:
        documents = {filename: dict(baseline[filename]) for filename in FILES}
    else:
        documents = fetch_pair(source, batch_id, timeout, fetcher)
    documents = {
        filename: compare_document(documents[filename], baseline[filename])
        for filename in FILES
    }
    return {
        "source": source,
        "is_authority": source.rstrip("/") == RAW_BASE,
        "accessible": all(documents[name]["ok"] for name in FILES),
        "matches": all(documents[name]["matches_authority"] for name in FILES),
        "documents": documents,
    }


def run_test(sources, batch_id, timeout=8, fetcher=None):
    if fetcher is None:
        fetcher = fetch_document
    sources = list(sources)
    if not sources or len(sources) != len(set(sources)):
        raise ValueError("GLOBAL sources must be a non-empty list without duplicates")
    if RAW_BASE not in [source.rstrip("/") for source in sources]:
        raise ValueError("GLOBAL sources must include the authoritative GitHub Raw URL")

    started_at = local_time()
    baseline = fetch_pair(RAW_BASE, batch_id, timeout, fetcher)
    authority_ok = all(baseline[name]["ok"] for name in FILES)

    def probe(source):
        return probe_source(source, baseline, batch_id, timeout, fetcher)

    with ThreadPoolExecutor(max_workers=min(12, len(sources))) as pool:
        rows = list(pool.map(probe, sources))

    successful_mirror_payloads = [
        document
        for row in rows if not row["is_authority"]
        for document in row["documents"].values() if document["ok"]
    ]
    accessible_mirror_count = sum(
        1 for row in rows if not row["is_authority"] and row["accessible"]
    )
    matching_mirror_count = sum(
        1 for row in rows
        if not row["is_authority"] and row["accessible"] and row["matches"]
    )
    all_match = bool(
        authority_ok
        and successful_mirror_payloads
        and all(document["matches_authority"] for document in successful_mirror_payloads)
    )
    return {
        "batch_id": batch_id,
        "started_at": started_at,
        "finished_at": local_time(),
        "authority": RAW_BASE,
        "authority_ok": authority_ok,
        "accessible_mirror_count": accessible_mirror_count,
        "matching_mirror_count": matching_mirror_count,
        "successful_mirror_payload_count": len(successful_mirror_payloads),
        "all_match": all_match,
        "sources": rows,
    }


def body_text(document):
    return document["body"].decode("utf-8", errors="replace")


def markdown_fence(value):
    runs = re.findall(chr(96) + r"+", value)
    fence = chr(96) * max(3, max((len(run) for run in runs), default=0) + 1)
    return f"{fence}text\n{value}\n{fence}"


def report_markdown(result):
    tick = chr(96)
    lines = [
        "# ezCD source propagation test",
        "",
        f"- Batch: {tick}{result['batch_id']}{tick}",
        f"- Started: {result['started_at']}",
        f"- Finished: {result['finished_at']}",
        f"- Authority: {tick}{result['authority']}{tick}",
        f"- GitHub Raw baseline: **{'OK' if result['authority_ok'] else 'FAILED'}**",
        f"- Fully accessible mirrors: {result['accessible_mirror_count']}",
        f"- Fully accessible mirrors already matching: {result['matching_mirror_count']}",
        f"- Successful mirror file responses: {result['successful_mirror_payload_count']}",
        f"- Early-stop condition: **{'MATCH' if result['all_match'] else 'NOT MET'}**",
        "",
        "Comparison is byte-for-byte against the two GitHub Raw response bodies. Each request uses a unique query string and no-cache headers.",
        "",
        "| Source | ezcd HTTP | ezcd vs Raw | all HTTP | all vs Raw | Both accessible |",
        "|---|---:|---|---:|---|---|",
    ]
    for row in result["sources"]:
        ezcd = row["documents"]["ezcd.json"]
        all_json = row["documents"]["all.json"]
        lines.append(
            f"| {row['source']} | {ezcd['status'] or '—'} | "
            f"{'MATCH' if ezcd['matches_authority'] else 'DIFF/UNAVAILABLE'} | "
            f"{all_json['status'] or '—'} | "
            f"{'MATCH' if all_json['matches_authority'] else 'DIFF/UNAVAILABLE'} | "
            f"{'YES' if row['accessible'] else 'NO'} |"
        )

    for row in result["sources"]:
        lines.extend(["", f"## {row['source']}", ""])
        if row["is_authority"]:
            lines.append("This is the authoritative GitHub Raw source.")
        for filename in FILES:
            document = row["documents"][filename]
            lines.extend([
                "",
                f"### {tick}{filename}{tick}",
                "",
                f"- Requested URL: {document['url']}",
                f"- Final URL: {document['final_url'] or '—'}",
                f"- HTTP: {document['status'] or '—'}",
                f"- Bytes: {document['bytes']}",
                f"- SHA-256: {document['sha256'] or '—'}",
                f"- Compared with GitHub Raw: **{'MATCH' if document['matches_authority'] else 'DIFF/UNAVAILABLE'}**",
                f"- Latency: {document['ms']:.2f} ms",
            ])
            if document["error"]:
                lines.append(f"- Error: {document['error']}")
            lines.extend(["", "Actual response body:", ""])
            text = body_text(document) if document["body"] else "<empty body>"
            lines.append(markdown_fence(text))
    return "\n".join(lines) + "\n"


def serializable(result):
    converted = dict(result)
    rows = []
    for row in result["sources"]:
        converted_row = dict(row)
        converted_row["documents"] = {}
        for filename, document in row["documents"].items():
            converted_document = {
                key: value for key, value in document.items() if key != "body"
            }
            converted_document["body_text"] = body_text(document)
            converted_document["body_base64"] = base64.b64encode(document["body"]).decode("ascii")
            converted_row["documents"][filename] = converted_document
        rows.append(converted_row)
    converted["sources"] = rows
    return converted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-id", required=True)
    parser.add_argument("--orchestrator-run-id", default="")
    parser.add_argument("--timeout", type=float, default=8)
    parser.add_argument("--output-dir", default="artifacts")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    sources_data = json.loads((root / "lib/sources.json").read_text(encoding="utf-8"))
    result = run_test(sources_data["GLOBAL"], args.batch_id, args.timeout)
    result["orchestrator_run_id"] = args.orchestrator_run_id

    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "source-propagation-log.md").write_text(
        report_markdown(result), encoding="utf-8"
    )
    (output / "source-propagation-log.json").write_text(
        json.dumps(serializable(result), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output / "all-match.txt").write_text(
        "true\n" if result["all_match"] else "false\n", encoding="utf-8"
    )
    print(
        f"batch={args.batch_id} accessible_mirrors={result['accessible_mirror_count']} "
        f"matching_mirrors={result['matching_mirror_count']} all_match={result['all_match']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
