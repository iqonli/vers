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
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from build_database import build, load_json, validate_database
import check_sources


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/'a').mkdir()
        self.record = {'schemaVer':1,'app':'ezcd','verCode':23,'note':'line one\n第二行','empty':'','flag':False,'nil':None,'items':[1,{'a':2}]}
        self.save('ezcd', self.record)

    def save(self, name, record):
        (self.root/'a'/f'{name}.json').write_text(json.dumps(record,ensure_ascii=False),encoding='utf-8')

    def test_update_existing_and_add_new_app_from_web(self):
        build(self.root)
        self.record['verCode'] = 24
        self.save('ezcd',self.record)
        self.save('ktoo',{'schemaVer':1,'app':'ktoo','verName':'1.0'})
        build(self.root)
        all_data = validate_database(load_json((self.root/'a/all.json').read_text()))
        self.assertEqual(set(all_data['apps']),{'ezcd','ktoo'})
        self.assertEqual(all_data['apps']['ezcd']['verCode'],24)
        self.assertNotIn('schemaVer',all_data['apps']['ktoo'])
        self.assertEqual((self.root/'a/ktoo/verName.txt').read_bytes(),b'1.0')

    def test_text_preserves_types_unicode_newlines_and_empty(self):
        build(self.root)
        for field, content in {'note':'line one\n第二行','empty':'','flag':'false','nil':'null','items':'[1,{"a":2}]','verCode':'23'}.items():
            self.assertEqual((self.root/'a/ezcd'/f'{field}.txt').read_bytes(),content.encode('utf-8'))

    def test_idempotent_build_does_not_rewrite_files(self):
        build(self.root)
        files = [p for p in self.root.rglob('*') if p.is_file()]
        before = {p:p.stat().st_mtime_ns for p in files}
        self.assertEqual(build(self.root),[])
        self.assertEqual(before,{p:p.stat().st_mtime_ns for p in files})

    def test_check_reports_changes_without_mutating(self):
        before = {p:p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertTrue(build(self.root,check=True))
        self.assertEqual(before,{p:p.read_bytes() for p in self.root.rglob('*') if p.is_file()})
        build(self.root)
        self.assertEqual(build(self.root,check=True),[])

    def test_removed_field_and_app_are_cleaned(self):
        self.save('ktoo',{'schemaVer':1,'app':'ktoo','verCode':1})
        build(self.root)
        del self.record['note']
        self.save('ezcd',self.record)
        (self.root/'a/ktoo.json').unlink()
        build(self.root)
        self.assertFalse((self.root/'a/ezcd/note.txt').exists())
        self.assertFalse((self.root/'a/ktoo').exists())
        self.assertNotIn('ktoo',load_json((self.root/'a/all.json').read_text())['apps'])

    def test_vers_json_is_an_ordinary_app(self):
        self.save('vers',{'schemaVer':1,'app':'vers','verCode':1})
        build(self.root)
        self.assertEqual(load_json((self.root/'a/vers.json').read_text())['app'],'vers')
        self.assertIn('vers',load_json((self.root/'a/all.json').read_text())['apps'])
        self.assertEqual((self.root/'a/vers/app.txt').read_text(),'vers')

    def test_empty_database_and_unrelated_directory(self):
        (self.root/'a/ezcd.json').unlink()
        (self.root/'a/assets').mkdir()
        (self.root/'a/assets/keep.txt').write_text('keep')
        build(self.root)
        self.assertEqual(load_json((self.root/'a/all.json').read_text())['apps'],{})
        self.assertTrue((self.root/'a/assets/keep.txt').exists())

    def test_invalid_records_fail_before_writing(self):
        for record in ({'schemaVer':True,'app':'ktoo'}, {'schemaVer':1,'app':'other'}, {'schemaVer':1,'app':'ktoo','verCode':True}, {'schemaVer':1,'app':'ktoo','verCode':-1}, {'schemaVer':1,'app':'ktoo','verName':None}):
            self.save('ktoo',record)
            with self.assertRaises(ValueError):
                build(self.root)
            self.assertFalse((self.root/'a/all.json').exists())
            self.assertFalse((self.root/'a/ezcd').exists())

    def test_non_json_numbers_rejected(self):
        for constant in ('NaN','Infinity','-Infinity'):
            with self.assertRaises(ValueError):
                load_json('{"a":'+constant+'}')

    def test_unknown_fields_stay_in_json(self):
        self.record.update({'':'empty key','nested/key':123})
        self.save('ezcd',self.record)
        build(self.root)
        self.assertEqual(load_json((self.root/'a/all.json').read_text())['apps']['ezcd']['nested/key'],123)
        self.assertFalse((self.root/'a/ezcd/nested').exists())
        self.assertFalse((self.root/'a/ezcd/.txt').exists())

    def test_host_settings_and_cors(self):
        (self.root/'wrangler.jsonc').write_text('{"name":"custom","vars":{"MODE":"prod"}}')
        build(self.root)
        config = load_json((self.root/'wrangler.jsonc').read_text())
        self.assertEqual(config['name'],'custom')
        self.assertEqual(config['vars'],{'MODE':'prod'})
        self.assertTrue(config['assets']['run_worker_first'])
        self.assertEqual(config['assets']['binding'],'ASSETS')
        self.assertIn('publish = "a"',(self.root/'netlify.toml').read_text())
        self.assertIn('staticPublishPath: ./a',(self.root/'render.yaml').read_text())
        self.assertIn('Access-Control-Allow-Origin: *',(self.root/'a/_headers').read_text())


class CheckerTests(unittest.TestCase):
    def response(self, content, status=200):
        from unittest.mock import MagicMock
        value = MagicMock()
        value.__enter__.return_value = value
        value.status = status
        value.read.return_value = content.encode()
        return value

    def test_full_response_validation_and_all_path(self):
        with patch.object(check_sources.urllib.request,'urlopen',return_value=self.response('{"schemaVer":1,"apps":{"vers":{"app":"vers","verCode":1}}}')) as request:
            result = check_sources.probe('https://example.com/base/',3)
        self.assertTrue(result['valid'])
        self.assertEqual(result['apps'],1)
        self.assertEqual(request.call_args.args[0].full_url,'https://example.com/base/all.json')
        self.assertEqual(request.call_args.kwargs['timeout'],3)
        self.assertGreaterEqual(result['ms'],0)

    def test_rejects_invalid_json_schema_records_and_html(self):
        for body in ('<html>oops</html>','{}','{"schemaVer":2,"apps":{}}','{"schemaVer":1,"apps":{"demo":{"app":"wrong"}}}','{"schemaVer":1,"apps":{"all":{"app":"all"}}}','{"schemaVer":1,"apps":{"demo":{"app":"demo","verCode":false}}}'):
            with patch.object(check_sources.urllib.request,'urlopen',return_value=self.response(body)):
                result = check_sources.probe('https://example.com')
            self.assertFalse(result['valid'],body)
            self.assertTrue(result['error'])

    def test_http_and_network_errors_are_recorded(self):
        for error in (urllib.error.HTTPError('u',401,'Unauthorized',{},None),urllib.error.URLError('DNS failure'),TimeoutError('timed out')):
            with patch.object(check_sources.urllib.request,'urlopen',side_effect=error):
                result = check_sources.probe('https://example.com')
            self.assertFalse(result['valid'])
            self.assertIn(str(error.reason) if isinstance(error,urllib.error.HTTPError) else str(error),result['error'])

    def test_each_source_is_measured_once_across_profiles(self):
        profiles = {'GLOBAL':['a','b'], 'CN':['b','a']}
        with patch.object(check_sources,'probe',side_effect=lambda source,timeout: {'source':source,'valid':True}) as probe:
            results = check_sources.measure(profiles,2)
        self.assertEqual(probe.call_count,2)
        self.assertEqual(list(results),['a','b'])

    def test_actual_http_round_trip_and_status(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.path)
                self.send_response(200 if self.path == '/all.json' else 404)
                self.end_headers()
                self.wfile.write(b'{"schemaVer":1,"apps":{}}')
            def log_message(self,*args):
                pass
        server = ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            base = f'http://127.0.0.1:{server.server_port}'
            self.assertTrue(check_sources.probe(base)['valid'])
            failed = check_sources.probe(base+'/missing')
            self.assertFalse(failed['valid'])
            self.assertEqual(failed['http'],404)
            self.assertEqual(requests,['/all.json','/missing/all.json'])
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_report_identifies_actual_execution_environment(self):
        with patch.dict(check_sources.os.environ,{'GITHUB_ACTIONS':'true'}):
            self.assertIn('Environment: GitHub Actions runner',check_sources.report({},{}))
        with patch.dict(check_sources.os.environ,{'GITHUB_ACTIONS':''}):
            self.assertIn('Environment: local process',check_sources.report({},{}))

    def test_report_preserves_both_orders_and_escapes_errors(self):
        sources = ['https://a.example','https://b.example']
        results = {s:dict(source=s,url=s+'/all.json',http=404,valid=False,ms=1.25,apps='—',error='bad|reason\nnext') for s in sources}
        report = check_sources.report({'GLOBAL':sources,'CN':sources[::-1]},results)
        global_report, cn = report.split('## CN')
        self.assertLess(global_report.index('a.example'),global_report.index('b.example'))
        self.assertLess(cn.index('b.example'),cn.index('a.example'))
        self.assertIn('bad\\|reason next',report)
        self.assertIn('1.25 ms',report)
        self.assertIn('+08:00',report)


if __name__ == '__main__':
    unittest.main()
