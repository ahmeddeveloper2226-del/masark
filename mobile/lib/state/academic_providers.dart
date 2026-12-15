import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/models/academic.dart';
import 'providers.dart';

Map<String, dynamic> _map(dynamic j) => Map<String, dynamic>.from(j as Map);

final academicProvider = FutureProvider.autoDispose<AcademicProfile>((ref) async {
  ref.watch(uidProvider);
  return AcademicProfile.fromJson(_map(await ref.watch(apiProvider).get('/students/me/academic')));
});

/// (subject slug, lesson name for the suggestions)
final curriculumProvider = FutureProvider.autoDispose.family<CurriculumTree, (String, String)>((ref, k) async {
  return CurriculumTree.fromJson(
      _map(await ref.watch(apiProvider).get('/curriculum/${k.$1}', query: {if (k.$2.isNotEmpty) 'text': k.$2})));
});

final accessProvider = FutureProvider.autoDispose<AccessInfo>((ref) async {
  ref.watch(uidProvider);
  return AccessInfo.fromJson(_map(await ref.watch(apiProvider).get('/me/access')));
});

class AcademicActions {
  final Ref ref;
  AcademicActions(this.ref);

  Future<CurriculumTopic> addTopic(String subject, String name) async {
    final j = _map(await ref.read(apiProvider).post('/curriculum/$subject/topics', body: {'name': name}));
    return CurriculumTopic('${j['id']}', '${j['name']}');
  }

  Future<String> createCode(String role, List<String> scopes) async {
    final j = _map(await ref.read(apiProvider).post('/me/access/code', body: {'role': role, 'scopes': scopes}));
    return '${j['code']}';
  }

  Future<void> stop(String uid) async {
    await ref.read(apiProvider).delete('/me/access/$uid');
    ref.invalidate(accessProvider);
  }
}

final academicActionsProvider = Provider<AcademicActions>(AcademicActions.new);
