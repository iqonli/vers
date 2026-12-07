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

"""Fetch and validate all.json from every configured source; write a Markdown report."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

from build_database import load_json, validate_database


def probe(source, timeout=5):
    url = source.rstrip('/') + '/all.json'
    start = time.perf_counter()
    result = {'source':source, 'url':url, 'http':'—', 'valid':False, 'apps':'—', 'error':''}
    try:
        request = urllib.request.Request(url, headers={'Accept':'application/json','Cache-Control':'no-cache','User-Agent':'iqonli-vers-source-check/1'})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result['http'] = response.status
            if not 200 <= response.status < 300:
                raise ValueError('non-2xx HTTP status')
            value = validate_database(load_json(response.read().decode('utf-8')))
            result['valid'], result['apps'] = True, len(value['apps'])
    except urllib.error.HTTPError as error:
        result['http'] = error.code
        result['error'] = f'HTTP {error.code}: {error.reason}'
    except Exception as error:
        result['error'] = f'{type(error).__name__}: {error}'
    result['ms'] = (time.perf_counter() - start) * 1000
    return result


def cell(value):
    return str(value).replace('|','\\|').replace('\r',' ').replace('\n',' ')


def report(profiles, results):
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    environment = 'GitHub Actions runner' if os.environ.get('GITHUB_ACTIONS') == 'true' else 'local process'
    lines = ['# Source connection report', '', f'Time: {now}', '', f'Environment: {environment}', '',
             'Latency includes connection and the complete JSON response; source order is unchanged.', '']
    for name, sources in profiles.items():
        lines += [f'## {name}', '', '| # | Source | HTTP | Validation | Latency | Apps | Error |', '|---:|---|---:|---|---:|---:|---|']
        for i, source in enumerate(sources,1):
            row = results[source]
            lines.append(f"| {i} | [{cell(source)}]({row['url']}) | {row['http']} | {'PASS' if row['valid'] else 'FAIL'} | {row['ms']:.2f} ms | {row['apps']} | {cell(row['error'])} |")
        lines.append('')
    return '\n'.join(lines)


def measure(profiles, timeout):
    sources = list(dict.fromkeys(source for values in profiles.values() for source in values))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda source:probe(source,timeout),sources))
    return {row['source']:row for row in rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=['BOTH','GLOBAL','CN'], default='BOTH')
    parser.add_argument('--timeout', type=float, default=5)
    parser.add_argument('--output', default='artifacts/source-report.md')
    args = parser.parse_args()
    profiles = load_json((Path(__file__).resolve().parents[1]/'lib/sources.json').read_text(encoding='utf-8'))
    if args.profile != 'BOTH':
        profiles = {args.profile:profiles[args.profile]}
    rows = measure(profiles,args.timeout)
    content = report(profiles,rows)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content,encoding='utf-8')
    print(f'{sum(row["valid"] for row in rows.values())}/{len(rows)} sources valid; report: {output}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
