import 'dart:convert';
// Draws the Phase 1 screens at a small phone size in both languages (an overflow fails), and walks
// through checking a paper and a training session.
// Set SHOTS=<folder> to also save pictures of every screen.
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/l10n/string_data.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/data/models/models.dart';
import 'package:masark/data/models/study_help.dart';
import 'package:masark/features/academic/study_help_row.dart';
import 'package:masark/features/academic/timeline_screen.dart';
import 'package:masark/features/homework/homework_screen.dart';
import 'package:masark/features/exam/exam_screen.dart';
import 'package:masark/features/papers/paper_screen.dart';
import 'package:masark/features/papers/papers_screen.dart';
import 'package:masark/features/training/session_screen.dart';
import 'package:masark/features/training/training_screen.dart';
import 'package:masark/state/providers.dart';
import 'package:masark/state/study_help_providers.dart';
import 'package:masark/widgets/chat.dart';
import 'package:masark/widgets/voice_button.dart';

const _topic = TopicRef('physics.motion.forces', 'Forces and Newton\'s laws of motion');
const _items = [
  PaperItem(key: 'q0', number: '1', question: 'عرّف السرعة المتجهة', answer: 'معدل تغير الإزاحة بالنسبة للزمن', marks: 2, maxMarks: 2, topics: [_topic]),
  PaperItem(key: 'q1', number: '2', question: 'A 4 kg body is pushed with 20 N. Find its acceleration.', answer: 'a = F x m = 80',
      marks: 1, maxMarks: 4, note: 'a = F/m', at: 0.4, check: true, feedback: 'You multiplied instead of dividing the force by the mass.', mistake: 'concept', topics: [_topic]),
  PaperItem(key: 'q2', number: '3', question: 'Why do passengers move forward when a car stops?', maxMarks: 3),
];
const _paper = Paper(
    id: 'p', status: 'review', title: 'November exam', subjectSlug: 'physics', subjectName: 'Physics', pages: 2, readTotal: 6, items: _items);

List<TrainingQuestion> _qs(int answered, {bool show = true}) => [
      for (int i = 0; i < 2; i++)
        TrainingQuestion(
            question: 'A net force of 12 N acts on a 3 kg body. What is its acceleration?',
            hint: 'Divide',
            answer: i < answered ? 'my answer' : null,
            verdict: i < answered && show ? 'partial' : null,
            feedback: i < answered && show ? 'Write the unit too.' : null,
            modelAnswer: i < answered && show ? 'a = F/m = **4 m/s²**' : null)
    ];

Paper? _bare; // shown instead of _paper

class _Fake extends StudyHelpActions {
  _Fake(super.ref);
  List<PaperItem>? saved;
  final List<String> answers = [];

  @override
  Future<Paper> paper(String id) async => _bare ?? _paper;
  @override
  Future<Paper> confirmPaper(String id, String title, List<PaperItem> items) async {
    saved = items;
    return Paper(id: 'p', status: 'confirmed', title: title, subjectSlug: 'physics', items: items, marks: 5, maxMarks: 9);
  }

  int tried = 0;
  static const _q = 'A 6 kg body is pushed with 30 N. Find its acceleration.';
  @override
  Future<SimilarQuestion> similar(String id, String key) async => const SimilarQuestion(id: 's', question: _q);
  @override
  Future<SimilarQuestion> answerSimilar(String id, String text) async => ++tried == 1
      ? const SimilarQuestion(id: 's', question: _q, hint: 'أنهي قانون بيربط الـ force بالـ acceleration؟', tries: 1, verdict: 'wrong')
      : text.contains('5')
          ? const SimilarQuestion(id: 's', question: _q, tries: 2, done: true, verdict: 'correct', solution: '`a = 5 m/s²`')
          : const SimilarQuestion(id: 's', question: _q, tries: 2, done: true, verdict: 'wrong', solution: 'نقسم:\n`a = F/m = 30/6 = 5 m/s²`');
  @override
  Future<TrainingSession> startMock(String enrollmentId) async => _session('mock', 0);

  final List<String> explained = [];
  @override
  Future<Explanation> explain(String id, String key, String lang) async {
    explained.add('$key-$lang');
    final ar = lang != 'en';
    return Explanation(
        wrong: ar ? 'إنت كتبت 6 m. السؤال عايز الـ displacement، يعني لازم نعمل integration للـ velocity من 2 لـ 6.' : 'You wrote `6 m`.',
        idea: ar ? 'تخيّل راجل جري 8 متر قدام، وبعدين لف وجري 8 متر ورا. في الآخر فين؟ في نفس مكانه الأول.\n`s = ∫_a^b v(t) dt`\nالـ `a` وقت البداية تحت، والـ `b` وقت النهاية فوق.' : 'The rule:\n`s = ∫₂⁶ v(t) dt`',
        how: [
          ar ? '**إزاي نعمل integration لأي power؟**\n`∫ tⁿ dt = (tⁿ⁺¹)/(n + 1)`\nزود 1 على الـ power، وبعدين اقسم على الـ power الجديد.\n`∫ 8t³ dt`\n`= 8 × (t⁴)/(4)`\n`= 2t⁴`' : '**How?**\n`∫ tⁿ dt = (tⁿ⁺¹)/(n + 1)`',
        ],
        steps: [
          ar ? '`∫ -4t dt = -4 × (t²)/(2) = -2t²`\nالـ power كان 1، زودنا 1 بقى 2، وقسمنا على 2. والـ `-4` على 2 بـ `-2`.' : '`3 × (t³)/(3) = t³`\nThe 3 cancels.',
          ar ? '`s = [16t - 2t²]₂⁶`\nنجمع الحتتين جنب بعض ونكتب الـ limits.' : 'Then `[t³]₂⁶`, find x^2 + 3x now.',
          if (ar) '`س² + ٢س = ٠`\nوبالعربي: `(س + ١)/(٢)` و `جا² س + جتا² س = ١`.',
        ],
        answer: ar ? '`s = 0 m`\nيعني الجسم رجع لمكانه الأول بالظبط.' : '`s = 0 m`',
        remember: ar ? 'معاك velocity؟ Integration الأول.' : 'Integrate first.');
  }

  String? connected;
  @override
  Future<Paper> connectPaper(String id, String? lectureId) async {
    connected = lectureId;
    return const Paper(id: 'p', status: 'review', title: 'November exam', subjectSlug: 'physics', lectureId: 'l1', lectureTitle: 'Lecture 1', items: _items);
  }

  TrainingSession _session(String kind, int n) => TrainingSession(
      id: 's', kind: kind, status: n == 2 ? 'done' : 'open', topicId: 't', topicName: _topic.name, subjectName: 'Physics',
      lesson: kind == 'training' ? '**F = ma**: the net force is the mass times the acceleration.\n- Example: 15 N on 5 kg gives 3 m/s².' : '',
      total: 2, answered: n, score: 0.5, before: 'weak', after: n == 2 ? 'improving' : null,
      recheckOn: n == 2 ? '2030-01-05' : null, points: 6,
      questions: _qs(n, show: kind == 'training' || n == 2));
  String _kind = 'training';

  /// A live session: the first look finds one part, the second everything.
  final List<int> again = [];
  static const _parts = [
    LessonPart(title: 'ليه محتاج الـ integration؟', text: 'بص على عداد العربية. بيقولك ماشي بسرعة قد إيه، بس مش مشيت قد إيه.'),
    LessonPart(title: 'إزاي نجمع الحتت الصغيرة؟', text: 'كل ثانية ليها حتة.\n`1 + 2 + 3 = 6 m`\nأول ثانية 1، والتانية 2، والتالتة 3.', ask: 'لو زودنا ثانية بـ 4 m؟', answer: 'تبقى `10 m` عشان زودنا 4.'),
  ];
  TrainingSession _live(int n) => TrainingSession(
      id: 's', kind: 'training', status: 'open', topicId: 't', topicName: _topic.name, total: 2, parts: _parts.sublist(0, n),
      lessonState: n == 2 ? 'ready' : 'writing', questionsState: n == 2 ? 'ready' : 'writing', questions: n == 2 ? _qs(0, show: true) : const []);
  @override
  Future<TrainingSession> session(String id) async => _live(2);
  @override
  Future<String> simpler(String id, int part) async {
    again.add(part);
    return 'تخيل إنك بتعد خطواتك. خطوة، واتنين، وتلاتة.';
  }

  @override
  Future<TrainingSession> startTraining(String topicId, String kind) async => _liveSession ? _live(1) : _session(_kind = kind, 0);
  @override
  Future<TrainingSession> answer(String id, int index, String text, bool spoken) async {
    answers.add(text);
    return _session(_kind, index + 1);
  }
}

// 2 x 3 pixels: enough to be a photo
final _photo = base64Decode('iVBORw0KGgoAAAANSUhEUgAAAAIAAAADCAIAAAA2iEnWAAAAFUlEQVR4nGM8cekOAwMDEwMDA4ICAC8CAnxuQnsAAAAAAElFTkSuQmCC');
late _Fake _fake;
bool _liveSession = false;
final _shot = GlobalKey();

Future<void> _show(WidgetTester tester, String lang, Widget home) async {
  tester.view.physicalSize = const Size(360, 1500);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  const weak = WorkTopic(id: 't', name: 'Electric circuits and Kirchhoff\'s laws', subjectName: 'Physics', status: 'recurring');
  await tester.pumpWidget(ProviderScope(
    overrides: [
      stringsProvider.overrideWithValue(S(lang)),
      studyHelpProvider.overrideWith((ref) => _fake = _Fake(ref)),
      subjectsProvider.overrideWith((ref) async => const <Subject>[]),
      subjectLecturesProvider.overrideWith((ref, id) async => const [
            Lecture(id: 'l1', enrollmentId: 'e', title: 'Lecture 1', number: 1),
            Lecture(id: 'l2', enrollmentId: 'e', title: 'Lecture 2 · A long lesson name that needs the space', number: 2),
          ]),
      homeworkProvider.overrideWith((ref) async => const Homework(open: [
            HomeworkItem(enrollmentId: 'e', lectureId: 'a', title: 'Lecture 3 · Electric circuits', subjectName: 'Physics', late: true, due: '2026-01-01', status: 'stuck'),
            HomeworkItem(enrollmentId: 'e', lectureId: 'b', title: 'Lecture 4', subjectName: 'Math'),
          ], done: [HomeworkItem(enrollmentId: 'e', lectureId: 'c', title: 'Lecture 1', subjectName: 'Math', status: 'checked', score: 0.82)])),
      papersProvider.overrideWith((ref) async => const [
            Paper(id: '1', status: 'reading', subjectName: 'Physics', at: '2026-12-01'),
            Paper(id: '2', status: 'review', title: 'A very long exam name that has to wrap somewhere', subjectName: 'Physics'),
            Paper(id: '3', status: 'failed', subjectName: 'Math'),
            Paper(id: '4', status: 'confirmed', verified: 'teacher', title: 'October', subjectName: 'Math', marks: 17.5, maxMarks: 20),
          ]),
      trainingProvider.overrideWith((ref) async => const TrainingAgenda(
          rechecks: [
            WorkTopic(id: 'r', name: 'Ohm\'s law', subjectName: 'Physics', status: 'improving', due: '2026-01-01', ready: true),
            WorkTopic(id: 'l', name: 'Quadratics', subjectName: 'Math', status: 'improving', due: '2030-01-01'),
          ],
          weak: [weak],
          recent: [TrainingSession(id: 'x', kind: 'training', status: 'done', topicId: 't', topicName: 'Ohm\'s law', subjectName: 'Physics', score: 0.75)])),
      paperPhotoProvider.overrideWith((ref, k) async => _photo),
      examModeProvider.overrideWith((ref) async => const [
            ExamSubject(enrollmentId: 'e', subjectName: 'Physics', daysLeft: 9, mistakesLeft: 3, mistakesFixed: 4, next: 'mistakes', topics: [weak], mockResults: [0.6, 0.45]),
            ExamSubject(enrollmentId: 'f', subjectName: 'Math', daysLeft: 1, next: 'rest', mistakesFixed: 5, mockOpen: true),
          ]),
      timelineProvider.overrideWith((ref) async => [
            for (final (type, st) in [('topic', 'weak'), ('topic', 'improving'), ('topic', 'resolved'), ('topic', 'recurring'), ('lecture', null)])
              TimelineEvent(type: type, title: 'Electric circuits', subjectName: 'Physics', status: st, at: DateTime(2026, 12, 1)),
            TimelineEvent(type: 'result', kind: 'exam', title: 'November exam', subjectName: 'Physics', score: 0.6, at: DateTime(2026, 11, 30)),
          ]),
    ],
    child: RepaintBoundary(
      key: _shot,
      child: MaterialApp(
        debugShowCheckedModeBanner: false,
        builder: (_, child) =>
            Directionality(textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr, child: child!),
        home: home,
      ),
    ),
  ));
  await _settle(tester);
}

Future<void> _settle(WidgetTester tester) async {
  await tester.pump();
  await tester.pump(const Duration(seconds: 2));
  await tester.pump(const Duration(seconds: 2));
}

final _shots = Platform.environment['SHOTS'];

Future<void> _save(WidgetTester tester, String name) async {
  if (_shots == null) return;
  final box = _shot.currentContext!.findRenderObject()! as RenderRepaintBoundary;
  await tester.runAsync(() async {
    final png = await (await box.toImage(pixelRatio: 1.5)).toByteData(format: ui.ImageByteFormat.png);
    File('$_shots/$name.png').writeAsBytesSync(png!.buffer.asUint8List());
  });
}

Future<void> _tap(WidgetTester tester, Finder f) async {
  // a long page only builds what is near the screen: look up, then down
  for (final step in [...List.filled(4, 600.0), ...List.filled(8, -500.0)]) {
    if (f.evaluate().isNotEmpty) break;
    await tester.drag(find.byType(ListView).first, Offset(0, step));
    await tester.pump(const Duration(milliseconds: 400));
  }
  await tester.ensureVisible(f);
  await tester.pump();
  await tester.tap(f);
  await _settle(tester);
}

/// Real letters and icons for the pictures (the test default draws boxes).
Future<void> _fonts() async {
  final windows = Platform.environment['SystemRoot'], flutter = Platform.environment['FLUTTER_ROOT'];
  Future<void> load(String family, String path) async {
    final bytes = File(path).readAsBytesSync();
    await (FontLoader(family)..addFont(Future.value(ByteData.sublistView(bytes)))).load();
  }

  for (final w in ['regular', '500', '600', '700', '800']) {
    await load('Cairo_$w', '$windows/Fonts/${w == 'regular' || w == '500' ? 'segoeui' : 'segoeuib'}.ttf');
  }
  await load('MaterialIcons', '$flutter/bin/cache/artifacts/material_fonts/MaterialIcons-Regular.otf');
}

void main() {
  setUpAll(() async {
    if (_shots != null) await _fonts();
  });

  test('every text exists in both languages', () {
    expect(kArabic.keys.toSet(), kEnglish.keys.toSet());
  });

  for (final lang in ['ar', 'en']) {
    final s = S(lang);
    testWidgets('lists ($lang)', (tester) async {
      for (final (name, page) in <(String, Widget)>[
        ('homework', const HomeworkScreen()),
        ('papers', const PapersScreen()),
        ('add_paper', const AddPaperScreen()),
        ('training', const TrainingScreen()),
        ('timeline', const TimelineScreen()),
        ('row', const Scaffold(body: StudyHelpRow())),
      ]) {
        await _show(tester, lang, page);
        await _save(tester, '${name}_$lang');
        await tester.pumpWidget(const SizedBox());
      }
    });

    testWidgets('homework status sheet ($lang)', (tester) async {
      await _show(tester, lang, const HomeworkScreen());
      await _tap(tester, find.text(s('hw.st_stuck')).first);
      expect(find.text(s('hw.stuck_hint')), findsOneWidget);
    });

    testWidgets('checking a paper ($lang)', (tester) async {
      await _show(tester, lang, const PaperScreen(paper: _paper));
      expect(find.text(s('mis.concept')), findsOneWidget);
      await _save(tester, 'paper_$lang');
      expect(find.text('3/6'), findsOneWidget); // the total leaves out the question without a mark
      expect(find.text(s('pap.unmarked', {'n': '1'})), findsOneWidget);
      await _tap(tester, find.textContaining('Why do passengers'));
      await _save(tester, 'paper_edit_$lang');
      await tester.enterText(find.byType(TextField).first, '٤'); // more than the maximum of 3
      await _tap(tester, find.text(s('common.done')));
      expect(find.text(s('pap.bad_mark')), findsOneWidget);
      await tester.enterText(find.byType(TextField).first, '٢٫٥');
      await _tap(tester, find.text(s('common.done')));
      await _tap(tester, find.text(s('pap.save')));
      expect(_fake.saved![2].marks, 2.5);
      expect(find.text(s('pap.train')), findsOneWidget);
    });

    testWidgets('a paper that waits for its turn says so ($lang)', (tester) async {
      const p = Paper(id: 'p', status: 'reading', waiting: true, subjectSlug: 'physics');
      _bare = p;
      addTearDown(() => _bare = null);
      await _show(tester, lang, const PaperScreen(paper: p));
      expect(find.text(s('pap.waiting')), findsOneWidget);
      expect(find.text(s('pap.waiting_text')), findsOneWidget);
      await tester.pumpWidget(const SizedBox());
    });

    testWidgets('a mark is optional, or just right / wrong ($lang)', (tester) async {
      await _show(tester, lang, const PaperScreen(paper: _paper));
      await _tap(tester, find.text(s('pap.save')));
      expect(_fake.saved![2].marks, isNull);

      const bare = Paper(id: 'p', status: 'review', subjectSlug: 'physics', items: [
        PaperItem(key: 'q0', number: '1', question: 'First'),
        PaperItem(key: 'q1', number: '2', question: 'Second'),
        PaperItem(key: 'q2', number: '3', question: 'Third'),
      ]);
      _bare = bare;
      addTearDown(() => _bare = null);
      await tester.pumpWidget(const SizedBox());
      await _show(tester, lang, const PaperScreen(paper: bare));
      expect(find.text(s('pap.unmarked_all', {'n': '3'})), findsOneWidget);
      await _save(tester, 'paper_bare_$lang');
      await _tap(tester, find.text(s('pap.right')).first);
      expect(find.text('1/1'), findsNWidgets(2)); // the question and the total
      await _tap(tester, find.text(s('pap.wrong')).first);
      expect(find.text('0/1'), findsOneWidget);
      expect(find.text('1/2'), findsOneWidget);
      await _tap(tester, find.text('3. Third'));
      await tester.enterText(find.byType(TextField).first, '1'); // no maximum typed: out of 1
      await _tap(tester, find.text(s('common.done')));
      await _tap(tester, find.text(s('pap.save')));
      expect([for (final i in _fake.saved!) (i.marks, i.maxMarks)], [(1, 1), (0, 1), (1, 1)]);
    });

    testWidgets('exam and homework tabs ($lang)', (tester) async {
      await _show(tester, lang, const PapersScreen());
      expect(find.text('October'), findsOneWidget);
      expect(find.text(s('pap.add_exam')), findsOneWidget);
      await _tap(tester, find.text(s('pap.tab_homework')));
      expect(find.text('October'), findsNothing);
      expect(find.text(s('pap.none_homework')), findsOneWidget);
      await _tap(tester, find.text(s('pap.add_homework')));
      expect(find.text(s('pap.read')), findsOneWidget);
    });

    testWidgets('connecting a paper to a lecture ($lang)', (tester) async {
      await _show(tester, lang, const PaperScreen(paper: _paper));
      await _tap(tester, find.text(s('pap.connect')));
      expect(find.text(s('pap.not_connected')), findsOneWidget);
      await _tap(tester, find.text('Lecture 1'));
      expect(_fake.connected, 'l1');
      expect(find.text('Lecture 1'), findsOneWidget);
    });

    testWidgets('a detailed explanation and its language ($lang)', (tester) async {
      await _show(tester, lang, const PaperScreen(paper: _paper));
      expect(find.text(s('pap.explain')), findsOneWidget); // only the question that lost marks
      await _tap(tester, find.text(s('pap.explain')));
      expect(_fake.explained, ['q1-ar']);
      expect(find.text(const S('ar')('exp.steps')), findsOneWidget);
      await _save(tester, 'explain_$lang');
      await _tap(tester, find.text('English'));
      expect(_fake.explained.last, 'q1-en'); // stays open, in the other language
      expect(find.text(const S('en')('exp.steps')), findsOneWidget);
    });

    testWidgets('try one like it: a hint, another go, then it is right ($lang)', (tester) async {
      await _show(tester, lang, const PaperScreen(paper: _paper));
      await _tap(tester, find.text(s('pap.explain')));
      await _tap(tester, find.text(s('try.start')));
      await tester.enterText(find.byType(TextField), '180');
      await tester.pump();
      await _tap(tester, find.text(s('rev.check')));
      expect(find.text(s('try.again')), findsOneWidget);
      expect(find.text(s('try.solution')), findsNothing);
      await _save(tester, 'try_$lang');
      await tester.enterText(find.byType(TextField), 'a = 5');
      await tester.pump();
      await _tap(tester, find.text(s('rev.check')));
      expect(find.text(s('try.right')), findsOneWidget);
    });

    testWidgets('exam mode leads from mistakes to a mock exam ($lang)', (tester) async {
      await _show(tester, lang, const ExamScreen());
      expect(find.text(s('ex.mistakes_left', {'n': '3', 'fixed': '4'})), findsOneWidget);
      expect(find.text(s('ex.rest_last')), findsOneWidget);
      await _save(tester, 'exam_$lang');
      await _tap(tester, find.text(s('ex.mock_again')));
      expect(find.text(s('ex.rules')), findsOneWidget);
      expect(find.text(s('tr.hint')), findsNothing);
    });

    testWidgets('a training session ($lang)', (tester) async {
      await _show(tester, lang, const SessionScreen(topicId: 't', topicName: 'Forces', kind: 'training'));
      await _save(tester, 'session_$lang');
      await tester.enterText(find.byType(TextField), 'a = 4');
      await tester.pump();
      await _tap(tester, find.text(s('rev.check')));
      expect(_fake.answers, ['a = 4']);
      await _save(tester, 'session_checked_$lang');
      await _tap(tester, find.text(s('rev.next')));
      await _tap(tester, find.text(s('tr.dont_know')));
      expect(_fake.answers.last, '');
      await _tap(tester, find.text(s('rev.see_result')));
      expect(find.text(s('tr.done')), findsOneWidget);
      await _save(tester, 'session_done_$lang');
    });

    testWidgets('a lesson is read part by part while it is written ($lang)', (tester) async {
      _liveSession = true;
      addTearDown(() => _liveSession = false);
      await _show(tester, lang, const SessionScreen(topicId: 't', topicName: 'Forces', kind: 'training'));
      await _tap(tester, find.text(s('les.got_it')));
      await tester.pump(const Duration(seconds: 5));
      await tester.pump(const Duration(milliseconds: 400));
      expect(find.text(s('les.try')), findsOneWidget);
      await _tap(tester, find.text(s('les.show_answer')));
      await _tap(tester, find.text(s('les.simpler')));
      expect(_fake.again, [1]);
      expect(find.text(s('les.another_way')), findsOneWidget);
      expect(find.text(s('les.simpler')), findsNothing);
      await _save(tester, 'lesson_$lang');
      await _tap(tester, find.text(s('les.to_questions')));
      expect(find.text(s('rev.question', {'i': '1', 'n': '2'})), findsOneWidget);
      await _tap(tester, find.text(s('les.read_again')));
      expect(find.text(s('les.skip')), findsOneWidget);
    });

    testWidgets('a re-check shows nothing before the end ($lang)', (tester) async {
      await _show(tester, lang, const SessionScreen(topicId: 't', topicName: 'Forces', kind: 'recheck'));
      await tester.enterText(find.byType(TextField), 'x');
      await tester.pump();
      await _tap(tester, find.text(s('rev.next')));
      expect(find.text(s('rev.question', {'i': '2', 'n': '2'})), findsOneWidget);
      expect(find.text('Write the unit too.'), findsNothing);
      await _tap(tester, find.text(s('tr.dont_know')));
      expect(find.text(s('tr.recheck_done')), findsOneWidget);
      expect(find.text('Write the unit too.'), findsNWidgets(2));
    });

    testWidgets('voice button fits beside the chat box ($lang)', (tester) async {
      final t = TextEditingController();
      addTearDown(t.dispose);
      await _show(tester, lang, Scaffold(
          body: ChatInput(controller: t, hint: 'hint', busy: false, onSend: () {}, leading: VoiceButton(controller: t))));
      expect(find.byIcon(Icons.mic_rounded), findsOneWidget);
    });
  }
}
