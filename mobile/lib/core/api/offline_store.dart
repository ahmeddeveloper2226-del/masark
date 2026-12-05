import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

/// Offline mode, on the device:
///  * the last good answer of every GET is kept (per account), so the app still shows the student's
///    day, subjects, plan and lectures without internet;
///  * ticks made offline (lecture watched / homework done, plan task done) wait in an outbox and are
///    sent in order when the connection is back. Until then they are applied to the saved answers,
///    so every tab shows them right away.
class OfflineStore {
  final SharedPreferences _prefs;
  final String Function() _uid;
  OfflineStore(this._prefs, this._uid);

  String get _ns => _uid().isEmpty ? '_' : _uid();
  String _cacheKey(String key) => 'offline.cache.$_ns.$key';
  String get _outboxKey => 'offline.outbox.$_ns';

  static String keyFor(String path, Map<String, dynamic>? query) {
    if (query == null || query.isEmpty) return path;
    final q = query.entries.map((e) => '${e.key}=${e.value}').toList()..sort();
    return '$path?${q.join('&')}';
  }

  // ------------------------------------------------------------------ cache
  void save(String key, dynamic data) {
    if (data is! Map && data is! List) return;
    try {
      _prefs.setString(_cacheKey(key), jsonEncode(data));
    } catch (_) {
      // not JSON-encodable (dates as objects...): simply not cached
    }
  }

  dynamic read(String key) {
    final raw = _prefs.getString(_cacheKey(key));
    if (raw == null) return null;
    try {
      return jsonDecode(raw);
    } catch (_) {
      return null;
    }
  }

  bool has(String key) => _prefs.containsKey(_cacheKey(key));

  void _edit(String key, dynamic Function(dynamic data) change) {
    final data = read(key);
    if (data == null) return;
    save(key, change(data));
  }

  // ------------------------------------------------------------------ outbox
  List<Map<String, dynamic>> get outbox {
    final raw = _prefs.getString(_outboxKey);
    if (raw == null) return [];
    try {
      return (jsonDecode(raw) as List).map((e) => Map<String, dynamic>.from(e as Map)).toList();
    } catch (_) {
      return [];
    }
  }

  void _setOutbox(List<Map<String, dynamic>> items) => _prefs.setString(_outboxKey, jsonEncode(items));

  void enqueue(String method, String path, {Map<String, dynamic>? query, Object? body}) {
    _setOutbox([...outbox, {'method': method, 'path': path, 'query': query, 'body': body}]);
    _applyLocally(path, query, body);
  }

  void dropFirst() {
    final items = outbox;
    if (items.isNotEmpty) _setOutbox(items.sublist(1));
  }

  /// Requests that may wait for the connection (safe to replay: they set a value, not toggle it).
  static bool canQueue(String method, String path) {
    if (method != 'PATCH') return false;
    return RegExp(r'^/subjects/[^/]+/lectures/[^/]+$').hasMatch(path) ||
        RegExp(r'^/study-plan/tasks/[^/]+$').hasMatch(path);
  }

  // ------------------------------------------------------------------ show queued ticks now
  void _applyLocally(String path, Map<String, dynamic>? query, Object? body) {
    final lec = RegExp(r'^/subjects/([^/]+)/lectures/([^/]+)$').firstMatch(path);
    if (lec != null && body is Map) {
      final flags = <String, bool>{
        if (body['watch_done'] is bool) 'watch': body['watch_done'] as bool,
        if (body['homework_done'] is bool) 'homework': body['homework_done'] as bool,
      };
      _applyTick(lec.group(1)!, lec.group(2)!, flags);
      return;
    }
    final task = RegExp(r'^/study-plan/tasks/([^/]+)$').firstMatch(path);
    if (task != null) {
      final done = '${query?['is_done']}' == 'true';
      final plan = read('/study-plan/current');
      if (plan is Map) {
        for (final t in (plan['tasks'] as List? ?? const [])) {
          if (t is Map && t['id'] == task.group(1)) {
            final eid = t['enrollment_id'] as String?, lid = t['lecture_id'] as String?, kind = t['kind'] as String?;
            if (eid != null && lid != null && kind != null) _applyTick(eid, lid, {kind: done});
          }
        }
      }
    }
  }

  void _applyTick(String eid, String lid, Map<String, bool> flags) {
    // the subject's lecture list
    _edit('/subjects/$eid/lectures', (data) {
      if (data is! List) return data;
      for (final l in data) {
        if (l is Map && l['id'] == lid) {
          if (flags.containsKey('watch') && l['watch_done'] != null) l['watch_done'] = flags['watch'];
          if (flags.containsKey('homework')) l['homework_done'] = flags['homework'];
          l['is_completed'] = (l['watch_done'] ?? true) == true && l['homework_done'] == true;
        }
      }
      return data;
    });
    // today's to-do list: ticked tasks leave it
    _edit('/home/today', (data) {
      if (data is! Map) return data;
      final tasks = (data['tasks'] as List? ?? const []).where((t) {
        if (t is! Map || t['lecture_id'] != lid) return true;
        return flags[t['kind']] != true;
      }).toList();
      final removed = (data['tasks'] as List? ?? const []).length - tasks.length;
      data['tasks'] = tasks;
      data['watch_left'] = tasks.where((t) => t is Map && t['kind'] == 'watch').length;
      data['homework_left'] = tasks.where((t) => t is Map && t['kind'] == 'homework').length;
      if (removed > 0) data['overdue'] = tasks.where((t) => t is Map && t['overdue'] == true).length;
      return data;
    });
    // this week's plan
    _edit('/study-plan/current', (data) {
      if (data is! Map) return data;
      for (final t in (data['tasks'] as List? ?? const [])) {
        if (t is Map && t['lecture_id'] == lid && flags.containsKey(t['kind'])) t['is_done'] = flags[t['kind']];
      }
      return data;
    });
  }
}
