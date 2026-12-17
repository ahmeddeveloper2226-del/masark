// Draws the class screens at a small phone size in both languages (an overflow fails), and walks through
// joining a teacher and answering a homework. Set SHOTS=<folder> to also save pictures.
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/features/papers/explain_box.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/data/models/classes.dart';
import 'package:masark/features/classes/class_screen.dart';
import 'package:masark/features/classes/classes_screen.dart';
import 'package:masark/features/classes/reports_screen.dart';
import 'package:masark/features/classes/work_screen.dart';
import 'package:masark/state/class_providers.dart';
import 'package:masark/state/providers.dart';

final _soon = DateTime.now().add(const Duration(days: 2));
final _hw = WorkItem(id: 'w', kind: 'homework', title: 'A homework with a rather long name about forces', subjectName: 'Physics', count: 3, dueAt: _soon, total: 5);
const _info = ClassInfo(id: 'k', name: 'تالتة ثانوي، مجموعة السبت', subjectName: 'Physics', teacher: 'أستاذ سمير عادل', group: 'Stars', unread: 2);
final _sessions = [
  const AiTask(id: 't', type: 'explain', topicName: 'Forces and Newton\'s laws', objective: 'Solve problems on the second law'),
  AiTask(id: 't2', type: 'test', topicName: 'Ohm\'s law', state: 'waiting', startsAt: _soon),
  const AiTask(id: 't3', type: 'practice', topicName: 'Circuits', status: 'done', score: 0.75, school: 'Nile Language School'),
];
final _mine = MyClasses(classes: const [_info], work: [_hw], sessions: _sessions);
final _class = OneClass(info: _info, sessions: _sessions, messages: [ClassMessage('محتاجين الآلة الحاسبة يوم السبت.', at: _soon)], work: [
  _hw,
  WorkItem(id: 'x', kind: 'exam', title: 'Midterm', state: 'waiting', subjectName: 'Physics', startsAt: _soon, dueAt: _soon, count: 20),
  const WorkItem(id: 'y', kind: 'homework', title: 'Old one', state: 'returned', subjectName: 'Physics', marks: 3.5, total: 5),
]);
const _qs = [
  WorkQuestion(id: 'a', type: 'choice', q: 'The unit of force is', choices: ['N', 'J', '`m/s^2`']),
  WorkQuestion(id: 'b', type: 'truefalse', q: 'الفعل ورد الفعل بيأثروا على نفس الجسم'),
  WorkQuestion(id: 'c', type: 'long', q: 'v(t) = 3t^2 - 4t + 2. Find ∫_2^6 v(t) dt.', marks: 3),
];
const _marked = [
  WorkQuestion(id: 'a', type: 'choice', q: 'The unit of force is', answer: 'N', right: 'N', got: 1),
  WorkQuestion(id: 'b', type: 'truefalse', q: 'Action and reaction act on one body', answer: 'true', right: 'false', got: 0),
  WorkQuestion(id: 'c', type: 'long', q: 'F = 20 N, m = 4 kg. Find a.', answer: 'a = 4', right: '`a = F/m`\n`a = 5 m/s²`', marks: 3, got: 1.5, feedback: 'الـ rule صح، راجع القسمة.'),
];

class _Fake extends ClassActions {
  _Fake(super.ref);
  final Map<String, String> saved = {};
  final List<String> did = [];

  @override
  Future<(String, List<ClassInfo>)> find(String code) async =>
      ('أستاذ سمير عادل', const [ClassInfo(id: 'k', name: 'Saturday group', subjectName: 'Physics'), ClassInfo(id: 'j', name: 'Other', subjectName: 'Physics', joined: true)]);
  @override
  Future<void> join(String classId, String code) async => did.add('join $classId $code');
  @override
  Future<Work> work(String id) async => switch (id) {
        'sheet' => Work(
            item: WorkItem(id: 'sheet', kind: 'homework', title: 'x', dueAt: _soon, total: 20, hasFiles: true), teacher: 'Mr Samir', maxPhotos: 12, photos: did.contains('photo') ? 2 : 0,
            files: const [WorkFile('Sheet 4 - Ohm.pdf', '/f/1'), WorkFile('رسمة الدايرة.png', '/f/2', isPdf: false)],
            questions: const [WorkQuestion(id: 'file', type: 'file', q: 'OLD APP TEXT', marks: 20)]),
        'sheet_done' => const Work(
            item: WorkItem(id: 'sheet_done', kind: 'homework', title: 'x', state: 'returned', marks: 17, total: 20), teacher: 'Mr Samir', files: [WorkFile('Sheet 4 - Ohm.pdf', '/f/1')],
            questions: [WorkQuestion(id: 'file', type: 'file', q: 'OLD APP TEXT', marks: 20, got: 17, feedback: 'راجع سؤال 3.')]),
        'done' => const Work(
            item: WorkItem(id: 'done', kind: 'homework', title: 'x', state: 'returned', marks: 2.5, total: 5), teacher: 'Mr Samir', comment: 'Good work, check your units.', questions: _marked),
        'exam' => Work(item: WorkItem(id: 'exam', kind: 'exam', title: 'x', minutes: 45, dueAt: _soon, count: 3, total: 5), teacher: 'Mr Samir', now: DateTime.now()),
        _ => Work(item: _hw, note: 'اكتب الخطوات', teacher: 'Mr Samir', now: DateTime.now(), questions: _qs),
      };
  @override
  Future<Work> start(String id) async => Work(
      item: WorkItem(id: id, kind: 'exam', title: 'x', state: 'doing', total: 5, endsAt: DateTime.now().add(const Duration(minutes: 44, seconds: 30))), now: DateTime.now(), questions: _qs);
  @override
  Future<void> save(String id, Map<String, String> answers) async => saved.addAll(answers);
  @override
  Future<Work> submit(String id) async {
    did.add('submit');
    return const Work(item: WorkItem(id: 'w', kind: 'homework', title: 'x', state: 'submitted', count: 3));
  }
}

late _Fake _fake;
final _shot = GlobalKey();

Future<void> _show(WidgetTester tester, String lang, Widget home, {double height = 1500}) async {
  tester.view.physicalSize = Size(360, height);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [
      stringsProvider.overrideWithValue(S(lang)),
      classActionsProvider.overrideWith((ref) => _fake = _Fake(ref)),
      myClassesProvider.overrideWith((ref) async => _mine),
      oneClassProvider.overrideWith((ref, id) async => id == 'helped'
          ? OneClass(info: _class.info, support: const [ClassSupport(contact: 'https://wa.me/201001234567', assistants: ['Nour', 'Ali'], hours: [(day: 5, from: '18:00', to: '20:00')])])
          : _class),
      classChatProvider.overrideWith((ref, id) async => [ClassMessage('برافو يا عمر', at: _soon), ClassMessage('Thank you', mine: true, at: _soon)]),
      teacherReportsProvider.overrideWith((ref) async => [
            TeacherReport(teacher: 'أستاذ سمير عادل', className: '3A', subjectName: 'Physics', comment: 'عمر بيتحسن.', at: _soon, level: 0.7, recent: 0.74, given: 3, missing: 1,
                topics: const [ReportLine('Forces and Newton\'s laws of motion', 'improving', 0.6, 0.3)])
          ]),
    ],
    child: RepaintBoundary(
      key: _shot,
      child: MaterialApp(
        debugShowCheckedModeBanner: false,
        home: Directionality(textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr, child: Scaffold(body: home)),
      ),
    ),
  ));
  await tester.pumpAndSettle();
}

Future<void> _save(WidgetTester tester, String name) async {
  final dir = Platform.environment['SHOTS'];
  if (dir == null) return;
  await tester.runAsync(() async {
    final img = await (_shot.currentContext!.findRenderObject()! as RenderRepaintBoundary).toImage(pixelRatio: 1.5);
    final data = await img.toByteData(format: ui.ImageByteFormat.png);
    File('$dir/$name.png').writeAsBytesSync(data!.buffer.asUint8List());
  });
}

void main() {
  for (final lang in ['ar', 'en']) {
    testWidgets('a homework that is a file: open it, hand in photos ($lang)', (tester) async {
      final s = S(lang);
      await _show(tester, lang, const WorkScreen(id: 'sheet', title: 'Sheet 4'));
      expect(find.text('Sheet 4 - Ohm.pdf'), findsOneWidget);
      expect(find.text(s('cls.solution_text', {'n': '12'})), findsOneWidget);
      expect(find.textContaining('OLD APP TEXT'), findsNothing);
      expect(find.byType(TextField), findsNothing);
      await _save(tester, 'sheet_$lang');
      await tester.tap(find.text(s('cls.hand_in')));
      await tester.pump();
      expect(find.text(s('cls.need_photos')), findsOneWidget); // nothing to hand in yet
      expect(_fake.did, isEmpty);
    });

    testWidgets('a marked file shows the mark and the note, not a question ($lang)', (tester) async {
      await _show(tester, lang, const WorkScreen(id: 'sheet_done', title: 'Sheet 4'));
      expect(find.text('17/20'), findsOneWidget);
      expect(find.textContaining('راجع سؤال 3'), findsOneWidget);
      expect(find.textContaining('OLD APP TEXT'), findsNothing);
      expect(find.byType(ExplainBox), findsNothing);
      await _save(tester, 'sheet_done_$lang');
    });

    testWidgets('the assistants of a class ($lang)', (tester) async {
      final s = S(lang);
      await _show(tester, lang, const ClassScreen(id: 'helped', name: 'Physics'));
      expect(find.textContaining('18:00'), findsOneWidget);
      expect(find.textContaining(lang == 'ar' ? 'السبت' : 'Saturday'), findsOneWidget); // 5 is Saturday: 0 is Monday
      expect(find.text(s('cls.support_open')), findsOneWidget);
      await _save(tester, 'support_$lang');
    });
  }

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
    testWidgets('every class screen fits a small phone ($lang)', (tester) async {
      for (final (name, page) in [
        ('classes', const ClassesScreen()),
        ('class', const ClassScreen(id: 'k', name: 'تالتة ثانوي، مجموعة السبت')),
        ('chat', const ClassChatScreen(id: 'k', teacher: 'أستاذ سمير عادل')),
        ('reports', const ReportsScreen()),
        ('work', const WorkScreen(id: 'w', title: 'A homework with a rather long name about forces')),
        ('work_exam', const WorkScreen(id: 'exam', title: 'Midterm')),
        ('work_done', const WorkScreen(id: 'done', title: 'Old one')),
        ('home_card', const Align(alignment: Alignment.topCenter, child: TeacherHomeCard())),
      ]) {
        await _show(tester, lang, KeyedSubtree(key: UniqueKey(), child: page));
        expect(tester.takeException(), isNull, reason: name);
        if (name == 'class') expect(find.textContaining('Nile Language School'), findsWidgets); // a session from the school says so
        await _save(tester, '${name}_$lang');
      }
    });
  }

  testWidgets('joining: the student sees what is shared before agreeing', (tester) async {
    await _show(tester, 'en', const JoinSheet());
    await tester.enterText(find.byType(TextField), 'abc234');
    await tester.pump();
    await tester.tap(find.text('Find'));
    await tester.pumpAndSettle();
    expect(find.textContaining('in Physics only'), findsOneWidget); // the only class left to join is chosen
    expect(find.text('You are in this class'), findsOneWidget);
    await _save(tester, 'join_en');
    await tester.tap(find.text('Agree and join'));
    await tester.pump();
    expect(_fake.did, ['join k abc234']);
  });

  testWidgets('answers save themselves and are handed in after a question', (tester) async {
    await _show(tester, 'en', const WorkScreen(id: 'w', title: 'Forces'), height: 2200);
    await tester.tap(find.text('J'));
    await tester.tap(find.text('True'));
    await tester.enterText(find.byType(TextField), '152');
    expect(_fake.saved, isEmpty);
    await tester.pump(const Duration(seconds: 2));
    expect(_fake.saved, {'a': 'J', 'b': 'true', 'c': '152'});
    await tester.tap(find.text('J')); // tapping again takes the choice back
    await tester.tap(find.text('Hand in'));
    await tester.pumpAndSettle();
    expect(find.textContaining('1 questions have no answer'), findsOneWidget);
    expect(_fake.did, isEmpty);
    await tester.tap(find.text('Hand in').last);
    await tester.pumpAndSettle();
    expect(_fake.saved['a'], ''); // the last change went first
    expect(_fake.did, ['submit']);
    expect(find.textContaining('Handed in'), findsOneWidget);
  });

  testWidgets('leaving the page sends what was not saved yet', (tester) async {
    await _show(tester, 'en', const WorkScreen(id: 'w', title: 'Forces'), height: 2200);
    final fake = _fake;
    await tester.enterText(find.byType(TextField), 'half an answer');
    await tester.pump(const Duration(milliseconds: 200));
    await tester.pumpWidget(const SizedBox());
    expect(fake.saved, {'c': 'half an answer'});
  });

  testWidgets('an exam shows its questions only after starting, with the time left', (tester) async {
    await _show(tester, 'en', const WorkScreen(id: 'exam', title: 'Midterm'), height: 2200);
    expect(find.text('J'), findsNothing);
    await tester.tap(find.text('Start the exam'));
    await tester.pump();
    await tester.pump();
    expect(find.text('J'), findsOneWidget);
    expect(find.textContaining(RegExp(r'^44:\d\d$')), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });
}
