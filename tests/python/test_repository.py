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
import re
import subprocess
import unittest


class RepositoryTests(unittest.TestCase):
    def test_library_has_no_embedded_sources(self):
        self.assertFalse(Path('res').exists())
        code = {'.py','.java','.cs','.kt','.go','.dart','.js','.hpp','.sh','.ps1','.cmd'}
        for path in Path('lib').rglob('*'):
            if path.is_file() and path.suffix in code:
                self.assertNotRegex(path.read_text(encoding='utf-8'), r'https?://', str(path))

    def test_shared_source_list(self):
        from urllib.parse import urlsplit
        sources = json.loads(Path('lib/sources.json').read_text(encoding='utf-8'))
        self.assertEqual(set(sources), {'GLOBAL', 'CN'})
        from vers import VersClient
        for values in sources.values():
            self.assertEqual(list(VersClient(sources=values).sources), values)
            self.assertEqual(len(values), 12)
            self.assertEqual(len(values), len(set(values)))
            self.assertNotIn('https://iqonlivers.netlify.app', values)
            for source in values:
                url = urlsplit(source)
                self.assertEqual(url.scheme, 'https')
                self.assertTrue(url.netloc)
                self.assertFalse(url.query or url.fragment)
                self.assertFalse(source.endswith('/'))
                self.assertFalse(url.path.endswith('.json'))
        global_sources, cn = sources['GLOBAL'], sources['CN']
        self.assertEqual(cn, global_sources[9:10] + global_sources[2:9] + global_sources[1:2] + global_sources[10:] + global_sources[:1])
        readme = Path('README.md').read_text(encoding='utf-8')
        self.assertIn('https://iqonlivers.netlify.app', readme)
        self.assertIn('Netlify 镜像暂时停用', readme)
        self.assertEqual([urlsplit(x).netloc for x in global_sources[2:9]],
                         ['gh-proxy.org','ghproxy.net','edgeone.gh-proxy.org','ghfast.top','gh.catmak.name','wget.la','g.blfrp.cn'])

    def test_license_headers(self):
        code = {'.py','.java','.cs','.kt','.kts','.go','.dart','.js','.cjs','.cpp','.hpp','.sh','.ps1','.cmd','.yml','.yaml','.csproj'}
        names = subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard'],text=True).splitlines()
        for name in names:
            path = Path(name)
            if not path.is_file() or not (name.startswith(('lib/','tests/','tools/','.github/'))):
                continue
            if path.suffix not in code and path.name != 'go.mod':
                continue
            head = path.read_text(encoding='utf-8')[:3000]
            self.assertIn('Copyright (c) 2026 IQ Online Studio',head,name)
            self.assertIn('THE SOFTWARE IS PROVIDED "AS IS"',head,name)
            self.assertIn('by IQ Online Studio, github.com/iqonli/vers',head,name)

    def test_published_data_and_text_fields(self):
        import sys
        sys.path.insert(0, str(Path('tools').resolve()))
        from build_database import build, validate_database, field_text
        combined = validate_database(json.loads(Path('a/all.json').read_text(encoding='utf-8')))
        records = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in Path('a').glob('*.json') if p.name != 'all.json'}
        self.assertEqual(set(combined['apps']), set(records))
        for app, record in records.items():
            self.assertEqual(combined['apps'][app], {k:v for k,v in record.items() if k != 'schemaVer'})
            for field, value in record.items():
                if field and '/' not in field and chr(92) not in field:
                    self.assertEqual(Path('a',app,field+'.txt').read_bytes(),field_text(value).encode('utf-8'))
        self.assertEqual(build(Path('.'),check=True), [])
