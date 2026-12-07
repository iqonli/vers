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

"""Publish a/ to the /vers/ directory of the two static mirrors."""
import argparse
from collections import defaultdict
import hashlib
import json
import mimetypes
import os
from pathlib import Path, PurePosixPath
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid


class PublishError(Exception):
    pass


def multipart(fields, files):
    boundary = 'vers-' + uuid.uuid4().hex
    chunks = []
    for name, value in fields:
        chunks.extend([
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
            value.encode('utf-8'), b'\r\n',
        ])
    for name, filename, content in files:
        if any(c in name + filename for c in '\r\n"'):
            raise PublishError('unsupported multipart filename')
        kind = mimetypes.guess_type(filename)[0] or 'application/octet-stream'
        chunks.extend([
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\nContent-Type: {kind}\r\n\r\n'.encode('utf-8'),
            content, b'\r\n',
        ])
    chunks.append(f'--{boundary}--\r\n'.encode())
    return b''.join(chunks), 'multipart/form-data; boundary=' + boundary


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class API:
    def __init__(self, base, authorization):
        self.base = base.rstrip('/')
        self.authorization = authorization
        self.opener = urllib.request.build_opener(NoRedirect)

    def request(self, method, path, *, fields=None, files=None, query=None):
        url = self.base + path
        if query:
            url += '?' + urllib.parse.urlencode(query)
        headers = {'Authorization': self.authorization, 'User-Agent': 'iqonli-vers-publisher/1'}
        body = None
        if files is not None:
            body, headers['Content-Type'] = multipart(fields or [], files)
        elif fields is not None:
            body = urllib.parse.urlencode(fields).encode('utf-8')
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        request = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with self.opener.open(request, timeout=60) as response:
                if not 200 <= response.status < 300:
                    raise PublishError(f'{path}: HTTP {response.status}')
                return response.read()
        except urllib.error.HTTPError as error:
            message = error.read().decode('utf-8', 'replace')
            message = message.replace(self.authorization, '[redacted]')
            token = self.authorization.removeprefix('Bearer ')
            message = message.replace(token, '[redacted]')
            raise PublishError(f'{path}: HTTP {error.code}: {message[:500]}') from None
        except urllib.error.URLError as error:
            raise PublishError(f'{path}: {error.reason}') from None

    def json(self, method, path, **kwargs):
        raw = self.request(method, path, **kwargs)
        try:
            return json.loads(raw)
        except (ValueError, UnicodeError):
            raise PublishError(f'{path}: API did not return JSON') from None


def collect_files(source):
    source = Path(source)
    if not (source / 'all.json').is_file():
        raise PublishError('a/all.json is missing')
    files = {}
    for path in sorted(source.rglob('*')):
        if path.is_symlink():
            raise PublishError('deployment payload cannot contain symlinks')
        if path.is_file():
            name = path.relative_to(source).as_posix()
            if any(c in name for c in '\r\n"'):
                raise PublishError('unsupported deployment filename')
            if name in ('_headers', '_redirects'):
                continue
            content = path.read_bytes()
            if path.suffix == '.json':
                try:
                    json.loads(content)
                except (ValueError, UnicodeError):
                    raise PublishError(f'{name}: invalid JSON') from None
            files[name] = content
    return files


def ordered_files(files):
    # Publish field text first and the combined version index last.
    return sorted(files, key=lambda name: (name == 'all.json', name.endswith('.json'), name))


class Nekoweb:
    def __init__(self, key, domain='iqonli.nekoweb.org', api_base='https://nekoweb.org/api'):
        self.api = API(api_base, key)
        self.site = PurePosixPath('/') / domain
        self.root = self.site / 'vers'
        self.folders = {}

    def folder(self, path):
        if path not in self.folders:
            entries = self.api.json('GET', '/files/readfolder', query={'pathname': str(path)})
            if not isinstance(entries, list):
                raise PublishError('Nekoweb: unexpected directory listing')
            self.folders[path] = {entry['name']: entry['dir'] for entry in entries}
        return self.folders[path]

    def ensure_folder(self, path):
        if path == self.site:
            return
        self.ensure_folder(path.parent)
        entries = self.folder(path.parent)
        if path.name not in entries:
            self.api.request('POST', '/files/create', fields={'pathname': str(path), 'isFolder': 'true'})
            entries[path.name] = True
            self.folders[path] = {}
        elif not entries[path.name]:
            raise PublishError(f'Nekoweb: {path} is a file, expected a directory')

    def publish(self, files):
        groups = defaultdict(list)
        for name in ordered_files(files):
            relative = PurePosixPath(name)
            groups[self.root / relative.parent].append(('files', relative.name, files[name]))
        for folder in sorted(groups, key=lambda p: (-len(p.parts), str(p))):
            self.ensure_folder(folder)
            self.api.request('POST', '/files/upload', fields=[('pathname', str(folder))], files=groups[folder])
        # Remove obsolete generated files only after every upload succeeds.
        self.folders.clear()
        def prune(folder):
            for name, is_directory in self.folder(folder).items():
                if name in ('.', '..') or '/' in name or '\\' in name:
                    raise PublishError('Nekoweb: invalid directory entry')
                path = folder / name
                if is_directory:
                    prune(path)
                elif str(path.relative_to(self.root)) not in files:
                    self.api.request('POST', '/files/delete', fields={'pathname': str(path)})
        prune(self.root)
        return len(files)


class Neocities:
    def __init__(self, key, api_base='https://neocities.org/api'):
        self.api = API(api_base, 'Bearer ' + key)

    def call(self, path, method='POST', **kwargs):
        result = self.api.json(method, path, **kwargs)
        if not isinstance(result, dict) or result.get('result') != 'success':
            message = result.get('message', 'unexpected API response') if isinstance(result, dict) else 'unexpected API response'
            message = str(message).replace(self.api.authorization.removeprefix('Bearer '), '[redacted]')
            raise PublishError('Neocities: ' + message)
        return result

    def publish(self, files):
        hashes = [('vers/' + name, hashlib.sha1(content).hexdigest()) for name, content in files.items()]
        matches = self.call('/upload_hash', fields=hashes).get('files')
        if not isinstance(matches, dict):
            raise PublishError('Neocities: missing hash comparison results')
        changed = [name for name in ordered_files(files) if matches.get('vers/' + name) is not True]
        if changed:
            self.call('/upload', files=[('vers/' + name, PurePosixPath(name).name, files[name]) for name in changed])
        def stale_files(folder):
            entries = self.call('/list', method='GET', query={'path':folder}).get('files')
            if not isinstance(entries, list):
                raise PublishError('Neocities: unexpected directory listing')
            stale = []
            for entry in entries:
                path = PurePosixPath(entry['path'])
                if str(path.parent) != folder or path.name in ('.','..') or '\\' in str(path):
                    raise PublishError('Neocities: invalid directory entry')
                if entry['is_directory']:
                    stale.extend(stale_files(str(path)))
                elif str(path.relative_to('vers')) not in files:
                    stale.append(str(path))
            return stale
        stale = stale_files('vers')
        if stale:
            self.call('/delete', fields=[('filenames[]', name) for name in stale])
        return len(changed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('provider', choices=['nekoweb', 'neocities'])
    args = parser.parse_args()
    secret_name = args.provider.upper() + '_API_KEY'
    key = os.environ.get('API_KEY', '').strip()
    try:
        if not key:
            raise PublishError(f'Add the Actions secret {secret_name} before publishing')
        files = collect_files(Path(__file__).resolve().parents[1] / 'a')
        publisher = Nekoweb(key) if args.provider == 'nekoweb' else Neocities(key)
        uploaded = publisher.publish(files)
        url = f'https://iqonli.{args.provider}.org/vers/all.json'
        print(f'{args.provider}: API upload succeeded ({uploaded}/{len(files)} files uploaded)')
        print(url)
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
                summary.write(f'### {args.provider}\n\nUploaded {uploaded}/{len(files)} files to `/vers/`.\n\n[all.json]({url})\n')
    except PublishError as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
