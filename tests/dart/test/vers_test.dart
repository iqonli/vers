/*
MIT License

Copyright (c) 2026 IQ Online Studio

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
// by IQ Online Studio, github.com/iqonli/vers

import 'dart:convert';
import 'dart:io';

import '../../../lib/dart/vers.dart';

Future<void> main() async {
  final ids = jsonDecode(await File('../identifiers.json').readAsString());
  for (final value in ids['valid']) { assert(validApp(value), value); }
  for (final value in ids['invalid']) { assert(!validApp(value), value); }
  final transport = jsonDecode(await File("../transport.json").readAsString()) as List;
  final cases = jsonDecode(await File("../conformance.json").readAsString()) as List;
  final remote = <String, dynamic>{
    'schemaVer': 1, 'app': 'demo', 'name': 'Demo App', 'verCode': 2,
    'verDate': '2026-12-07', 'verName': '1.2-3+4_5',
    'verFull': '1.10.0_2', 'note': 'from-json',
  };
  final raw = jsonEncode(remote);
  final all = jsonEncode({
    'schemaVer': 1,
    'apps': {'demo': Map<String, dynamic>.from(remote)..remove('schemaVer')},
  });
  final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 8765);
  final serving = server.forEach((request) async {
    final path = request.uri.path;
    if (path.startsWith('/fields/')) {
      final value = <String,dynamic>{'schemaVer':1,'app':'demo'};
      if (path.startsWith('/fields/good/')) value.addAll({'':'empty-key','flag':false,'nil':null,'list':[false,null,{'a':1}]});
      request.response.write(jsonEncode(value));
      await request.response.close(); return;
    }
    if (path.startsWith('/transport/')) {
      final c = transport[int.parse(path.split('/')[2])];
      request.response.statusCode = c['status'];
      request.response.write(path.endsWith('vers.json') ? c['all'] : c['app']);
      await request.response.close(); return;
    }
    if (path.startsWith('/case/')) {
      request.response.write(jsonEncode(cases[int.parse(path.split('/')[2])]['remote']));
      await request.response.close();
      return;
    }
    final routes = <String, String>{
      '/bad/demo.json': '{"schemaVer":999,"app":"demo"}',
      '/bad/vers.json': '{"schemaVer":999,"apps":{}}',
      '/demo.json': raw,
      '/vers.json': all,
      '/demo/name.txt': 'Demo App TXT\n',
      '/demo/note.txt': 'plain text; not JSON\n',
      '/demo/empty.txt': '',
    };
    final body = routes[path];
    if (body == null) {
      request.response.statusCode = 404;
      request.response.write('not found');
    } else {
      request.response.statusCode = 200;
      request.response.write(body);
    }
    await request.response.close();
  });

  final base = 'http://127.0.0.1:8765';
  final configured = VersClient();
  try {
    assert((await configured.check('{"schemaVer":1,"app":"demo","verCode":1}')).status == 'ERROR');
    final values = ['$base/bad/'];
    configured.setSources(values); values.clear();
    configured.addSources(['$base/']);
    configured.addSources([]);
    assert(jsonEncode(await configured.getApp('demo')) == jsonEncode(remote));
    assert(configured.sources.join(' ') == '$base/bad $base');
    configured.setSources([]);
    var failed = false;
    try { await configured.getApp('demo'); } catch (e) { failed = e.toString() == 'no data sources configured'; }
    assert(failed);
  } finally { configured.close(); }
  final client = VersClient(sources: ['$base/bad', base], timeout: const Duration(seconds: 2));
  try {
    assert(validApp('demo.app_1'));
    for (final bad in ['', '.', '..', 'Demo', 'demo/', 'con', 'com1', 'name.']) {
      assert(!validApp(bad), 'accepted invalid app: $bad');
    }
    assert(jsonEncode(await client.getApp('demo')) == jsonEncode(remote));
    assert(await client.getRawApp('demo') == raw);
    assert(await client.getField('demo', 'note') == 'from-json');
    assert(await client.getFieldText('demo', 'note') == 'plain text; not JSON\n');
    assert(await client.getFieldText('demo', 'empty') == '');
    assert((await client.getAll())['apps']['demo']['app'] == 'demo');
    assert(await client.getRawAll() == all);

    var result = await client.check(jsonEncode({...remote, 'verCode': 1, 'verDate': '1900-01-01', 'verFull': '0'}));
    assert(result.status == 'UPDATE' && result.comparedBy == 'verCode');
    result = await client.check('{"schemaVer":1,"app":"demo","verCode":3}');
    assert(result.status == 'OLDER');
    result = await client.check('{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"invalid","verName":"1.2+3-4_5","verFull":"1.9.0_1"}');
    assert(result.status == 'UPDATE' && result.comparedBy == 'verFull');
    result = await client.check('{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"2026-12-07T01:00:00+01:00"}');
    assert(result.status == 'SAME' && result.comparedBy == 'verDate');
    result = await client.check('{"schemaVer":1,"app":"demo"}');
    assert(result.status == 'ERROR' && result.source == base);
    var rejected = false;
    try { await client.getApp('../demo'); } catch (_) { rejected = true; }
    assert(rejected);
    for (var i = 0; i < cases.length; i++) {
      final c = cases[i];
      final source = '$base/case/$i';
      final tested = VersClient(sources: [source, base]);
      try {
        final got = await tested.check(jsonEncode(c['local']));
        assert(got.status == c['status'] && got.comparedBy == c['field'] && got.source == source,
            '${c['name']}: ${got.status}/${got.comparedBy} ${got.error}');
      } finally { tested.close(); }
    }
    for (var i = 0; i < transport.length; i++) {
      final tested = VersClient(sources: ['$base/transport/$i', base]);
      try {
        assert((await tested.getApp('demo'))['verCode'] == 2, transport[i]['name']);
        assert((await tested.getAll())['apps']['demo']['verCode'] == 2, transport[i]['name']);
      } finally { tested.close(); }
    }
    final fields = VersClient(sources: ['$base/fields/missing', '$base/fields/good']);
    try {
      assert(await fields.getField('demo','') == 'empty-key');
      assert(await fields.getField('demo','flag') == false);
      assert(await fields.getField('demo','nil') == null);
      assert(jsonEncode(await fields.getField('demo','list')) == '[false,null,{"a":1}]');
    } finally { fields.close(); }
    print('Dart client: PASS (${cases.length} shared cases)');
  } finally {
    client.close();
    await server.close(force: true);
    await serving;
  }
}
