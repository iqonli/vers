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

"""Dispatch independent source-propagation checks on a fixed one-minute cadence."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request


def api_request(method, path, payload=None, timeout=20):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN is required")
    api_base = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "iqonli-vers-propagation-dispatcher/1",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        api_base + path, data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            return json.loads(body.decode("utf-8")) if body else None
    except urllib.error.HTTPError as error:
        try:
            detail = error.read().decode("utf-8", errors="replace")
        except Exception:
            detail = str(error)
        raise RuntimeError(f"GitHub API HTTP {error.code}: {detail}") from error


def find_child_run(runs, batch_id):
    expected = f"Source propagation #{batch_id}"
    return next((run for run in runs if run.get("display_title") == expected), None)


def has_matching_job(jobs):
    return any(
        job.get("name") == "Propagation matched" and job.get("conclusion") == "success"
        for job in jobs
    )


class Orchestrator:
    def __init__(self, repository, parent_run_id, workflow, interval, duration, max_runs, poll):
        self.repository = repository
        self.parent_run_id = str(parent_run_id)
        self.workflow = workflow
        self.interval = interval
        self.duration = duration
        self.max_runs = max_runs
        self.poll = poll
        self.started = time.monotonic()
        self.deadline = self.started + duration
        self.batches = []
        self.checked_runs = set()
        self.lines = [
            "# Source propagation dispatch log",
            "",
            f"- Repository: {repository}",
            f"- Parent run: {parent_run_id}",
            f"- Started: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
            f"- Cadence: one independent workflow dispatch every {interval} seconds",
            f"- Maximum window: {duration} seconds",
            f"- Maximum checks: {max_runs}",
            "",
        ]

    def log(self, message):
        elapsed = time.monotonic() - self.started
        self.lines.append(f"- +{elapsed:07.2f}s {message}")
        print(message, flush=True)

    def dispatch(self, batch_id):
        workflow = urllib.parse.quote(self.workflow, safe="")
        path = f"/repos/{self.repository}/actions/workflows/{workflow}/dispatches"
        payload = {
            "ref": "main",
            "inputs": {
                "batch_id": batch_id,
                "orchestrator_run_id": self.parent_run_id,
            },
        }
        api_request("POST", path, payload)
        self.log(f"Dispatched independent test run {batch_id}.")

    def find_match(self):
        query = urllib.parse.urlencode({
            "event": "workflow_dispatch",
            "branch": "main",
            "per_page": 100,
        })
        workflow = urllib.parse.quote(self.workflow, safe="")
        path = f"/repos/{self.repository}/actions/workflows/{workflow}/runs?{query}"
        response = api_request("GET", path)
        runs = response.get("workflow_runs", [])

        for batch_id in self.batches:
            run = find_child_run(runs, batch_id)
            if not run or run.get("status") != "completed":
                continue
            run_id = run.get("id")
            if run_id in self.checked_runs:
                continue
            jobs = api_request(
                "GET",
                f"/repos/{self.repository}/actions/runs/{run_id}/jobs?per_page=100",
            ).get("jobs", [])
            self.checked_runs.add(run_id)
            if has_matching_job(jobs):
                return batch_id, run
        return None

    def wait_until(self, target):
        last_error = ""
        while time.monotonic() < target:
            try:
                match = self.find_match()
                if match:
                    batch_id, run = match
                    self.log(
                        f"Early stop: {batch_id} reports all successfully fetched mirror "
                        f"payloads match GitHub Raw ({run.get('html_url', 'run link unavailable')})."
                    )
                    return True
            except Exception as error:
                message = f"Polling error: {type(error).__name__}: {error}"
                if message != last_error:
                    self.log(message)
                    last_error = message
            remaining = target - time.monotonic()
            if remaining > 0:
                time.sleep(min(self.poll, remaining))
        return False

    def run(self):
        for index in range(1, self.max_runs + 1):
            if time.monotonic() >= self.deadline:
                break
            batch_id = f"{self.parent_run_id}-{index:02d}"
            self.batches.append(batch_id)
            try:
                self.dispatch(batch_id)
            except Exception as error:
                self.log(f"Dispatch failed for {batch_id}: {type(error).__name__}: {error}")

            target = min(self.started + self.interval * index, self.deadline)
            if self.wait_until(target):
                self.lines.extend(["", "Result: **EARLY STOP — propagation matched.**"])
                return

        if time.monotonic() < self.deadline:
            if self.wait_until(self.deadline):
                self.lines.extend(["", "Result: **EARLY STOP — propagation matched.**"])
                return
        self.log("The 15-minute observation window elapsed; no further test runs will be dispatched.")
        self.lines.extend(["", "Result: **TIME LIMIT REACHED.**"])

    def write(self, path):
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("\n".join(self.lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", default="source-propagation-test.yml")
    parser.add_argument("--interval", type=int, default=60)
    parser.add_argument("--duration", type=int, default=900)
    parser.add_argument("--max-runs", type=int, default=15)
    parser.add_argument("--poll", type=int, default=5)
    parser.add_argument("--output", default="artifacts/source-propagation-dispatch-log.md")
    args = parser.parse_args()

    repository = os.environ.get("GITHUB_REPOSITORY")
    parent_run_id = os.environ.get("GITHUB_RUN_ID")
    if not repository or not parent_run_id:
        parser.error("GITHUB_REPOSITORY and GITHUB_RUN_ID are required")
    if args.interval <= 0 or args.duration <= 0 or args.max_runs <= 0 or args.poll <= 0:
        parser.error("interval, duration, max-runs, and poll must be positive")

    orchestrator = Orchestrator(
        repository, parent_run_id, args.workflow,
        args.interval, args.duration, args.max_runs, args.poll,
    )
    try:
        orchestrator.run()
    except Exception as error:
        orchestrator.log(f"Fatal orchestration error: {type(error).__name__}: {error}")
        orchestrator.lines.extend(["", "Result: **ORCHESTRATION ERROR.**"])
        orchestrator.write(args.output)
        raise
    orchestrator.write(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
