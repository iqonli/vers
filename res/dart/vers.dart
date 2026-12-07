library libiqonlivers;

import 'dart:async';
import 'dart:convert';
import 'package:http/http.dart' as http;

const int schemaVersion = 1;
const List<String> defaultSources = [
  'https://iqonli.com/vers',
  'https://iqonlivers.onrender.com',
  'https://raw.githubusercontent.com/iqonli/vers/main',
  'https://cdn.jsdelivr.net/gh/iqonli/vers@main',
  'https://iqonli.github.io/vers',
];

class VersException implements Exception {
  final String message;
  VersException(this.message);
  @override
  String toString() => message;
}

bool validApp(String app) {
  const allowed = r"abcdefghijklmnopqrstuvwxyz0123456789-._~!const allowed = "abcdefghijklmnopqrstuvwxyz0123456789-._~!$&'()+,;=@";'()+,;=@";
  if (app.isEmpty || app == '.' || app == '..' || app.endsWith('.')) return false;
  if (app.runes.any((r) => r > 127 || !allowed.contains(String.fromCharCode(r)))) return false;
  const reserved = {'con', 'prn', 'aux', 'nul', r'conin
  final base = app.split('.').first;
  if (reserved.contains(base)) return false;
  for (var i = 1; i <= 9; i++) {
    if (base == 'com$i' || base == 'lpt$i') return false;
  }
  return true;
}

Map<String, dynamic> _parseObject(String raw) {
  final value = jsonDecode(raw);
  if (value is! Map<String, dynamic>) throw VersException('JSON root must be an object');
  return value;
}

Map<String, dynamic> _validateApp(String raw, String? expected) {
  final value = _parseObject(raw);
  if (value['schemaVer'] != schemaVersion || value['schemaVer'] is! int) {
    throw VersException('unsupported or missing schemaVer');
  }
  final app = value['app'];
  if (app is! String || !validApp(app) || (expected != null && app != expected)) {
    throw VersException('invalid or mismatched app');
  }
  return value;
}

Map<String, dynamic> _validateAll(String raw) {
  final value = _parseObject(raw);
  if (value['schemaVer'] != schemaVersion || value['schemaVer'] is! int ||
      value['apps'] is! Map<String, dynamic>) throw VersException('invalid vers.json');
  final apps = value['apps'] as Map<String, dynamic>;
  for (final entry in apps.entries) {
    if (!validApp(entry.key) || entry.value is! Map<String, dynamic> ||
        (entry.value as Map<String, dynamic>)['app'] != entry.key) {
      throw VersException('invalid app entry in vers.json');
    }
  }
  return value;
}

String _decimalNormalize(String s) {
  final value = s.replaceFirst(RegExp(r'^0+'), '');
  return value.isEmpty ? '0' : value;
}

int _decimalCompare(String a, String b) {
  a = _decimalNormalize(a);
  b = _decimalNormalize(b);
  if (a.length != b.length) return a.length > b.length ? 1 : -1;
  return a.compareTo(b).sign;
}

List<String> _separatorOrder(String s) {
  final seen = <String>{};
  final result = <String>[];
  for (final r in s.split('')) {
    if ('.+-_'.contains(r) && seen.add(r)) result.add(r);
  }
  return result;
}

int _unicodeCompare(String a, String b) {
  final aa = a.runes.toList(), bb = b.runes.toList();
  for (var i = 0; i < aa.length && i < bb.length; i++) {
    if (aa[i] != bb[i]) return aa[i] > bb[i] ? 1 : -1;
  }
  return aa.length.compareTo(bb.length).sign;
}

int? _versionCompare(String a, String b) {
  final allowed = RegExp(r'^[0-9.+_-]*$');
  if (!allowed.hasMatch(a) || !allowed.hasMatch(b)) return _unicodeCompare(a, b);
  final oa = _separatorOrder(a), ob = _separatorOrder(b);
  final common = oa.where(ob.contains).toList();
  if (common.join() != ob.where(oa.contains).join()) return null;
  final aa = a.split(RegExp(r'[.+_-]'));
  final bb = b.split(RegExp(r'[.+_-]'));
  for (var i = 0; i < (aa.length > bb.length ? aa.length : bb.length); i++) {
    final cmp = _decimalCompare(i < aa.length ? aa[i] : '0', i < bb.length ? bb[i] : '0');
    if (cmp != 0) return cmp;
  }
  return 0;
}

int? _dateValue(dynamic value) {
  if (value is! String) return null;
  final date = RegExp(r'^(\d{4})-(\d{2})-(\d{2})$').firstMatch(value);
  if (date != null) {
    try {
      final y = int.parse(date.group(1)!);
      final m = int.parse(date.group(2)!);
      final d = int.parse(date.group(3)!);
      final dt = DateTime.utc(y, m, d);
      if (dt.year != y || dt.month != m || dt.day != d) return null;
      return dt.millisecondsSinceEpoch ~/ 1000;
    } catch (_) { return null; }
  }
  final m = RegExp(r'^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})(Z|([+-])(\d{2}):(\d{2}))$').firstMatch(value);
  if (m == null) return null;
  try {
    final pieces = m.group(1)!.split('-').map(int.parse).toList();
    final h = int.parse(m.group(2)!);
    final mi = int.parse(m.group(3)!);
    final sec = int.parse(m.group(4)!);
    if (h > 23 || mi > 59 || sec > 59) return null;
    final local = DateTime.utc(pieces[0], pieces[1], pieces[2], h, mi, sec);
    if (local.year != pieces[0] || local.month != pieces[1] || local.day != pieces[2]) return null;
    var offset = 0;
    if (m.group(5) != 'Z') {
      final oh = int.parse(m.group(7)!);
      final om = int.parse(m.group(8)!);
      if (oh > 23 || om > 59) return null;
      offset = (oh * 60 + om) * 60;
      if (m.group(6) == '-') offset = -offset;
    }
    return local.millisecondsSinceEpoch ~/ 1000 - offset;
  } catch (_) { return null; }
}

class VersResult {
  final String status;
  final String? comparedBy;
  final String? source;
  final Map<String, dynamic>? remote;
  final String? error;
  const VersResult(this.status, this.comparedBy, this.source, this.remote, this.error);
}

class VersClient {
  final List<String> sources;
  final Duration timeout;
  final http.Client _http;

  VersClient({List<String>? sources, this.timeout = const Duration(seconds: 5), http.Client? client})
      : sources = (sources ?? defaultSources).map((s) => s.replaceFirst(RegExp(r'/+$'), '')).toList(),
        _http = client ?? http.Client();

  Future<String> _request(String url) async {
    final response = await _http.get(Uri.parse(url), headers: {
      'Accept': 'application/json, text/plain, */*',
      'Cache-Control': 'no-cache',
    }).timeout(timeout);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw VersException('HTTP ' + response.statusCode.toString());
    }
    return utf8.decode(response.bodyBytes);
  }

  Future<T> _fetch<T>(String path, T Function(String) validate) async {
    final errors = <String>[];
    for (final source in sources) {
      try {
        final raw = await _request('$source/$path');
        return validate(raw);
      } catch (e) {
        errors.add('$source: $e');
      }
    }
    throw VersException('all data sources failed: ' + errors.join(' | '));
  }

  Future<Map<String, dynamic>> _fetchApp(String app, {String? requiredField}) {
    if (!validApp(app)) return Future.error(VersException('invalid app identifier'));
    return _fetch('$app.json', (raw) {
      final value = _validateApp(raw, app);
      if (requiredField != null && !value.containsKey(requiredField)) throw VersException('field not found');
      return value;
    });
  }

  Future<String> getRawApp(String app) {
    if (!validApp(app)) return Future.error(VersException('invalid app identifier'));
    return _fetch('$app.json', (raw) { _validateApp(raw, app); return raw; });
  }

  Future<Map<String, dynamic>> getApp(String app) => _fetchApp(app);

  Future<dynamic> getField(String app, String field) async {
    final value = await _fetchApp(app, requiredField: field);
    return value[field];
  }

  Future<String> getFieldText(String app, String field) {
    if (!validApp(app) || field.isEmpty || field.contains('/') || field.contains(r'\')) {
      return Future.error(VersException('invalid app or field name'));
    }
    final path = app + '/' + Uri.encodeComponent(field) + '.txt';
    return _fetch(path, (raw) => raw);
  }

  Future<String> getRawAll() => _fetch('vers.json', (raw) { _validateAll(raw); return raw; });
  Future<Map<String, dynamic>> getAll() => _fetch('vers.json', _validateAll);

  Future<VersResult> check(String localJson) async {
    String? source;
    Map<String, dynamic>? remote;
    try {
      final local = _validateApp(localJson, null);
      final app = local['app'] as String;
      final errors = <String>[];
      for (final candidate in sources) {
        try {
          final raw = await _request('$candidate/$app.json');
          remote = _validateApp(raw, app);
          source = candidate;
          break;
        } catch (e) { errors.add('$candidate: $e'); }
      }
      if (remote == null) throw VersException('all data sources failed: ' + errors.join(' | '));
      final compared = _compare(local, remote);
      return VersResult(compared.$1 > 0 ? 'UPDATE' : compared.$1 < 0 ? 'OLDER' : 'SAME',
          compared.$2, source, remote, null);
    } catch (e) {
      return VersResult('ERROR', null, source, remote, e.toString());
    }
  }

  (int, String) _compare(Map<String, dynamic> local, Map<String, dynamic> remote) {
    for (final field in ['verCode', 'verDate', 'verName', 'verFull']) {
      final a = local[field], b = remote[field];
      if (a == null || b == null) continue;
      if (field == 'verCode') {
        if (a is int && b is int && a >= 0 && b >= 0 &&
            a <= 9007199254740991 && b <= 9007199254740991) return (b.compareTo(a).sign, field);
      } else if (field == 'verDate') {
        final da = _dateValue(a), db = _dateValue(b);
        if (da != null && db != null) return (db.compareTo(da).sign, field);
      } else if (a is String && b is String) {
        final cmp = _versionCompare(a, b);
        if (cmp != null) return (-cmp, field);
      }
    }
    throw VersException('no comparable version field');
  }

  void close() => _http.close();
}
, r'conout
  final base = app.split('.').first;
  if (reserved.contains(base)) return false;
  for (var i = 1; i <= 9; i++) {
    if (base == 'com$i' || base == 'lpt$i') return false;
  }
  return true;
}

Map<String, dynamic> _parseObject(String raw) {
  final value = jsonDecode(raw);
  if (value is! Map<String, dynamic>) throw VersException('JSON root must be an object');
  return value;
}

Map<String, dynamic> _validateApp(String raw, String? expected) {
  final value = _parseObject(raw);
  if (value['schemaVer'] != schemaVersion || value['schemaVer'] is! int) {
    throw VersException('unsupported or missing schemaVer');
  }
  final app = value['app'];
  if (app is! String || !validApp(app) || (expected != null && app != expected)) {
    throw VersException('invalid or mismatched app');
  }
  return value;
}

Map<String, dynamic> _validateAll(String raw) {
  final value = _parseObject(raw);
  if (value['schemaVer'] != schemaVersion || value['schemaVer'] is! int ||
      value['apps'] is! Map<String, dynamic>) throw VersException('invalid vers.json');
  final apps = value['apps'] as Map<String, dynamic>;
  for (final entry in apps.entries) {
    if (!validApp(entry.key) || entry.value is! Map<String, dynamic> ||
        (entry.value as Map<String, dynamic>)['app'] != entry.key) {
      throw VersException('invalid app entry in vers.json');
    }
  }
  return value;
}

String _decimalNormalize(String s) {
  final value = s.replaceFirst(RegExp(r'^0+'), '');
  return value.isEmpty ? '0' : value;
}

int _decimalCompare(String a, String b) {
  a = _decimalNormalize(a);
  b = _decimalNormalize(b);
  if (a.length != b.length) return a.length > b.length ? 1 : -1;
  return a.compareTo(b).sign;
}

List<String> _separatorOrder(String s) {
  final seen = <String>{};
  final result = <String>[];
  for (final r in s.split('')) {
    if ('.+-_'.contains(r) && seen.add(r)) result.add(r);
  }
  return result;
}

int _unicodeCompare(String a, String b) {
  final aa = a.runes.toList(), bb = b.runes.toList();
  for (var i = 0; i < aa.length && i < bb.length; i++) {
    if (aa[i] != bb[i]) return aa[i] > bb[i] ? 1 : -1;
  }
  return aa.length.compareTo(bb.length).sign;
}

int? _versionCompare(String a, String b) {
  final allowed = RegExp(r'^[0-9.+_-]*$');
  if (!allowed.hasMatch(a) || !allowed.hasMatch(b)) return _unicodeCompare(a, b);
  final oa = _separatorOrder(a), ob = _separatorOrder(b);
  final common = oa.where(ob.contains).toList();
  if (common.join() != ob.where(oa.contains).join()) return null;
  final aa = a.split(RegExp(r'[.+_-]'));
  final bb = b.split(RegExp(r'[.+_-]'));
  for (var i = 0; i < (aa.length > bb.length ? aa.length : bb.length); i++) {
    final cmp = _decimalCompare(i < aa.length ? aa[i] : '0', i < bb.length ? bb[i] : '0');
    if (cmp != 0) return cmp;
  }
  return 0;
}

int? _dateValue(dynamic value) {
  if (value is! String) return null;
  final date = RegExp(r'^(\d{4})-(\d{2})-(\d{2})$').firstMatch(value);
  if (date != null) {
    try {
      final y = int.parse(date.group(1)!);
      final m = int.parse(date.group(2)!);
      final d = int.parse(date.group(3)!);
      final dt = DateTime.utc(y, m, d);
      if (dt.year != y || dt.month != m || dt.day != d) return null;
      return dt.millisecondsSinceEpoch ~/ 1000;
    } catch (_) { return null; }
  }
  final m = RegExp(r'^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})(Z|([+-])(\d{2}):(\d{2}))$').firstMatch(value);
  if (m == null) return null;
  try {
    final pieces = m.group(1)!.split('-').map(int.parse).toList();
    final h = int.parse(m.group(2)!);
    final mi = int.parse(m.group(3)!);
    final sec = int.parse(m.group(4)!);
    if (h > 23 || mi > 59 || sec > 59) return null;
    final local = DateTime.utc(pieces[0], pieces[1], pieces[2], h, mi, sec);
    if (local.year != pieces[0] || local.month != pieces[1] || local.day != pieces[2]) return null;
    var offset = 0;
    if (m.group(5) != 'Z') {
      final oh = int.parse(m.group(7)!);
      final om = int.parse(m.group(8)!);
      if (oh > 23 || om > 59) return null;
      offset = (oh * 60 + om) * 60;
      if (m.group(6) == '-') offset = -offset;
    }
    return local.millisecondsSinceEpoch ~/ 1000 - offset;
  } catch (_) { return null; }
}

class VersResult {
  final String status;
  final String? comparedBy;
  final String? source;
  final Map<String, dynamic>? remote;
  final String? error;
  const VersResult(this.status, this.comparedBy, this.source, this.remote, this.error);
}

class VersClient {
  final List<String> sources;
  final Duration timeout;
  final http.Client _http;

  VersClient({List<String>? sources, this.timeout = const Duration(seconds: 5), http.Client? client})
      : sources = (sources ?? defaultSources).map((s) => s.replaceFirst(RegExp(r'/+$'), '')).toList(),
        _http = client ?? http.Client();

  Future<String> _request(String url) async {
    final response = await _http.get(Uri.parse(url), headers: {
      'Accept': 'application/json, text/plain, */*',
      'Cache-Control': 'no-cache',
    }).timeout(timeout);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw VersException('HTTP ' + response.statusCode.toString());
    }
    return utf8.decode(response.bodyBytes);
  }

  Future<T> _fetch<T>(String path, T Function(String) validate) async {
    final errors = <String>[];
    for (final source in sources) {
      try {
        final raw = await _request('$source/$path');
        return validate(raw);
      } catch (e) {
        errors.add('$source: $e');
      }
    }
    throw VersException('all data sources failed: ' + errors.join(' | '));
  }

  Future<Map<String, dynamic>> _fetchApp(String app, {String? requiredField}) {
    if (!validApp(app)) return Future.error(VersException('invalid app identifier'));
    return _fetch('$app.json', (raw) {
      final value = _validateApp(raw, app);
      if (requiredField != null && !value.containsKey(requiredField)) throw VersException('field not found');
      return value;
    });
  }

  Future<String> getRawApp(String app) {
    if (!validApp(app)) return Future.error(VersException('invalid app identifier'));
    return _fetch('$app.json', (raw) { _validateApp(raw, app); return raw; });
  }

  Future<Map<String, dynamic>> getApp(String app) => _fetchApp(app);

  Future<dynamic> getField(String app, String field) async {
    final value = await _fetchApp(app, requiredField: field);
    return value[field];
  }

  Future<String> getFieldText(String app, String field) {
    if (!validApp(app) || field.isEmpty || field.contains('/') || field.contains(r'\')) {
      return Future.error(VersException('invalid app or field name'));
    }
    final path = app + '/' + Uri.encodeComponent(field) + '.txt';
    return _fetch(path, (raw) => raw);
  }

  Future<String> getRawAll() => _fetch('vers.json', (raw) { _validateAll(raw); return raw; });
  Future<Map<String, dynamic>> getAll() => _fetch('vers.json', _validateAll);

  Future<VersResult> check(String localJson) async {
    String? source;
    Map<String, dynamic>? remote;
    try {
      final local = _validateApp(localJson, null);
      final app = local['app'] as String;
      final errors = <String>[];
      for (final candidate in sources) {
        try {
          final raw = await _request('$candidate/$app.json');
          remote = _validateApp(raw, app);
          source = candidate;
          break;
        } catch (e) { errors.add('$candidate: $e'); }
      }
      if (remote == null) throw VersException('all data sources failed: ' + errors.join(' | '));
      final compared = _compare(local, remote);
      return VersResult(compared.$1 > 0 ? 'UPDATE' : compared.$1 < 0 ? 'OLDER' : 'SAME',
          compared.$2, source, remote, null);
    } catch (e) {
      return VersResult('ERROR', null, source, remote, e.toString());
    }
  }

  (int, String) _compare(Map<String, dynamic> local, Map<String, dynamic> remote) {
    for (final field in ['verCode', 'verDate', 'verName', 'verFull']) {
      final a = local[field], b = remote[field];
      if (a == null || b == null) continue;
      if (field == 'verCode') {
        if (a is int && b is int && a >= 0 && b >= 0 &&
            a <= 9007199254740991 && b <= 9007199254740991) return (b.compareTo(a).sign, field);
      } else if (field == 'verDate') {
        final da = _dateValue(a), db = _dateValue(b);
        if (da != null && db != null) return (db.compareTo(da).sign, field);
      } else if (a is String && b is String) {
        final cmp = _versionCompare(a, b);
        if (cmp != null) return (-cmp, field);
      }
    }
    throw VersException('no comparable version field');
  }

  void close() => _http.close();
}
};
  final base = app.split('.').first;
  if (reserved.contains(base)) return false;
  for (var i = 1; i <= 9; i++) {
    if (base == 'com$i' || base == 'lpt$i') return false;
  }
  return true;
}

Map<String, dynamic> _parseObject(String raw) {
  final value = jsonDecode(raw);
  if (value is! Map<String, dynamic>) throw VersException('JSON root must be an object');
  return value;
}

Map<String, dynamic> _validateApp(String raw, String? expected) {
  final value = _parseObject(raw);
  if (value['schemaVer'] != schemaVersion || value['schemaVer'] is! int) {
    throw VersException('unsupported or missing schemaVer');
  }
  final app = value['app'];
  if (app is! String || !validApp(app) || (expected != null && app != expected)) {
    throw VersException('invalid or mismatched app');
  }
  return value;
}

Map<String, dynamic> _validateAll(String raw) {
  final value = _parseObject(raw);
  if (value['schemaVer'] != schemaVersion || value['schemaVer'] is! int ||
      value['apps'] is! Map<String, dynamic>) throw VersException('invalid vers.json');
  final apps = value['apps'] as Map<String, dynamic>;
  for (final entry in apps.entries) {
    if (!validApp(entry.key) || entry.value is! Map<String, dynamic> ||
        (entry.value as Map<String, dynamic>)['app'] != entry.key) {
      throw VersException('invalid app entry in vers.json');
    }
  }
  return value;
}

String _decimalNormalize(String s) {
  final value = s.replaceFirst(RegExp(r'^0+'), '');
  return value.isEmpty ? '0' : value;
}

int _decimalCompare(String a, String b) {
  a = _decimalNormalize(a);
  b = _decimalNormalize(b);
  if (a.length != b.length) return a.length > b.length ? 1 : -1;
  return a.compareTo(b).sign;
}

List<String> _separatorOrder(String s) {
  final seen = <String>{};
  final result = <String>[];
  for (final r in s.split('')) {
    if ('.+-_'.contains(r) && seen.add(r)) result.add(r);
  }
  return result;
}

int _unicodeCompare(String a, String b) {
  final aa = a.runes.toList(), bb = b.runes.toList();
  for (var i = 0; i < aa.length && i < bb.length; i++) {
    if (aa[i] != bb[i]) return aa[i] > bb[i] ? 1 : -1;
  }
  return aa.length.compareTo(bb.length).sign;
}

int? _versionCompare(String a, String b) {
  final allowed = RegExp(r'^[0-9.+_-]*$');
  if (!allowed.hasMatch(a) || !allowed.hasMatch(b)) return _unicodeCompare(a, b);
  final oa = _separatorOrder(a), ob = _separatorOrder(b);
  final common = oa.where(ob.contains).toList();
  if (common.join() != ob.where(oa.contains).join()) return null;
  final aa = a.split(RegExp(r'[.+_-]'));
  final bb = b.split(RegExp(r'[.+_-]'));
  for (var i = 0; i < (aa.length > bb.length ? aa.length : bb.length); i++) {
    final cmp = _decimalCompare(i < aa.length ? aa[i] : '0', i < bb.length ? bb[i] : '0');
    if (cmp != 0) return cmp;
  }
  return 0;
}

int? _dateValue(dynamic value) {
  if (value is! String) return null;
  final date = RegExp(r'^(\d{4})-(\d{2})-(\d{2})$').firstMatch(value);
  if (date != null) {
    try {
      final y = int.parse(date.group(1)!);
      final m = int.parse(date.group(2)!);
      final d = int.parse(date.group(3)!);
      final dt = DateTime.utc(y, m, d);
      if (dt.year != y || dt.month != m || dt.day != d) return null;
      return dt.millisecondsSinceEpoch ~/ 1000;
    } catch (_) { return null; }
  }
  final m = RegExp(r'^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})(Z|([+-])(\d{2}):(\d{2}))$').firstMatch(value);
  if (m == null) return null;
  try {
    final pieces = m.group(1)!.split('-').map(int.parse).toList();
    final h = int.parse(m.group(2)!);
    final mi = int.parse(m.group(3)!);
    final sec = int.parse(m.group(4)!);
    if (h > 23 || mi > 59 || sec > 59) return null;
    final local = DateTime.utc(pieces[0], pieces[1], pieces[2], h, mi, sec);
    if (local.year != pieces[0] || local.month != pieces[1] || local.day != pieces[2]) return null;
    var offset = 0;
    if (m.group(5) != 'Z') {
      final oh = int.parse(m.group(7)!);
      final om = int.parse(m.group(8)!);
      if (oh > 23 || om > 59) return null;
      offset = (oh * 60 + om) * 60;
      if (m.group(6) == '-') offset = -offset;
    }
    return local.millisecondsSinceEpoch ~/ 1000 - offset;
  } catch (_) { return null; }
}

class VersResult {
  final String status;
  final String? comparedBy;
  final String? source;
  final Map<String, dynamic>? remote;
  final String? error;
  const VersResult(this.status, this.comparedBy, this.source, this.remote, this.error);
}

class VersClient {
  final List<String> sources;
  final Duration timeout;
  final http.Client _http;

  VersClient({List<String>? sources, this.timeout = const Duration(seconds: 5), http.Client? client})
      : sources = (sources ?? defaultSources).map((s) => s.replaceFirst(RegExp(r'/+$'), '')).toList(),
        _http = client ?? http.Client();

  Future<String> _request(String url) async {
    final response = await _http.get(Uri.parse(url), headers: {
      'Accept': 'application/json, text/plain, */*',
      'Cache-Control': 'no-cache',
    }).timeout(timeout);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw VersException('HTTP ' + response.statusCode.toString());
    }
    return utf8.decode(response.bodyBytes);
  }

  Future<T> _fetch<T>(String path, T Function(String) validate) async {
    final errors = <String>[];
    for (final source in sources) {
      try {
        final raw = await _request('$source/$path');
        return validate(raw);
      } catch (e) {
        errors.add('$source: $e');
      }
    }
    throw VersException('all data sources failed: ' + errors.join(' | '));
  }

  Future<Map<String, dynamic>> _fetchApp(String app, {String? requiredField}) {
    if (!validApp(app)) return Future.error(VersException('invalid app identifier'));
    return _fetch('$app.json', (raw) {
      final value = _validateApp(raw, app);
      if (requiredField != null && !value.containsKey(requiredField)) throw VersException('field not found');
      return value;
    });
  }

  Future<String> getRawApp(String app) {
    if (!validApp(app)) return Future.error(VersException('invalid app identifier'));
    return _fetch('$app.json', (raw) { _validateApp(raw, app); return raw; });
  }

  Future<Map<String, dynamic>> getApp(String app) => _fetchApp(app);

  Future<dynamic> getField(String app, String field) async {
    final value = await _fetchApp(app, requiredField: field);
    return value[field];
  }

  Future<String> getFieldText(String app, String field) {
    if (!validApp(app) || field.isEmpty || field.contains('/') || field.contains(r'\')) {
      return Future.error(VersException('invalid app or field name'));
    }
    final path = app + '/' + Uri.encodeComponent(field) + '.txt';
    return _fetch(path, (raw) => raw);
  }

  Future<String> getRawAll() => _fetch('vers.json', (raw) { _validateAll(raw); return raw; });
  Future<Map<String, dynamic>> getAll() => _fetch('vers.json', _validateAll);

  Future<VersResult> check(String localJson) async {
    String? source;
    Map<String, dynamic>? remote;
    try {
      final local = _validateApp(localJson, null);
      final app = local['app'] as String;
      final errors = <String>[];
      for (final candidate in sources) {
        try {
          final raw = await _request('$candidate/$app.json');
          remote = _validateApp(raw, app);
          source = candidate;
          break;
        } catch (e) { errors.add('$candidate: $e'); }
      }
      if (remote == null) throw VersException('all data sources failed: ' + errors.join(' | '));
      final compared = _compare(local, remote);
      return VersResult(compared.$1 > 0 ? 'UPDATE' : compared.$1 < 0 ? 'OLDER' : 'SAME',
          compared.$2, source, remote, null);
    } catch (e) {
      return VersResult('ERROR', null, source, remote, e.toString());
    }
  }

  (int, String) _compare(Map<String, dynamic> local, Map<String, dynamic> remote) {
    for (final field in ['verCode', 'verDate', 'verName', 'verFull']) {
      final a = local[field], b = remote[field];
      if (a == null || b == null) continue;
      if (field == 'verCode') {
        if (a is int && b is int && a >= 0 && b >= 0 &&
            a <= 9007199254740991 && b <= 9007199254740991) return (b.compareTo(a).sign, field);
      } else if (field == 'verDate') {
        final da = _dateValue(a), db = _dateValue(b);
        if (da != null && db != null) return (db.compareTo(da).sign, field);
      } else if (a is String && b is String) {
        final cmp = _versionCompare(a, b);
        if (cmp != null) return (-cmp, field);
      }
    }
    throw VersException('no comparable version field');
  }

  void close() => _http.close();
}
