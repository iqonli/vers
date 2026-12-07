import 'dart:convert';
import 'dart:io';

import '../../../res/dart/vers.dart';

Future<void> main() async {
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
    print('Dart client: PASS');
  } finally {
    client.close();
    await server.close(force: true);
    await serving;
  }
}
