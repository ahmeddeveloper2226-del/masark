import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/models/classes.dart';
import '../data/models/study_help.dart' show TrainingSession;
import 'academic_providers.dart';
import 'providers.dart';
import 'study_help_providers.dart';

Map<String, dynamic> _map(dynamic j) => Map<String, dynamic>.from(j as Map);
List<Map<String, dynamic>> _list(dynamic j) =>
    (j as List? ?? const []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();

/// My classes and everything teachers gave me. Home and the classes page read the same list.
final myClassesProvider = FutureProvider.autoDispose<MyClasses>((ref) async {
  ref.watch(uidProvider);
  return MyClasses.fromJson(_map(await ref.watch(apiProvider).get('/classes')));
});

final oneClassProvider = FutureProvider.autoDispose.family<OneClass, String>((ref, id) async {
  final c = OneClass.fromJson(_map(await ref.watch(apiProvider).get('/classes/$id')));
  return c;
});

final classChatProvider = FutureProvider.autoDispose.family<List<ClassMessage>, String>((ref, id) async =>
    _list(await ref.watch(apiProvider).get('/classes/$id/chat')).map(ClassMessage.fromJson).toList());

final teacherReportsProvider = FutureProvider.autoDispose<List<TeacherReport>>((ref) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/students/me/reports')).map(TeacherReport.fromJson).toList();
});

class ClassActions {
  final Ref ref;
  ClassActions(this.ref);

  void _reload() {
    ref.invalidate(myClassesProvider);
    ref.invalidate(oneClassProvider);
  }

  /// A Teacher ID -> (the teacher's name, the classes that can be joined).
  Future<(String, List<ClassInfo>)> find(String code) async {
    final j = _map(await ref.read(apiProvider).get('/classes/find/${Uri.encodeComponent(code.trim())}'));
    return ('${j['teacher']}', _list(j['classes']).map(ClassInfo.fromJson).toList());
  }

  Future<void> join(String classId, String code) async {
    await ref.read(apiProvider).post('/classes/$classId/join', body: {'code': code.trim()});
    _reload();
    ref.invalidate(accessProvider);
    ref.read(actionsProvider).refreshHome(); // the class's subject and lectures arrived
  }

  Future<void> leave(String classId) async {
    await ref.read(apiProvider).delete('/classes/$classId');
    _reload();
    ref.invalidate(accessProvider);
  }

  Future<ClassMessage> write(String classId, String text) async => ClassMessage.fromJson(
      _map(await ref.read(apiProvider).post('/classes/$classId/chat', body: {'text': text})));

  void chatRead() => ref.invalidate(myClassesProvider);

  Future<Work> work(String id) async => Work.fromJson(_map(await ref.read(apiProvider).get('/work/$id')));

  Future<Work> start(String id) async {
    final w = Work.fromJson(_map(await ref.read(apiProvider).post('/work/$id/start')));
    _reload();
    return w;
  }

  Future<void> save(String id, Map<String, String> answers) =>
      ref.read(apiProvider).put('/work/$id/answers', body: {'answers': answers});

  /// -> how many photos are there now
  Future<int> addPhoto(String id, String path) async {
    final j = _map(await ref.read(apiProvider).uploadForm('/work/$id/photos', fields: const {}, files: [('photo', path, 'page.jpg')]));
    return (j['photos'] as num).toInt();
  }

  Future<void> clearPhotos(String id) => ref.read(apiProvider).delete('/work/$id/photos');

  Future<Work> submit(String id) async {
    final w = Work.fromJson(_map(await ref.read(apiProvider).post('/work/$id/submit')));
    _reload();
    ref.invalidate(homeworkProvider);
    ref.read(actionsProvider).refreshHome(); // a lecture's homework is ticked with it
    return w;
  }

  Future<TrainingSession> startSession(String id) async {
    final x = TrainingSession.fromJson(_map(await ref.read(apiProvider).post('/ai-sessions/$id/start?live=true')));
    _reload();
    return x;
  }

  void sessionDone() => _reload();
}

final classActionsProvider = Provider<ClassActions>((ref) => ClassActions(ref));
