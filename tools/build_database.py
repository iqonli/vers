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

"""Build all.json, field TXT files, and static-host configuration from a/*.json."""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib/python'))
from vers import valid_app

HEADERS = '''/*
  Access-Control-Allow-Origin: *
  Access-Control-Allow-Methods: GET, HEAD, OPTIONS
  Access-Control-Allow-Headers: Cache-Control, Pragma
'''


def reject_constant(value):
    raise ValueError('invalid JSON constant: ' + value)


def load_json(raw):
    return json.loads(raw, parse_constant=reject_constant)


def validate_database(value):
    if not isinstance(value, dict) or type(value.get('schemaVer')) is not int or value['schemaVer'] != 1 or not isinstance(value.get('apps'), dict):
        raise ValueError('expected schemaVer: 1 and an apps object')
    for app, record in value['apps'].items():
        if not isinstance(record, dict) or 'schemaVer' in record:
            raise ValueError(f'{app}: invalid app record')
        app_record(dict(record, schemaVer=1), app)
    return value


def app_record(raw, app):
    if not isinstance(raw, dict) or type(raw.get('schemaVer')) is not int or raw['schemaVer'] != 1:
        raise ValueError(f'{app}.json: schemaVer must be integer 1')
    if not valid_app(app) or raw.get('app') != app:
        raise ValueError(f'{app}.json: app must match filename and be a valid identifier')
    strings = ('app','name','verFull','verName','verDate','urlWeb','urlUpdate','urlDown','note')
    for field in strings:
        if field in raw and not isinstance(raw[field], str):
            raise ValueError(f'{app}.json: {field} must be a string')
    if 'verCode' in raw and (type(raw['verCode']) is not int or raw['verCode'] < 0):
        raise ValueError(f'{app}.json: verCode must be a nonnegative integer')
    return raw


def config_header(root):
    license_path = root / 'LICENSE'
    if not license_path.is_file():
        return ''
    return '\n'.join('#' + (' ' + line if line else '') for line in license_path.read_text().rstrip().splitlines()) + '\n# by IQ Online Studio, github.com/iqonli/vers\n\n'


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n'


def field_text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def write_changed(path, text, check, changes):
    content = text.encode('utf-8')
    if path.is_file() and path.read_bytes() == content:
        return
    changes.append(str(path))
    if not check:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def build(root, check=False):
    root = Path(root)
    data = root / 'a'
    apps, changes = {}, []
    # Validate all inputs before altering generated files.
    for path in sorted(data.glob('*.json')):
        if path.name == 'all.json':
            continue
        record = app_record(load_json(path.read_text(encoding='utf-8')), path.stem)
        apps[path.stem] = record
    for app, record in apps.items():
        directory = data / app
        for field, value in record.items():
            if field and '/' not in field and '\\' not in field:
                write_changed(directory / (field + '.txt'), field_text(value), check, changes)
        if directory.is_dir():
            for path in directory.glob('*.txt'):
                if path.stem not in record:
                    changes.append(str(path))
                    if not check:
                        path.unlink()
    # Every directory with app.txt is generated app data, including removed apps.
    for directory in data.iterdir() if data.is_dir() else []:
        if directory.is_dir() and (directory / 'app.txt').is_file() and directory.name not in apps:
            changes.append(str(directory))
            if not check:
                shutil.rmtree(directory)
    combined = {'schemaVer': 1, 'apps': {app:{k:v for k,v in record.items() if k!='schemaVer'} for app,record in apps.items()}}
    write_changed(data/'all.json', json_text(combined), check, changes)
    write_changed(data/'_headers', config_header(root) + HEADERS, check, changes)
    write_changed(root/'netlify.toml', config_header(root) + '[build]\n  publish = "a"\n  command = "python3 tools/build_database.py"\n', check, changes)
    render = '''services:
  - type: web
    name: iqonlivers
    runtime: static
    buildCommand: python3 tools/build_database.py
    staticPublishPath: ./a
    headers:
      - path: /*
        name: Access-Control-Allow-Origin
        value: "*"
      - path: /*
        name: Access-Control-Allow-Methods
        value: GET, HEAD, OPTIONS
      - path: /*
        name: Access-Control-Allow-Headers
        value: Cache-Control, Pragma
'''
    write_changed(root/'render.yaml', config_header(root) + render, check, changes)
    wrangler_path = root/'wrangler.jsonc'
    # Wrangler accepts JSON as JSONC; preserve unrelated deployment settings.
    wrangler = json.loads(wrangler_path.read_text(encoding='utf-8')) if wrangler_path.exists() else {'name':'iqonlivers','compatibility_date':'2026-12-08'}
    wrangler['main'] = 'tools/static_worker.js'
    wrangler.setdefault('assets',{}).update({'directory':'./a','binding':'ASSETS','run_worker_first':True})
    write_changed(wrangler_path, json_text(wrangler), check, changes)
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='fail if generated files are outdated')
    args = parser.parse_args()
    try:
        changes = build(Path(__file__).resolve().parents[1], args.check)
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(('Outdated: ' if args.check else 'Updated: ') + (', '.join(changes) or 'none'))
    return 1 if args.check and changes else 0


if __name__ == '__main__':
    sys.exit(main())
