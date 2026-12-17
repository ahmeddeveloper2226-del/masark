// The community with questions and teachers' words, the rankings, badges, inbox and the student's own report, at a small
// phone size in both languages (an overflow fails). Set SHOTS=<folder> to also save pictures.
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/api/api_client.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/data/models/classes.dart';
import 'package:masark/data/models/family.dart';
import 'package:masark/data/models/models.dart';
import 'package:masark/data/models/social.dart';
import 'package:masark/features/community/badges_screen.dart';
import 'package:masark/features/community/community_screen.dart';
import 'package:masark/features/community/new_post_screen.dart';
import 'package:masark/features/community/post_detail_screen.dart';
import 'package:masark/features/inbox/inbox_screen.dart';
import 'package:masark/features/reports/my_report_screen.dart';
import 'package:masark/state/class_providers.dart';
import 'package:masark/state/family_providers.dart';
import 'package:masark/state/providers.dart';
import 'package:masark/state/social_providers.dart';
import 'package:shared_preferences/shared_preferences.dart';

final _at = DateTime.now().subtract(const Duration(hours: 3));
final _posts = [
  CommunityPost(id: 'a', subjectSlug: 'physics', subjectName: 'الفيزياء', lesson: 'قانون أوم والمقاومة', kind: 'summary', text: 'الجهد = التيار × المقاومة، والمقاومة بتزيد مع طول السلك.',
      author: const PostAuthor(uid: 'x', name: 'منى ع.', tier: 'star'), createdAt: _at, helpfulCount: 7, commentCount: 2, votesThisWeek: 3, topicId: 'physics.electricity.ohms_law',
      topicName: 'قانون أوم والمقاومة الكهربية', pickedBy: 'أستاذ سمير عادل', correctedBy: 'أستاذ سمير عادل', correction: 'الوحدة أوم مش فولت.', edited: true),
  CommunityPost(id: 'b', subjectSlug: 'physics', subjectName: 'Physics', lesson: 'Why does the current split in parallel?', kind: 'question', text: 'I do not understand the second step.',
      author: const PostAuthor(uid: 'me', name: 'Omar H.', isMe: true), isMine: true, createdAt: _at, commentCount: 2, topicId: 't', topicName: 'Circuits'),
  CommunityPost(id: 'c', subjectSlug: 'math', subjectName: 'Math', lesson: 'Derivatives', kind: 'note', text: 'x', author: const PostAuthor(uid: 'me', name: 'Omar'), isMine: true, hidden: true, hiddenWhy: 'reports', createdAt: _at),
];
final _comments = [
  PostComment(id: '1', text: 'لأن الجهد ثابت على كل فرع.', authorName: 'منى ع.', authorUid: 'x', isAnswer: true, createdAt: _at),
  PostComment(id: '2', text: 'Also look at page 3.', authorName: 'Adam N.', authorUid: 'y', createdAt: _at),
];
const _points = PointsSummary(total: 420, weekPoints: 61, rankInGrade: 4, gradeCount: 30, studyDays: 3, tier: Tier(key: 'achiever', index: 2, min: 300, nextMin: 700, progress: .3), badges: [
  PointBadge('fixer', level: 2, count: 6, next: 15), PointBadge('climber', count: 0, next: 1), PointBadge('steady', level: 1, count: 2, next: 4), PointBadge('proof', count: 1, next: 3),
  PointBadge('helper', level: 3, count: 120), PointBadge('answerer', count: 0, next: 1), PointBadge('recommended', level: 1, count: 1, next: 5), PointBadge('champion', count: 0, next: 1)]);
final _inbox = Inbox(unseen: 1, items: [
  InboxItem(id: '1', group: 'community', title: 'منى ع. رد على سؤالك', body: 'لأن الجهد ثابت على كل فرع.', route: '/community/b', seen: false, at: _at),
  InboxItem(id: '2', group: 'results', title: 'Your week\'s report is ready', body: 'lectures finished: 5, average 72%', route: '/report', at: _at),
]);
const _report = FamilyReport(start: '2026-12-12', end: '2026-12-18', running: true, days: 4, lectures: 5, sessions: 1, average: .72, before: .6, advice: ['فيزياء طلعت من 60% لـ72%. كمل كده!'],
    mistakes: [('calculation', 4), ('concept', 1)], hardest: [LostQuestion('v(t) = 3t^2 - 4t. Find ∫_2^6 v(t) dt.', 'Physics', topic: 'Motion', lost: 3, outOf: 5)],
    history: [WeekAverage('2026-11-28', .5), WeekAverage('2026-12-05', .6), WeekAverage('2026-12-12', .72)], subjects: [ReportSubject('فيزياء', .72, .6)], results: []);

class _Feed extends FeedNotifier {
  _Feed(super.ref);
  @override
  Future<void> reload() async => state = FeedState(posts: _posts, loading: false);
}

class _Fake extends SocialActions {
  _Fake(super.ref);
  final List<String> did = [];
  @override
  Future<CommunityPost> getPost(String id) async => _posts.firstWhere((p) => p.id == id);
  @override
  Future<List<PostComment>> chooseAnswer(String id, String cid) async {
    did.add('answer $cid');
    return _comments;
  }
  @override
  Future<bool> report(String id, String reason) async {
    did.add('report $reason');
    return false;
  }
  @override
  Future<void> inboxSeen() async => did.add('seen');
}

late _Fake _fake;
final _asked = <BoardKey>[];
final _shot = GlobalKey();

Future<void> _show(WidgetTester tester, String lang, Widget page, {double height = 1700, int section = 0}) async {
  tester.view.physicalSize = Size(360, height);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  SharedPreferences.setMockInitialValues({});
  final prefs = await SharedPreferences.getInstance();
  await tester.pumpWidget(ProviderScope(
    key: UniqueKey(),
    overrides: [
      sharedPrefsProvider.overrideWithValue(prefs),
      apiProvider.overrideWithValue(ApiClient()),
      uidProvider.overrideWithValue('u'),
      stringsProvider.overrideWithValue(S(lang)),
      socialProvider.overrideWith((ref) => _fake = _Fake(ref)),
      communitySectionProvider.overrideWith((ref) => section),
      feedProvider.overrideWith((ref) => _Feed(ref)),
      communitySubjectsProvider.overrideWith((ref) async => const [CommunitySubject(slug: 'physics', name: 'الفيزياء'), CommunitySubject(slug: 'math', name: 'Math')]),
      subjectsProvider.overrideWith((ref) async => const <Subject>[]),
      spacesProvider.overrideWith((ref, s) async => const [TopicSpace(id: 't', name: 'قانون أوم والمقاومة', posts: 4), TopicSpace(id: 'u', name: 'Circuits', posts: 1)]),
      postCommentsProvider.overrideWith((ref, id) async => id == 'c' ? const <PostComment>[] : _comments),
      pointsProvider.overrideWith((ref) async => _points),
      contributionsProvider.overrideWith((ref) async => const Contributions(posts: 4, helpful: 12, answers: 3, picked: 1)),
      myClassesProvider.overrideWith((ref) async => const MyClasses(classes: [ClassInfo(id: 'k', name: 'مجموعة السبت', subjectName: 'Physics')], work: [], sessions: [])),
      inboxProvider.overrideWith((ref) async => _inbox),
      myReportProvider.overrideWith((ref, k) async => _report),
      leaderboardProvider.overrideWith((ref, k) async {
        _asked.add(k);
        return Leaderboard(count: 5, entries: [for (int i = 1; i <= 5; i++) LeaderEntry(rank: i, uid: 'u$i', name: 'طالب $i', score: 120.0 - i * 10, isMe: i == 4)]);
      }),
    ],
    child: MaterialApp(
      debugShowCheckedModeBanner: false,
      home: Directionality(
        textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr,
        child: RepaintBoundary(key: _shot, child: KeyedSubtree(key: UniqueKey(), child: Scaffold(body: page))),
      ),
    ),
  ));
  for (int i = 0; i < 12; i++) {
    await tester.pump(const Duration(milliseconds: 150));
  }
}

Future<void> _save(WidgetTester tester, String name) async {
  final dir = Platform.environment['SHOTS'];
  if (dir == null) return;
  await tester.runAsync(() async {
    final image = await (_shot.currentContext!.findRenderObject()! as RenderRepaintBoundary).toImage(pixelRatio: 1.5);
    final png = await image.toByteData(format: ui.ImageByteFormat.png);
    File('$dir/$name.png').writeAsBytesSync(png!.buffer.asUint8List());
  });
}

void main() {
  setUpAll(() async {
    if (Platform.environment['SHOTS'] == null) return;
    for (final (family, files) in [
      ('Cairo', ['C:/Windows/Fonts/segoeui.ttf', 'C:/Windows/Fonts/segoeuib.ttf']),
      ('MaterialIcons', ['E:/flutter_windows_3.44.4-stable/flutter/bin/cache/artifacts/material_fonts/MaterialIcons-Regular.otf']),
    ]) {
      for (final name in family == 'Cairo' ? ['Cairo', 'Cairo_regular', 'Cairo_500', 'Cairo_600', 'Cairo_700', 'Cairo_800'] : [family]) {
        final l = FontLoader(name);
        for (final f in files) {
          l.addFont(File(f).readAsBytes().then((b) => ByteData.view(b.buffer)));
        }
        await l.load();
      }
    }
  });

  for (final lang in ['ar', 'en']) {
    testWidgets('every new screen fits a small phone ($lang)', (tester) async {
      final s = S(lang);
      await _show(tester, lang, const CommunityScreen(), height: 1900);
      expect(find.text(s('com.picked_by', {'name': 'أستاذ سمير عادل'})), findsOneWidget);
      expect(find.text(s('com.hidden_reports')), findsOneWidget);
      await _save(tester, 'p4_feed_$lang');
      await tester.tap(find.byTooltip(s('com.filter')));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text(s('com.topics_pick')), findsOneWidget);
      await _save(tester, 'p4_filter_$lang');
      await _show(tester, lang, const CommunityScreen(), section: 2);
      await _save(tester, 'p4_board_$lang');
      await _show(tester, lang, PostDetailScreen(post: _posts[1]), height: 1000);
      expect(find.text(s('com.best_answer')), findsOneWidget);
      await _save(tester, 'p4_question_$lang');
      await _show(tester, lang, const NewPostScreen(), height: 1100);
      await _save(tester, 'p4_new_$lang');
      await _show(tester, lang, const BadgesScreen());
      await _save(tester, 'p4_badges_$lang');
      await _show(tester, lang, const InboxScreen(), height: 700);
      expect(_fake.did, ['seen']);
      await _save(tester, 'p4_inbox_$lang');
      await _show(tester, lang, const MyReportScreen());
      expect(find.text(s('rep.questions')), findsOneWidget);
      await _save(tester, 'p4_report_$lang');
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('each ranking asks the server for its own', (tester) async {
    _asked.clear();
    await _show(tester, 'en', const CommunityScreen(), section: 2);
    expect(_asked.last, (scope: 'grade', period: 'week', by: 'all', subject: null, classId: null));
    for (final label in ['This month', 'Most improved', 'مجموعة السبت']) {
      await tester.tap(find.text(label));
      await tester.pump(const Duration(milliseconds: 400));
    }
    expect(_asked.last, (scope: 'class', period: 'month', by: 'progress', subject: null, classId: 'k'));
  });

  testWidgets('the asker chooses the answer; reporting asks why', (tester) async {
    await _show(tester, 'en', PostDetailScreen(post: _posts[1]), height: 1000);
    await tester.tap(find.text('This one solved it'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(_fake.did, ['answer 2']);
    await _show(tester, 'en', PostDetailScreen(post: _posts[0]), height: 1200);
    expect(find.text('This one solved it'), findsNothing); // not a question of mine
    await tester.tap(find.byIcon(Icons.more_vert_rounded));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Report'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Something in it is wrong'));
    await tester.pumpAndSettle();
    expect(_fake.did, ['report wrong']);
  });

  test('a topic leaves the filter with its subject', () {
    const t = TopicSpace(id: 't', name: 'T');
    const f = FeedFilter(subject: 'physics', topic: t, days: 7);
    expect(f.toQuery(0)['topic'], 't');
    expect(f.copyWith(subject: 'math').topic, isNull);
    expect(f.copyWith(sort: 'top').topic, t);
    expect(f.copyWith(clearSubject: true).toQuery(0), {'days': 7, 'sort': 'new', 'offset': 0});
  });
}
