import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/notifications/push_service.dart';
import '../data/models/classes.dart';
import '../data/models/family.dart';
import 'providers.dart';

Map<String, dynamic> _map(dynamic j) => Map<String, dynamic>.from(j as Map);

final familyProvider = FutureProvider.autoDispose<FamilyHome>((ref) async {
  ref.watch(uidProvider);
  return FamilyHome.fromJson(_map(await ref.watch(apiProvider).get('/family')));
});

final childProvider = FutureProvider.autoDispose.family<ChildNow, String>((ref, uid) async {
  ref.watch(uidProvider);
  return ChildNow.fromJson(_map(await ref.watch(apiProvider).get('/family/$uid')));
});

/// (child, week | month, a day in it or '' for now)
final familyReportProvider = FutureProvider.autoDispose.family<FamilyReport, (String, String, String)>((ref, k) async {
  ref.watch(uidProvider);
  return FamilyReport.fromJson(_map(await ref
      .watch(apiProvider)
      .get('/family/${k.$1}/report', query: {'period': k.$2, if (k.$3.isNotEmpty) 'on': k.$3})));
});

/// The student's own report: (week | month, a day in it or '' for now)
final myReportProvider = FutureProvider.autoDispose.family<FamilyReport, (String, String)>((ref, k) async {
  ref.watch(uidProvider);
  return FamilyReport.fromJson(
      _map(await ref.watch(apiProvider).get('/students/me/report', query: {'period': k.$1, if (k.$2.isNotEmpty) 'on': k.$2})));
});

/// What the child's teachers wrote for the parents.
final childTeacherReportsProvider = FutureProvider.autoDispose.family<List<TeacherReport>, String>((ref, uid) async {
  ref.watch(uidProvider);
  return (await ref.watch(apiProvider).get('/students/$uid/reports') as List)
      .map((j) => TeacherReport.fromJson(_map(j)))
      .toList();
});

class FamilyActions {
  final Ref ref;
  FamilyActions(this.ref);

  /// This account becomes a parent's (the student account with the same e-mail is another one).
  Future<void> becomeParent(String name) async {
    await ref.read(apiProvider).post('/me/role', body: {'role': 'parent', 'full_name': name.trim()});
    try {
      await setLanguage(ref.read(localeProvider)); // the alerts are written in it
    } catch (_) {}
    ref.invalidate(sessionProvider);
  }

  Future<void> addChild(String code) async {
    await ref.read(apiProvider).post('/links', body: {'code': code.trim()});
    ref.invalidate(familyProvider);
  }

  Future<void> unfollow(String uid) async {
    await ref.read(apiProvider).delete('/me/access/$uid');
    ref.invalidate(familyProvider);
  }

  Future<void> seen() async => ref.read(apiProvider).post('/family/alerts/seen');

  Future<void> setAlert(String kind, bool on) async {
    await ref.read(apiProvider).put('/family/settings', body: {kind: on});
  }

  /// Names and texts come from the server in this language.
  Future<void> setLanguage(String lang) async {
    await ref.read(apiProvider).patch('/users/me', body: {'language': lang});
    ref.invalidate(familyProvider);
    ref.invalidate(childProvider);
    ref.invalidate(familyReportProvider);
  }

  /// The other side of the app, with the same sign-in. This phone stops getting the pushes of the side it leaves.
  Future<void> switchSide(bool parent) async {
    await PushService.stop(ref.read(apiProvider));
    await ref.read(parentSideProvider.notifier).set(parent);
  }
}

final familyActionsProvider = Provider<FamilyActions>(FamilyActions.new);
