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

import contextlib
from email import policy
from email.parser import BytesParser
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import sys
import threading
import unittest
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('publisher', ROOT / 'tools/publish_mirrors.py')
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
KEY = 'fixture-api-key'


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.handle_api('GET')

    def do_POST(self):
        self.handle_api('POST')

    def handle_api(self, method):
        state = self.server.state
        url = urlsplit(self.path)
        route = url.path.removeprefix('/api')
        data = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        state['calls'].append((method, route, self.headers.get('Authorization')))
        if state.get('http_error'):
            self.respond(403, 'rejected ' + self.headers.get('Authorization', ''))
            return
        if route == '/redirect':
            self.send_response(302)
            self.send_header('Location', self.server.base + '/trap')
            self.end_headers()
            return
        if route == '/bad-json':
            self.respond(200, '<html>not JSON</html>')
            return
        if route == '/files/readfolder':
            self.assert_auth(KEY)
            folder = parse_qs(url.query)['pathname'][0]
            if folder not in state['dirs']:
                self.respond(404, 'directory missing')
                return
            entries = []
            for path in sorted(state['dirs'] - {folder}):
                if str(Path(path).parent) == folder:
                    entries.append({'name': Path(path).name, 'dir': True})
            for path in sorted(state['files']):
                if str(Path(path).parent) == folder:
                    entries.append({'name': Path(path).name, 'dir': False})
            self.respond(200, entries)
            return
        if route == '/files/create':
            self.assert_auth(KEY)
            values = parse_qs(data.decode(), keep_blank_values=True)
            if values.get('isFolder') != ['true']:
                self.respond(400, 'isFolder must be true')
                return
            folder = values['pathname'][0]
            state['dirs'].add(folder)
            state['writes'].append(folder)
            self.respond(200, 'Folder created')
            return
        if route == '/list':
            self.assert_auth('Bearer ' + KEY)
            folder = parse_qs(url.query)['path'][0]
            entries = []
            dirs = set()
            for path in state['files']:
                if path.startswith(folder + '/'):
                    child = path[len(folder)+1:].split('/')[0]
                    name = folder + '/' + child
                    if '/' in path[len(folder)+1:]:
                        dirs.add(name)
                    else:
                        entries.append({'path':name,'is_directory':False})
            entries.extend({'path':name,'is_directory':True} for name in sorted(dirs))
            self.respond(200,{'result':'success','files':entries})
            return
        if route in ('/files/delete', '/delete'):
            self.assert_auth(KEY if route == '/files/delete' else 'Bearer ' + KEY)
            values = parse_qs(data.decode(), keep_blank_values=True)
            names = values['pathname'] if route == '/files/delete' else values['filenames[]']
            for path in names:
                del state['files'][path]
                state['deletes'].append(path)
            self.respond(200, 'Deleted' if route == '/files/delete' else {'result':'success'})
            return
        if route == '/upload_hash':
            self.assert_auth('Bearer ' + KEY)
            hashes = parse_qs(data.decode(), keep_blank_values=True)
            matches = {name: name in state['files'] and hashlib.sha1(state['files'][name]).hexdigest() == value[0]
                       for name, value in hashes.items()}
            self.respond(200, {'result':'success', 'files':matches})
            return
        if route in ('/files/upload','/upload'):
            self.assert_auth(KEY if route == '/files/upload' else 'Bearer ' + KEY)
            if state.get('upload_error'):
                self.respond(500, 'upload rejected')
                return
            if state.get('app_error'):
                self.respond(200, {'result':'error','message':'denied ' + KEY})
                return
            parts = BytesParser(policy=policy.default).parsebytes(
                ('Content-Type: ' + self.headers['Content-Type'] + '\r\nMIME-Version: 1.0\r\n\r\n').encode() + data)
            fields, uploads = {}, []
            for part in parts.iter_parts():
                name = part.get_param('name',header='Content-Disposition')
                content = part.get_payload(decode=True)
                if part.get_filename() is None:
                    fields[name] = content.decode()
                else:
                    uploads.append((name,part.get_filename(),content))
            if route == '/files/upload':
                if fields.get('pathname') not in state['dirs']:
                    self.respond(400,'parent directory missing')
                    return
                if any(name != 'files' for name,_,_ in uploads):
                    self.respond(400,'expected repeated files fields')
                    return
                uploads = [(fields['pathname']+'/'+filename,filename,content) for _,filename,content in uploads]
            for path,_,content in uploads:
                state['files'][path] = content
                state['writes'].append(path)
            self.respond(200, 'Files uploaded' if route == '/files/upload' else {'result':'success'})
            return
        self.respond(404,'unknown endpoint')

    def assert_auth(self, value):
        if self.headers.get('Authorization') != value:
            raise AssertionError('wrong authentication format')

    def respond(self, code, value):
        body = json.dumps(value).encode() if isinstance(value,(list,dict)) else value.encode()
        self.send_response(code)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):
        pass


class PublisherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.server.base = f'http://127.0.0.1:{cls.server.server_port}/api'
        cls.thread = threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        self.server.state = {
            'dirs': {'/iqonli.nekoweb.org','/iqonli.nekoweb.org/blog'},
            'files': {'/iqonli.nekoweb.org/index.html': b'NEKO HOME',
                      '/iqonli.nekoweb.org/blog/post.html': b'NEKO BLOG',
                      'index.html': b'NEO HOME','blog/post.html': b'NEO BLOG'},
            'calls': [],'writes': [],'deletes': [],
        }
        self.payload = {'all.json':b'{"schemaVer":1,"apps":{}}',
                        'ezcd.json':b'{"schemaVer":1,"app":"ezcd"}',
                        'ezcd/verCode.txt':b'23',
                        'ezcd/empty.txt':b'',
                        'ezcd/note.txt':'新版本\n第二行'.encode()}

    def test_nekoweb_creates_folders_and_preserves_homepage(self):
        client = publisher.Nekoweb(KEY,api_base=self.server.base)
        self.assertEqual(client.publish(self.payload),len(self.payload))
        for path,content in self.payload.items():
            self.assertEqual(self.server.state['files']['/iqonli.nekoweb.org/vers/'+path],content)
        self.assertEqual(self.server.state['files']['/iqonli.nekoweb.org/index.html'],b'NEKO HOME')
        self.assertEqual(self.server.state['files']['/iqonli.nekoweb.org/blog/post.html'],b'NEKO BLOG')
        for path in self.server.state['writes']:
            self.assertTrue(path == '/iqonli.nekoweb.org/vers' or path.startswith('/iqonli.nekoweb.org/vers/'),path)
        self.assertTrue(self.server.state['writes'][-1].endswith('/all.json'))
        self.assertEqual(sum(route == '/files/upload' for _,route,_ in self.server.state['calls']),2)

    def test_nekoweb_existing_folders_and_overwrite(self):
        self.server.state['dirs'].update({'/iqonli.nekoweb.org/vers','/iqonli.nekoweb.org/vers/ezcd'})
        self.server.state['files']['/iqonli.nekoweb.org/vers/ezcd/verCode.txt'] = b'old'
        publisher.Nekoweb(KEY,api_base=self.server.base).publish(self.payload)
        self.assertEqual(self.server.state['files']['/iqonli.nekoweb.org/vers/ezcd/verCode.txt'],b'23')
        self.assertFalse(any(route == '/files/create' for _,route,_ in self.server.state['calls']))

    def test_nekoweb_file_directory_conflict(self):
        self.server.state['files']['/iqonli.nekoweb.org/vers'] = b'not a folder'
        with self.assertRaisesRegex(publisher.PublishError,'expected a directory'):
            publisher.Nekoweb(KEY,api_base=self.server.base).publish(self.payload)
        self.assertEqual(self.server.state['writes'],[])

    def test_neocities_uploads_nested_empty_and_unicode_files(self):
        client = publisher.Neocities(KEY,api_base=self.server.base)
        self.assertEqual(client.publish(self.payload),len(self.payload))
        for path,content in self.payload.items():
            self.assertEqual(self.server.state['files']['vers/'+path],content)
        self.assertEqual(self.server.state['files']['index.html'],b'NEO HOME')
        self.assertEqual(self.server.state['files']['blog/post.html'],b'NEO BLOG')
        self.assertTrue(all(p.startswith('vers/') for p in self.server.state['writes']))
        self.assertEqual(self.server.state['writes'][-1],'vers/all.json')

    def test_neocities_only_uploads_changed_files(self):
        self.server.state['files'].update({'vers/'+path:content for path,content in self.payload.items()})
        self.server.state['files']['vers/ezcd/verCode.txt'] = b'22'
        self.assertEqual(publisher.Neocities(KEY,api_base=self.server.base).publish(self.payload),1)
        self.assertEqual(self.server.state['writes'],['vers/ezcd/verCode.txt'])

    def test_neocities_unchanged_deploy_performs_no_upload(self):
        self.server.state['files'].update({'vers/'+path:content for path,content in self.payload.items()})
        self.assertEqual(publisher.Neocities(KEY,api_base=self.server.base).publish(self.payload),0)
        self.assertEqual(self.server.state['writes'],[])
        self.assertEqual(sum(route == '/upload' for _,route,_ in self.server.state['calls']),0)

    def test_prunes_removed_apps_fields_and_legacy_aggregate(self):
        for cls, prefix in ((publisher.Nekoweb,'/iqonli.nekoweb.org/vers/'),(publisher.Neocities,'vers/')):
            self.setUp()
            self.server.state['dirs'].update({'/iqonli.nekoweb.org/vers','/iqonli.nekoweb.org/vers/removed'})
            for name in ('vers.json','removed/app.txt','ezcd/stale.txt'):
                self.server.state['files'][prefix+name] = b'old'
            self.server.state['dirs'].add('/iqonli.nekoweb.org/vers/ezcd')
            cls(KEY,api_base=self.server.base).publish(self.payload)
            self.assertEqual(set(self.server.state['deletes']),{prefix+name for name in ('vers.json','removed/app.txt','ezcd/stale.txt')})
            self.assertEqual(self.server.state['files']['index.html'],b'NEO HOME')
            self.assertEqual(self.server.state['files']['/iqonli.nekoweb.org/index.html'],b'NEKO HOME')

    def test_new_vers_app_is_not_deleted(self):
        self.payload['vers.json'] = b'{"schemaVer":1,"app":"vers"}'
        for cls in (publisher.Nekoweb,publisher.Neocities):
            cls(KEY,api_base=self.server.base).publish(self.payload)
        self.assertEqual(self.server.state['deletes'],[])

    def test_failed_upload_does_not_prune(self):
        self.server.state['upload_error'] = True
        self.server.state['files']['vers/vers.json'] = b'old'
        for cls in (publisher.Nekoweb,publisher.Neocities):
            with self.assertRaises(publisher.PublishError):
                cls(KEY,api_base=self.server.base).publish(self.payload)
        self.assertEqual(self.server.state['deletes'],[])

    def test_host_configuration_is_not_uploaded(self):
        self.assertNotIn('_headers',publisher.collect_files(ROOT/'a'))

    def test_neocities_api_error_redacts_token(self):
        self.server.state['app_error'] = True
        with self.assertRaises(publisher.PublishError) as caught:
            publisher.Neocities(KEY,api_base=self.server.base).publish(self.payload)
        self.assertNotIn(KEY,str(caught.exception))
        self.assertEqual(self.server.state['writes'],[])

    def test_http_failures_are_reported_without_exposing_key(self):
        self.server.state['http_error'] = True
        for cls in (publisher.Nekoweb,publisher.Neocities):
            with self.assertRaises(publisher.PublishError) as caught:
                cls(KEY,api_base=self.server.base).publish(self.payload)
            self.assertIn('HTTP 403',str(caught.exception))
            self.assertNotIn(KEY,str(caught.exception))
        self.assertEqual(len(self.server.state['calls']),2)

    def test_upload_failure_is_not_success(self):
        self.server.state['upload_error'] = True
        for cls in (publisher.Nekoweb,publisher.Neocities):
            with self.assertRaisesRegex(publisher.PublishError,'HTTP 500'):
                cls(KEY,api_base=self.server.base).publish(self.payload)

    def test_json_endpoint_rejects_html(self):
        api = publisher.API(self.server.base,KEY)
        with self.assertRaisesRegex(publisher.PublishError,'did not return JSON'):
            api.json('GET','/bad-json')

    def test_authenticated_redirect_is_not_followed(self):
        api = publisher.API(self.server.base,KEY)
        with self.assertRaisesRegex(publisher.PublishError,'HTTP 302'):
            api.request('GET','/redirect')
        self.assertFalse(any(route == '/trap' for _,route,_ in self.server.state['calls']))

    def test_collect_actual_data(self):
        files = publisher.collect_files(ROOT/'a')
        self.assertEqual(files['all.json'],(ROOT/'a/all.json').read_bytes())
        self.assertEqual(files['ezcd/verCode.txt'],(ROOT/'a/ezcd/verCode.txt').read_bytes())

    def test_collect_rejects_missing_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(publisher.PublishError,'all.json is missing'):
                publisher.collect_files(folder)

    def test_collect_rejects_invalid_json(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,'all.json').write_text('{')
            with self.assertRaisesRegex(publisher.PublishError,'invalid JSON'):
                publisher.collect_files(folder)

    def test_collect_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,'all.json').write_text('{}')
            Path(folder,'link.txt').symlink_to(ROOT/'LICENSE')
            with self.assertRaisesRegex(publisher.PublishError,'symlinks'):
                publisher.collect_files(folder)

    def test_multipart_preserves_binary_and_empty(self):
        raw,kind = publisher.multipart([('pathname','/site/vers')],[('files','empty.txt',b''),('files','binary.txt',b'\x00\xff\r\n')])
        parts = list(BytesParser(policy=policy.default).parsebytes(('Content-Type: '+kind+'\r\n\r\n').encode()+raw).iter_parts())
        self.assertEqual(parts[1].get_payload(decode=True),b'')
        self.assertEqual(parts[2].get_payload(decode=True),b'\x00\xff\r\n')

    def test_multipart_rejects_header_injection(self):
        with self.assertRaises(publisher.PublishError):
            publisher.multipart([],[('files','bad\r\nname.txt',b'')])

    def test_missing_secrets_fail_before_network(self):
        for provider in ('nekoweb','neocities'):
            with patch.object(sys,'argv',['publisher',provider]), patch.dict(os.environ,{'API_KEY':''}), contextlib.redirect_stderr(io.StringIO()) as error:
                self.assertEqual(publisher.main(),1)
                self.assertIn(provider.upper()+'_API_KEY',error.getvalue())
        self.assertEqual(self.server.state['calls'],[])


if __name__ == '__main__':
    unittest.main()
