import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/models/study_help.dart';
import 'academic_providers.dart';
import 'providers.dart';
import 'social_providers.dart';

Map<String, dynamic> _map(dynamic j) => Map<String, dynamic>.from(j as Map);
List<Map<String, dynamic>> _list(dynamic j) =>
    (j as List? ?? const []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();

final homeworkProvider = FutureProvider.autoDispose<Homework>((ref) async {
  ref.watch(uidProvider);
  return Homework.fromJson(_map(await ref.watch(apiProvider).get('/students/me/homework')));
});

final papersProvider = FutureProvider.autoDispose<List<Paper>>((ref) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/students/me/papers')).map(Paper.fromJson).toList();
});

/// The partners that are switched on; empty = nothing is shown.
final partnersProvider = FutureProvider.autoDispose<List<PartnerLink>>((ref) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/connections')).map(PartnerLink.fromJson).toList();
});

/// (paper id, page)
final paperPhotoProvider = FutureProvider.autoDispose.family<Uint8List, (String, int)>(
    (ref, k) => ref.watch(apiProvider).bytes('/students/me/papers/${k.$1}/photos/${k.$2}'));

final trainingProvider = FutureProvider.autoDispose<TrainingAgenda>((ref) async {
  ref.watch(uidProvider);
  return TrainingAgenda.fromJson(_map(await ref.watch(apiProvider).get('/training')));
});

/// Exams in the next two weeks, the nearest first.
final examModeProvider = FutureProvider.autoDispose<List<ExamSubject>>((ref) async {
  ref.watch(subjectsProvider); // the exam date is set on the subject
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/exam-mode')).map(ExamSubject.fromJson).toList();
});

final timelineProvider = FutureProvider.autoDispose<List<TimelineEvent>>((ref) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/students/me/timeline', query: {'limit': 80}))
      .map(TimelineEvent.fromJson)
      .toList();
});

/// Weak topics found since this week's plan was made.
final planChangesProvider = FutureProvider.autoDispose<int>((ref) async {
  final plan = await ref.watch(planProvider.future);
  if (plan == null) return 0;
  final n = _map(await ref.watch(apiProvider).get('/study-plan/changes'))['new_weaknesses'];
  return n is num ? n.toInt() : 0;
});

class StudyHelpActions {
  final Ref ref;
  StudyHelpActions(this.ref);

  /// Results changed: everything built from the academic record reloads.
  void _results() {
    ref.invalidate(academicProvider);
    ref.invalidate(trainingProvider);
    ref.invalidate(examModeProvider);
    ref.invalidate(weakSpotsProvider);
    ref.invalidate(timelineProvider);
    ref.invalidate(planChangesProvider);
  }

  Future<String> partnerCode(String partner) async =>
      '${_map(await ref.read(apiProvider).post('/connections/$partner/code', body: <String, dynamic>{}))['code']}';

  Future<void> answerInvite(String invite, bool yes) async {
    await ref.read(apiProvider).post('/connections/invites/$invite', body: {'accept': yes});
    ref.invalidate(partnersProvider);
  }

  Future<void> endPartner(String partner, {required bool deleteResults}) async {
    await ref.read(apiProvider).delete('/connections/$partner', query: {'delete_results': deleteResults});
    ref.invalidate(partnersProvider);
    ref.invalidate(papersProvider);
    _results();
  }

  Future<void> setHomework(String enrollmentId, String lectureId, String status) async {
    await ref.read(apiProvider).patch('/subjects/$enrollmentId/lectures/$lectureId', body: {'homework_status': status});
    ref.invalidate(homeworkProvider);
    ref.read(actionsProvider).refreshHome();
  }

  /// A recording -> its text. The server does not keep the recording.
  Future<String> transcribe(String path, {required String language, String hint = ''}) async {
    final j = _map(await ref.read(apiProvider).uploadForm('/speech',
        fields: {'language': language, 'hint': hint}, files: [('file', path, 'answer.m4a')]));
    return '${j['text'] ?? ''}'.trim();
  }

  Future<Paper> addPaper(
      {required List<String> photos,
      required String enrollmentId,
      required String kind,
      String title = '',
      String? lectureId,
      required String at,
      void Function(double)? onProgress}) async {
    final j = await ref.read(apiProvider).uploadForm('/papers',
        fields: {'enrollment_id': enrollmentId, 'kind': kind, 'title': title, 'lecture_id': lectureId ?? '', 'at': at},
        files: [for (int i = 0; i < photos.length; i++) ('photos', photos[i], 'page$i.jpg')],
        onProgress: onProgress);
    ref.invalidate(papersProvider);
    return Paper.fromJson(_map(j));
  }

  Future<Paper> paper(String id) async =>
      Paper.fromJson(_map(await ref.read(apiProvider).get('/students/me/papers/$id')));

  Future<Paper> confirmPaper(String id, String title, List<PaperItem> items) async {
    final j = await ref.read(apiProvider).put('/students/me/papers/$id', body: {
      'title': title,
      'items': [for (final i in items) i.toJson()]
    });
    ref.invalidate(papersProvider);
    ref.invalidate(homeworkProvider);
    _results();
    ref.read(actionsProvider).refreshHome(); // a marked homework is also a finished one
    return Paper.fromJson(_map(j));
  }

  /// null = leave the paper on its own.
  Future<Paper> connectPaper(String id, String? lectureId) async {
    final j = await ref.read(apiProvider).patch('/papers/$id', body: {'lecture_id': lectureId});
    ref.invalidate(papersProvider);
    ref.invalidate(homeworkProvider);
    _results();
    ref.read(actionsProvider).refreshHome(); // the homework's mark moves with it
    return Paper.fromJson(_map(j));
  }

  /// [id]: a marked paper, or "work:<id>" for homework a teacher returned.
  Future<Explanation> explain(String id, String key, String lang) async {
    final path = id.startsWith('work:') ? '/work/${id.substring(5)}' : '/papers/$id';
    return Explanation.fromJson(_map(await ref.read(apiProvider).post('$path/explain', body: {'key': key, 'lang': lang})));
  }

  static String _of(String id) => id.startsWith('work:') ? '/work/${id.substring(5)}' : '/papers/$id';

  Future<SimilarQuestion> similar(String id, String key) async =>
      SimilarQuestion.fromJson(_map(await ref.read(apiProvider).post('${_of(id)}/similar', body: {'key': key})));

  Future<SimilarQuestion> answerSimilar(String id, String text) async {
    final q = SimilarQuestion.fromJson(_map(await ref.read(apiProvider).post('/similar/$id/answer', body: {'answer': text})));
    if (q.done) _results();
    return q;
  }

  Future<TrainingSession> startMock(String enrollmentId) async =>
      TrainingSession.fromJson(_map(await ref.read(apiProvider).post('/exam-mode/$enrollmentId/mock')));

  /// A photo of one question -> (what was read, the first push towards solving it).
  Future<(String, String)> photoQuestion(String path, String subjectSlug) async {
    final j = _map(await ref
        .read(apiProvider)
        .uploadForm('/ai/photo-question', fields: {'subject_slug': subjectSlug}, files: [('photo', path, 'question.jpg')]));
    return ('${j['question'] ?? ''}', '${j['answer'] ?? ''}');
  }

  Future<Paper> retryPaper(String id) async =>
      Paper.fromJson(_map(await ref.read(apiProvider).post('/papers/$id/retry')));

  Future<void> deletePaper(String id) async {
    await ref.read(apiProvider).delete('/papers/$id');
    ref.invalidate(papersProvider);
    _results();
  }

  Future<TrainingSession> startTraining(String topicId, String kind) async {
    final j = await ref.read(apiProvider).post('/training', body: {'topic_id': topicId, 'kind': kind, 'live': true});
    ref.invalidate(trainingProvider);
    return TrainingSession.fromJson(_map(j));
  }

  /// How far a session is that is still being written.
  Future<TrainingSession> session(String id) async => TrainingSession.fromJson(_map(await ref.read(apiProvider).get('/training/$id')));

  /// The same part of the lesson once more, in another and simpler way.
  Future<String> simpler(String id, int part) async =>
      '${_map(await ref.read(apiProvider).post('/training/$id/simpler', body: {'part': part}))['text'] ?? ''}';

  Future<TrainingSession> answer(String id, int index, String text, bool spoken) async {
    final r = TrainingSession.fromJson(_map(await ref
        .read(apiProvider)
        .post('/training/$id/answer', body: {'index': index, 'answer': text, 'spoken': spoken})));
    if (r.done) {
      _results();
      ref.invalidate(planProvider); // its plan task is ticked
      ref.invalidate(pointsProvider);
    }
    return r;
  }
}

final studyHelpProvider = Provider<StudyHelpActions>(StudyHelpActions.new);
