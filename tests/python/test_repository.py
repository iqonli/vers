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
        license_text = Path('LICENSE').read_text(encoding='utf-8')
        self.assertIn('MIT License',license_text)
        self.assertIn('Copyright (c) 2026 IQ Online Studio',license_text)

        client_sources = (
            'lib/cmd/vers.cmd',
            'lib/cpp/vers.hpp',
            'lib/csharp/Vers.cs',
            'lib/dart/vers.dart',
            'lib/go/vers.go',
            'lib/java/VersClient.java',
            'lib/javascript/vers.js',
            'lib/kotlin/VersKotlinClient.kt',
            'lib/powershell/vers.ps1',
            'lib/python/vers.py',
            'lib/shell/vers.sh',
        )
        for name in client_sources:
            head = Path(name).read_text(encoding='utf-8')[:3000]
            self.assertIn('MIT License',head,name)
            self.assertIn('Copyright (c) 2026 IQ Online Studio',head,name)
            self.assertIn('THE SOFTWARE IS PROVIDED "AS IS"',head,name)

        def has_mit_header(path):
            content = path.read_text(encoding='utf-8')
            if content.startswith('#!/'):
                content = content.split('\\n',1)[1]
            return content.startswith((
                '# MIT License',
                '/*\\nMIT License',
                '<!--\\nMIT License',
                '// MIT License',
                '@rem MIT License',
            ))

        for root in ('tests','tools','.github'):
            for path in Path(root).rglob('*'):
                if path.is_file():
                    self.assertFalse(has_mit_header(path),str(path))

        for name in ('lib/go/go.mod','lib/go/vers_test.go','a/_headers','netlify.toml','render.yaml'):
            self.assertFalse(has_mit_header(Path(name)),name)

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
