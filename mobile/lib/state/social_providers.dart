import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/models/social.dart';
import 'providers.dart';

Map<String, dynamic> _map(dynamic j) => Map<String, dynamic>.from(j as Map);
List<Map<String, dynamic>> _list(dynamic j) =>
    (j as List? ?? const []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();

// --------------------------------------------------------------------------- reads
final pointsProvider = FutureProvider<PointsSummary>((ref) async {
  ref.watch(uidProvider);
  return PointsSummary.fromJson(_map(await ref.watch(apiProvider).get('/me/points')));
});

/// One ranking. [scope]: grade | all | class; [period]: week | month | all; [by]: all | progress | community.
typedef BoardKey = ({String scope, String period, String by, String? subject, String? classId});

final leaderboardProvider = FutureProvider.autoDispose.family<Leaderboard, BoardKey>((ref, k) async {
  ref.watch(uidProvider);
  return Leaderboard.fromJson(_map(await ref.watch(apiProvider).get('/leaderboard', query: {
    'scope': k.scope,
    'period': k.period,
    'by': k.by,
    if (k.subject != null) 'subject': k.subject,
    if (k.classId != null) 'class_id': k.classId,
  })));
});

final contributionsProvider = FutureProvider.autoDispose<Contributions>((ref) async {
  ref.watch(uidProvider);
  return Contributions.fromJson(_map(await ref.watch(apiProvider).get('/community/me')));
});

/// The topics of a subject that have posts.
final spacesProvider = FutureProvider.autoDispose.family<List<TopicSpace>, String>((ref, subject) async {
  ref.watch(uidProvider);
  return _list(await ref.watch(apiProvider).get('/community/spaces', query: {'subject': subject})).map(TopicSpace.fromJson).toList();
});

// --------------------------------------------------------------------------- what Masark told me
final inboxProvider = FutureProvider<Inbox>((ref) async {
  ref.watch(uidProvider);
  return Inbox.fromJson(_map(await ref.watch(apiProvider).get('/users/me/inbox')));
});

/// Which groups of notifications may ring this student's phone.
final notifyProvider = FutureProvider.autoDispose<Map<String, bool>>((ref) async {
  ref.watch(uidProvider);
  return _map(await ref.watch(apiProvider).get('/users/me/notify')).map((k, v) => MapEntry(k, v == true));
});

final reviewsDueProvider = FutureProvider<ReviewsToday>((ref) async {
  ref.watch(uidProvider);
  return ReviewsToday.fromJson(await ref.watch(apiProvider).get('/reviews/due'));
});

/// All open weak spots (filtering by subject happens on screen).
final weakSpotsProvider = FutureProvider<WeakSpots>((ref) async {
  ref.watch(uidProvider);
  return WeakSpots.fromJson(_map(await ref.watch(apiProvider).get('/weak-spots')));
});

final catchUpProvider = FutureProvider<CatchUp>((ref) async {
  ref.watch(uidProvider);
  return CatchUp.fromJson(_map(await ref.watch(apiProvider).get('/catch-up')));
});

final communitySubjectsProvider = FutureProvider<List<CommunitySubject>>((ref) async {
  ref.watch(uidProvider);
  final j = _map(await ref.watch(apiProvider).get('/community/subjects'));
  return _list(j['subjects']).map(CommunitySubject.fromJson).toList();
});

final bestOfWeekProvider = FutureProvider.autoDispose<BestOfWeek>((ref) async {
  ref.watch(uidProvider);
  return BestOfWeek.fromJson(_map(await ref.watch(apiProvider).get('/community/best')));
});

final postCommentsProvider = FutureProvider.autoDispose.family<List<PostComment>, String>((ref, pid) async {
  return _list(await ref.watch(apiProvider).get('/community/posts/$pid/comments')).map(PostComment.fromJson).toList();
});

// --------------------------------------------------------------------------- the community feed
class FeedFilter {
  final String? subject, kind, query;
  final String sort; // new | top
  final bool mine;
  final TopicSpace? topic; // a topic of [subject]
  final String? files, only; // image | pdf; open (questions nobody solved) | picked (by a teacher)
  final int? days; // no older than
  const FeedFilter(
      {this.subject, this.kind, this.query, this.sort = 'new', this.mine = false, this.topic, this.files, this.only, this.days});

  /// How many of the advanced filters are on.
  int get extra => [topic, files, only, days].where((x) => x != null).length;

  FeedFilter advanced({TopicSpace? topic, String? files, String? only, int? days}) => FeedFilter(
      subject: subject, kind: kind, query: query, sort: sort, mine: mine, topic: topic, files: files, only: only, days: days);

  FeedFilter copyWith({String? subject, bool clearSubject = false, String? kind, bool clearKind = false,
          String? query, String? sort, bool? mine}) =>
      FeedFilter(
        topic: clearSubject || (subject != null && subject != this.subject) ? null : topic, // a topic lives in its subject
        files: files,
        only: only,
        days: days,
        subject: clearSubject ? null : (subject ?? this.subject),
        kind: clearKind ? null : (kind ?? this.kind),
        query: query ?? this.query,
        sort: sort ?? this.sort,
        mine: mine ?? this.mine,
      );
  Map<String, dynamic> toQuery(int offset) => {
        if (subject != null) 'subject': subject,
        if (topic != null) 'topic': topic!.id,
        if (files != null) 'files': files,
        if (only != null) 'only': only,
        if (days != null) 'days': days,
        if (kind != null) 'kind': kind,
        if ((query ?? '').trim().isNotEmpty) 'q': query!.trim(),
        'sort': sort,
        if (mine) 'mine': true,
        'offset': offset,
      };
}

class FeedState {
  final List<CommunityPost> posts;
  final int? nextOffset;
  final bool loading, loadingMore;
  final Object? error;
  const FeedState({this.posts = const [], this.nextOffset, this.loading = true, this.loadingMore = false, this.error});
  FeedState copyWith({List<CommunityPost>? posts, int? nextOffset, bool clearNext = false, bool? loading,
          bool? loadingMore, Object? error, bool clearError = false}) =>
      FeedState(
        posts: posts ?? this.posts,
        nextOffset: clearNext ? null : (nextOffset ?? this.nextOffset),
        loading: loading ?? this.loading,
        loadingMore: loadingMore ?? this.loadingMore,
        error: clearError ? null : (error ?? this.error),
      );
}

final feedFilterProvider = StateProvider<FeedFilter>((ref) => const FeedFilter());

class FeedNotifier extends StateNotifier<FeedState> {
  final Ref ref;
  FeedNotifier(this.ref) : super(const FeedState()) {
    reload();
  }

  FeedFilter get _filter => ref.read(feedFilterProvider);

  Future<void> reload() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final page = FeedPage.fromJson(_map(await ref.read(apiProvider).get('/community/posts', query: _filter.toQuery(0))));
      if (!mounted) return;
      state = FeedState(posts: page.posts, nextOffset: page.nextOffset, loading: false);
    } catch (e) {
      if (mounted) state = state.copyWith(loading: false, error: e);
    }
  }

  Future<void> loadMore() async {
    final next = state.nextOffset;
    if (next == null || state.loadingMore || state.loading) return;
    state = state.copyWith(loadingMore: true);
    try {
      final page =
          FeedPage.fromJson(_map(await ref.read(apiProvider).get('/community/posts', query: _filter.toQuery(next))));
      if (!mounted) return;
      state = state.copyWith(
          posts: [...state.posts, ...page.posts], nextOffset: page.nextOffset, clearNext: page.nextOffset == null,
          loadingMore: false);
    } catch (_) {
      if (mounted) state = state.copyWith(loadingMore: false);
    }
  }

  void replace(CommunityPost p) {
    state = state.copyWith(posts: [for (final x in state.posts) x.id == p.id ? p : x]);
  }

  void remove(String id) => state = state.copyWith(posts: state.posts.where((p) => p.id != id).toList());
  void prepend(CommunityPost p) => state = state.copyWith(posts: [p, ...state.posts]);
}

final feedProvider = StateNotifierProvider.autoDispose<FeedNotifier, FeedState>((ref) {
  ref.watch(uidProvider);
  ref.watch(feedFilterProvider); // a new filter = a fresh feed
  return FeedNotifier(ref);
});

// --------------------------------------------------------------------------- actions
class SocialActions {
  final Ref ref;
  SocialActions(this.ref);
  get _api => ref.read(apiProvider);

  void refreshLearning() {
    ref.invalidate(pointsProvider);
    ref.invalidate(reviewsDueProvider);
    ref.invalidate(weakSpotsProvider);
    ref.invalidate(catchUpProvider);
  }

  // spaced review
  String _lec(String e, String l) => '/subjects/$e/lectures/$l';

  Future<(String, List<String>)> reviewQuestions(String e, String l) async {
    final j = _map(await _api.post('${_lec(e, l)}/review/questions', body: <String, dynamic>{}));
    return ((j['mode'] as String?) ?? 'self', (j['questions'] as List? ?? const []).map((q) => '$q').toList());
  }

  Future<GradeResult> reviewGrade(String e, String l, String question, String answer) async =>
      GradeResult.fromJson(
          _map(await _api.post('${_lec(e, l)}/review/grade', body: {'question': question, 'answer': answer})));

  Future<ReviewResult> reviewComplete(String e, String l, double score, {bool selfRated = false}) async {
    final r = ReviewResult.fromJson(_map(await _api.post('${_lec(e, l)}/review/complete', body: {'score': score, 'self_rated': selfRated})));
    refreshLearning();
    return r;
  }

  // weak spots
  Future<WeakAnswer> weakAnswer(String id, String answer) async {
    final r = WeakAnswer.fromJson(_map(await _api.post('/weak-spots/$id/answer', body: {'answer': answer})));
    if (r.resolved) refreshLearning();
    return r;
  }

  Future<void> weakDismiss(String id) async {
    await _api.delete('/weak-spots/$id');
    ref.invalidate(weakSpotsProvider);
  }

  // catch-up
  Future<void> buildCatchUp(int days) async {
    await _api.post('/catch-up', body: {'days': days});
    ref.invalidate(catchUpProvider);
  }

  Future<void> cancelCatchUp() async {
    await _api.delete('/catch-up');
    ref.invalidate(catchUpProvider);
  }

  // leaderboard
  Future<void> setLeaderboardHidden(bool hidden) async {
    await _api.patch('/me/leaderboard', body: {'hidden': hidden});
    ref.invalidate(pointsProvider);
    ref.invalidate(leaderboardProvider);
  }

  // community
  Future<Attachment> upload(String filePath, String fileName, {void Function(double)? onProgress}) async =>
      Attachment.fromJson(_map(await _api.upload('/community/files', filePath, fileName, onProgress: onProgress)));

  Future<CommunityPost> createPost({
    required String subjectSlug,
    required String lesson,
    required String kind,
    required String text,
    required List<String> attachmentIds,
    String? topicId,
  }) async {
    final p = CommunityPost.fromJson(_map(await _api.post('/community/posts', body: {
      'subject_slug': subjectSlug,
      'lesson': lesson,
      'kind': kind,
      'text': text,
      'attachment_ids': attachmentIds,
      if (topicId != null) 'topic_id': topicId,
    })));
    ref.invalidate(pointsProvider);
    ref.invalidate(spacesProvider);
    return p;
  }

  Future<CommunityPost> editPost(String id, {required String lesson, required String text, String? topicId}) async {
    final p = CommunityPost.fromJson(
        _map(await _api.patch('/community/posts/$id', body: {'lesson': lesson, 'text': text, 'topic_id': topicId})));
    ref.invalidate(spacesProvider);
    return p;
  }

  /// The asker says which answer solved it (the same one again takes it back).
  Future<List<PostComment>> chooseAnswer(String id, String commentId) async {
    final list = _list(await _api.post('/community/posts/$id/comments/$commentId/answer', body: <String, dynamic>{}))
        .map(PostComment.fromJson)
        .toList();
    ref.invalidate(postCommentsProvider(id));
    return list;
  }

  Future<void> reportComment(String id, String commentId, String reason) async {
    await _api.post('/community/posts/$id/comments/$commentId/report', body: {'reason': reason});
  }

  Future<void> inboxSeen() async {
    await _api.post('/users/me/inbox/seen', body: <String, dynamic>{});
    ref.invalidate(inboxProvider);
  }

  Future<void> setNotify(String group, bool on) async {
    await _api.put('/users/me/notify', body: {group: on});
    ref.invalidate(notifyProvider);
  }

  Future<CommunityPost> getPost(String id) async => CommunityPost.fromJson(_map(await _api.get('/community/posts/$id')));

  Future<void> deletePost(String id) async {
    await _api.delete('/community/posts/$id');
    ref.invalidate(pointsProvider);
    ref.invalidate(bestOfWeekProvider);
  }

  Future<(bool, int)> toggleHelpful(String id) async {
    final j = _map(await _api.post('/community/posts/$id/helpful', body: <String, dynamic>{}));
    return ((j['i_found_helpful'] as bool?) ?? false, (j['helpful_count'] as num?)?.toInt() ?? 0);
  }

  Future<(bool, int)> vote(String id) async {
    final j = _map(await _api.post('/community/posts/$id/vote', body: <String, dynamic>{}));
    ref.invalidate(bestOfWeekProvider);
    return ((j['i_voted'] as bool?) ?? false, (j['votes_this_week'] as num?)?.toInt() ?? 0);
  }

  Future<bool> report(String id, String reason) async {
    final j = _map(await _api.post('/community/posts/$id/report', body: {'reason': reason}));
    return (j['hidden'] as bool?) ?? false;
  }

  Future<List<PostComment>> addComment(String id, String text) async {
    final list = _list(await _api.post('/community/posts/$id/comments', body: {'text': text}))
        .map(PostComment.fromJson)
        .toList();
    ref.invalidate(postCommentsProvider(id));
    return list;
  }

  /// Hide everything from (and to) this student.
  Future<void> block(String otherUid) async {
    await _api.post('/community/users/$otherUid/block', body: <String, dynamic>{});
    ref.invalidate(bestOfWeekProvider);
    await ref.read(feedProvider.notifier).reload();
  }

  Future<void> deleteComment(String id, String cid) async {
    await _api.delete('/community/posts/$id/comments/$cid');
    ref.invalidate(postCommentsProvider(id));
  }
}

final socialProvider = Provider<SocialActions>((ref) => SocialActions(ref));
