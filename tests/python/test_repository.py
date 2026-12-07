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
        from vers import VersClient
        client = VersClient(sources=sources)
        self.assertEqual(list(client.sources),sources)
        client.set_sources([])
        self.assertTrue(sources)
        self.assertIsInstance(sources,list)
        self.assertTrue(sources)
        self.assertEqual(len(sources),len(set(sources)))
        for source in sources:
            self.assertIsInstance(source,str)
            url = urlsplit(source)
            self.assertEqual(url.scheme,'https')
            self.assertTrue(url.netloc)
            self.assertFalse(url.query)
            self.assertFalse(url.fragment)
            self.assertFalse(source.endswith('/'))
            self.assertFalse(url.path.endswith('.json'))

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
        record = json.loads(Path('a/ezcd.json').read_text(encoding='utf-8'))
        combined = json.loads(Path('a/vers.json').read_text(encoding='utf-8'))
        self.assertEqual(record['schemaVer'],1)
        self.assertEqual(combined['schemaVer'],1)
        self.assertEqual(record['app'],'ezcd')
        self.assertEqual(combined['apps']['ezcd'],{k:v for k,v in record.items() if k!='schemaVer'})
        self.assertIsInstance(record['verCode'],int)
        self.assertGreater(record['verCode'],0)
        self.assertRegex(record['urlDown'],r'^https://github\.com/iqonli/ezCD/releases/download/')
        for field,value in record.items():
            expected=value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,separators=(',',':'))
            self.assertEqual(Path('a/ezcd',field+'.txt').read_text(encoding='utf-8'),expected)
