import 'dart:async';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/api/api_client.dart';
import '../core/api/offline_store.dart';
import '../core/l10n/strings.dart';
import '../data/models/models.dart';
import 'class_providers.dart';
import 'social_providers.dart';

// --------------------------------------------------------------------------- basics
final sharedPrefsProvider = Provider<SharedPreferences>((ref) => throw UnimplementedError('overridden in main'));
final apiProvider = Provider<ApiClient>((ref) => ApiClient(
      offline: OfflineStore(ref.watch(sharedPrefsProvider), () {
        final uid = FirebaseAuth.instance.currentUser?.uid ?? '';
        return uid.isEmpty || !ref.read(parentSideProvider) ? uid : '$uid~staff';
      }),
      parentSide: () => ref.read(parentSideProvider),
    ));

/// Which side of the app this phone shows: the student's, or the parent's. One sign-in can have both; the server keeps
/// them as two separate accounts (X-Masark-Side).
class ParentSideNotifier extends StateNotifier<bool> {
  final SharedPreferences _prefs;
  ParentSideNotifier(this._prefs) : super(_prefs.getBool('parent_side') ?? false);

  Future<void> set(bool parent) async {
    await _prefs.setBool('parent_side', parent);
    state = parent;
  }
}

final parentSideProvider =
    StateNotifierProvider<ParentSideNotifier, bool>((ref) => ParentSideNotifier(ref.watch(sharedPrefsProvider)));

/// Language: 'ar' | 'en'. Saved on the phone; also sent to the backend (push texts follow it).
class LocaleNotifier extends StateNotifier<String> {
  final SharedPreferences _prefs;
  LocaleNotifier(this._prefs) : super(_prefs.getString('lang') ?? 'ar');

  Future<void> set(String lang) async {
    state = lang;
    await _prefs.setString('lang', lang);
  }
}

final localeProvider =
    StateNotifierProvider<LocaleNotifier, String>((ref) => LocaleNotifier(ref.watch(sharedPrefsProvider)));
final stringsProvider = Provider<S>((ref) => S(ref.watch(localeProvider)));

class ThemeModeNotifier extends StateNotifier<ThemeMode> {
  final SharedPreferences _prefs;
  ThemeModeNotifier(this._prefs) : super(_read(_prefs.getString('theme')));

  static ThemeMode _read(String? v) =>
      v == 'light' ? ThemeMode.light : (v == 'dark' ? ThemeMode.dark : ThemeMode.system);

  Future<void> set(ThemeMode mode) async {
    state = mode;
    await _prefs.setString('theme', mode == ThemeMode.light ? 'light' : (mode == ThemeMode.dark ? 'dark' : 'system'));
  }
}

final themeModeProvider =
    StateNotifierProvider<ThemeModeNotifier, ThemeMode>((ref) => ThemeModeNotifier(ref.watch(sharedPrefsProvider)));

/// A push notification asked to open a tab (0 home, 1 subjects, 2 plan, 3 coach, 4 profile).
final tabRequestProvider = StateProvider<int?>((ref) => null);

/// A screen asked the coach tab to open the Q&A chat of this subject slug.
final coachSubjectRequestProvider = StateProvider<String?>((ref) => null);

// --------------------------------------------------------------------------- auth + session
final authStateProvider = StreamProvider<User?>((ref) => FirebaseAuth.instance.idTokenChanges());
/// The open account: everything loaded belongs to it and reloads when it changes.
final uidProvider = Provider<String?>((ref) {
  final uid = ref.watch(authStateProvider).valueOrNull?.uid;
  return uid != null && ref.watch(parentSideProvider) ? '$uid~staff' : uid;
});

/// GET /app/config: never blocks the app. Offline or failing -> permissive defaults.
final remoteConfigProvider = FutureProvider<RemoteConfig>((ref) async {
  try {
    final j = await ref.watch(apiProvider).get('/app/config').timeout(const Duration(seconds: 6));
    return RemoteConfig.fromJson(Map<String, dynamic>.from(j as Map));
  } catch (_) {
    return const RemoteConfig();
  }
});

/// POST /auth/session right after sign-in (creates the profile stub on the first login).
final sessionProvider = FutureProvider.autoDispose<SessionInfo>((ref) async {
  final uid = ref.watch(uidProvider);
  if (uid == null) throw const ApiException('signed out');
  final j = await ref.watch(apiProvider).post('/auth/session');
  return SessionInfo.fromJson(Map<String, dynamic>.from(j as Map));
});

// --------------------------------------------------------------------------- data
Map<String, dynamic> _map(dynamic j) => Map<String, dynamic>.from(j as Map);
List<Map<String, dynamic>> _list(dynamic j) =>
    (j as List).map((e) => Map<String, dynamic>.from(e as Map)).toList();

final profileProvider = FutureProvider<Profile>((ref) async {
  ref.watch(uidProvider);
  return Profile.fromJson(_map(await ref.watch(apiProvider).get('/users/me')));
});

final todayProvider = FutureProvider<TodayData>((ref) async {
  ref.watch(uidProvider);
  return TodayData.fromJson(_map(await ref.watch(apiProvider).get('/home/today')));
});

final progressProvider = FutureProvider<Progress>((ref) async {
  ref.watch(uidProvider);
  return Progress.fromJson(_map(await ref.watch(apiProvider).get('/home/progress')));
});

final pendingSlotsProvider = FutureProvider<List<PendingSlot>>((ref) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/slots/pending')).map(PendingSlot.fromJson).toList();
});

final subjectsProvider = FutureProvider<List<Subject>>((ref) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/subjects')).map(Subject.fromJson).toList();
});

final catalogProvider = FutureProvider<List<CatalogSubject>>((ref) async {
  return _list(await ref.watch(apiProvider).get('/subjects/catalog')).map(CatalogSubject.fromJson).toList();
});

final subjectLecturesProvider = FutureProvider.family<List<Lecture>, String>((ref, enrollmentId) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/subjects/$enrollmentId/lectures')).map(Lecture.fromJson).toList();
});

/// This week's plan, or null when it was not built yet.
final planProvider = FutureProvider<StudyPlan?>((ref) async {
  ref.watch(uidProvider);
  final j = await ref.watch(apiProvider).get('/study-plan/current');
  if (j == null || j is! Map) return null;
  return StudyPlan.fromJson(Map<String, dynamic>.from(j));
});

final calendarProvider = FutureProvider<List<CalendarMonth>>((ref) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/home/calendar')).map(CalendarMonth.fromJson).toList();
});

final coachHistoryProvider = FutureProvider.autoDispose<ChatHistory>((ref) async {
  ref.watch(uidProvider);
  return ChatHistory.fromJson(_map(await ref.watch(apiProvider).get('/ai/procrastination')));
});

final subjectChatProvider = FutureProvider.autoDispose.family<ChatHistory, String>((ref, slug) async {
  ref.watch(uidProvider);
  return ChatHistory.fromJson(_map(await ref.watch(apiProvider).get('/ai/subject-qa/${Uri.encodeComponent(slug)}')));
});

// --------------------------------------------------------------------------- actions
/// Every change the student makes. Each one refreshes the lists that depend on it.
class AppActions {
  final Ref ref;
  AppActions(this.ref);
  ApiClient get _api => ref.read(apiProvider);

  /// Every list that shows lecture state. Any tick (home, plan, subject page, the
  /// understanding test) changes all of them, so they are always refreshed together.
  void refreshHome() {
    ref.invalidate(subjectLecturesProvider); // the whole family: every subject page
    ref.invalidate(todayProvider);
    ref.invalidate(progressProvider);
    ref.invalidate(pendingSlotsProvider);
    ref.invalidate(subjectsProvider);
    ref.invalidate(calendarProvider);
    ref.invalidate(planProvider); // ticking a lecture also ticks its plan task (and vice versa)
    // finishing a lecture earns points, schedules its spaced review and moves the catch-up plan
    ref.invalidate(pointsProvider);
    ref.invalidate(reviewsDueProvider);
    ref.invalidate(catchUpProvider);
    ref.invalidate(weakSpotsProvider);
    ref.invalidate(myClassesProvider); // what teachers gave
    ref.invalidate(inboxProvider);
  }

  Future<void> completeTask(TodayTask t) async {
    await _api.patch('/subjects/${t.enrollmentId}/lectures/${t.lectureId}',
        body: {t.isWatch ? 'watch_done' : 'homework_done': true});
    ref.invalidate(subjectLecturesProvider(t.enrollmentId));
    refreshHome();
  }

  Future<void> setLectureFlag(String enrollmentId, String lectureId, {bool? watch, bool? homework}) async {
    await _api.patch('/subjects/$enrollmentId/lectures/$lectureId', body: {
      if (watch != null) 'watch_done': watch,
      if (homework != null) 'homework_done': homework,
    });
    ref.invalidate(subjectLecturesProvider(enrollmentId));
    refreshHome();
  }

  Future<void> addLecture(
    String enrollmentId, {
    required bool offline,
    required String dateIso,
    String? title,
    String? url,
    int? durationMin,
    int? homeworkMin,
  }) async {
    await _api.post('/subjects/$enrollmentId/lectures', body: {
      'type': offline ? 'offline' : 'online',
      'lecture_date': dateIso,
      if (title != null && title.trim().isNotEmpty) 'title': title.trim(),
      if (!offline && url != null && url.trim().isNotEmpty) 'url': url.trim(),
      if (!offline && durationMin != null) 'duration_min': durationMin,
      if (homeworkMin != null) 'homework_min': homeworkMin,
    });
    ref.invalidate(subjectLecturesProvider(enrollmentId));
    refreshHome();
  }

  /// Name the lesson of a lecture (empty = just "Lecture N"). The number always stays.
  Future<void> setLessonName(String enrollmentId, String lectureId, String name) async {
    await _api.patch('/subjects/$enrollmentId/lectures/$lectureId', body: {'title': name.trim()});
    refreshHome();
  }

  Future<void> setLectureTopics(String enrollmentId, String lectureId, List<String> topicIds) async {
    await _api.patch('/subjects/$enrollmentId/lectures/$lectureId', body: {'topic_ids': topicIds});
    ref.invalidate(subjectLecturesProvider(enrollmentId));
  }

  Future<void> deleteLecture(String enrollmentId, String lectureId) async {
    await _api.delete('/subjects/$enrollmentId/lectures/$lectureId');
    ref.invalidate(subjectLecturesProvider(enrollmentId));
    refreshHome();
  }

  Future<void> dismissSlot(PendingSlot s) async {
    await _api.post('/subjects/${s.enrollmentId}/slots/dismiss', body: {'date': s.date, 'type': s.type});
    refreshHome();
  }

  Future<void> addSubject({
    String? slug,
    String? name,
    required List<int> uploadDays,
    required List<int> offlineDays,
    String? examDateIso,
    int existingLectures = 0,
    int finishedLectures = 0,
  }) async {
    await _api.post('/subjects', body: {
      if (slug != null) 'subject_slug': slug,
      if (name != null && name.trim().isNotEmpty) 'subject_name': name.trim(),
      'upload_days': uploadDays,
      'offline_days': offlineDays,
      if (examDateIso != null) 'exam_date': examDateIso,
      // lectures given before the student joined, and how many of them are fully done
      if (existingLectures > 0) 'existing_lectures': existingLectures,
      if (existingLectures > 0) 'finished_lectures': finishedLectures.clamp(0, existingLectures),
    });
    refreshHome();
  }

  Future<void> updateSubject(String id, Map<String, dynamic> body) async {
    await _api.patch('/subjects/$id', body: body);
    refreshHome();
  }

  Future<void> deleteSubject(String id) async {
    await _api.delete('/subjects/$id');
    refreshHome();
  }

  Future<void> completeOnboarding(Map<String, dynamic> body) async {
    await _api.post('/users/me/onboarding', body: body);
  }

  /// Called once onboarding AND the first subjects are saved: the gate then opens the app.
  void finishOnboarding() {
    ref.invalidate(profileProvider);
    refreshHome();
    ref.invalidate(sessionProvider);
  }

  Future<void> updateProfile(Map<String, dynamic> body) async {
    await _api.patch('/users/me', body: body);
    ref.invalidate(profileProvider);
    refreshHome(); // language / timezone change the texts and "today" of every list
  }

  Future<Map<String, dynamic>> testNotification() async =>
      _map(await _api.post('/users/me/test-notification'));

  Future<void> deleteAccount() async {
    await _api.delete('/users/me');
  }

  // ------------------------------------------------------------------ plan
  /// Build (or with [force], rebuild keeping ticked tasks) this week's plan.
  Future<StudyPlan> generatePlan({bool force = false, String? note}) async {
    final j = await _api.post('/study-plan/generate', body: {
      'force': force,
      'training': true, // this version can show training sessions in the plan
      if (note != null && note.trim().isNotEmpty) 'extra_notes': note.trim(),
    });
    final plan = StudyPlan.fromJson(_map(j));
    ref.invalidate(planProvider);
    return plan;
  }

  /// Tick a plan task; the backend also ticks the lecture, so the home lists refresh too.
  Future<void> setPlanTask(String taskId, bool done) async {
    await _api.patch('/study-plan/tasks/$taskId', query: {'is_done': done});
    refreshHome();
  }

  // ------------------------------------------------------------------ AI chats
  Future<ChatMsg> coachSend(String message) async {
    final j = _map(await _api.post('/ai/procrastination', body: {'message': message}));
    return ChatMsg('model', (j['reply'] as String?) ?? '', action: j['action'] as String?);
  }

  Future<void> coachReset() async => _api.delete('/ai/procrastination');

  Future<String> subjectAsk(String slug, String question) async {
    final j = _map(await _api.post('/ai/subject-qa', body: {'subject_slug': slug, 'question': question}));
    return (j['answer'] as String?) ?? '';
  }

  Future<void> subjectChatReset(String slug) async => _api.delete('/ai/subject-qa/${Uri.encodeComponent(slug)}');

  // ------------------------------------------------------------------ lecture tools
  String _lec(String e, String l) => '/subjects/$e/lectures/$l';

  Future<LectureNotes> getNotes(String e, String l) async => LectureNotes.fromJson(_map(await _api.get('${_lec(e, l)}/notes')));

  Future<void> saveNotes(String e, String l, String notes, String rules) async {
    await _api.put('${_lec(e, l)}/notes', body: {'notes': notes, 'rules': rules});
    ref.invalidate(subjectLecturesProvider(e));
    ref.invalidate(reviewsDueProvider); // notes make a finished lecture reviewable
  }

  Future<ExplainState> getExplain(String e, String l) async => ExplainState.fromJson(_map(await _api.get('${_lec(e, l)}/explain')));

  /// One message: an explanation turn, or (while the test runs) the answer to the current question.
  Future<ExplainReply> explainSend(String e, String l, String message) async {
    final r = ExplainReply.fromJson(_map(await _api.post('${_lec(e, l)}/explain', body: {'message': message})));
    if (r.lectureCompleted) {
      refreshHome(); // a passed test marked the lecture done: every tab must show it
    } else {
      ref.invalidate(subjectLecturesProvider(e)); // the dot on the card
    }
    ref.invalidate(reviewsDueProvider); // an explanation makes a finished lecture reviewable
    if (r.quiz != null) {
      ref.invalidate(weakSpotsProvider); // a missed answer becomes a weak spot
      ref.invalidate(pointsProvider); // a finished test earns points
    }
    return r;
  }

  /// "I finished explaining": the AI builds questions from the explanation and asks the first one.
  Future<ExplainReply> explainStartQuiz(String e, String l) async =>
      ExplainReply.fromJson(_map(await _api.post('${_lec(e, l)}/explain/quiz', body: <String, dynamic>{})));

  /// Marks the whole lecture done: watched (online lectures) AND homework.
  Future<void> setLectureDone(String enrollmentId, Lecture lec, bool done) =>
      setLectureFlag(enrollmentId, lec.id, watch: lec.offline ? null : done, homework: done);

  Future<String> explainSummary(String e, String l) async {
    final j = _map(await _api.post('${_lec(e, l)}/explain/summary', body: <String, dynamic>{}));
    return (j['summary'] as String?) ?? '';
  }

  Future<void> explainReset(String e, String l) async {
    await _api.delete('${_lec(e, l)}/explain');
    ref.invalidate(subjectLecturesProvider(e));
  }
}

final actionsProvider = Provider<AppActions>((ref) => AppActions(ref));
