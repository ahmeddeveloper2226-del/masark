// Draws the academic screens at a small phone size, in both languages: an overflow or a missing text fails.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/data/models/academic.dart';
import 'package:masark/data/models/models.dart';
import 'package:masark/features/academic/academic_screen.dart';
import 'package:masark/features/academic/access_screen.dart';
import 'package:masark/features/subjects/topic_picker.dart';
import 'package:masark/state/academic_providers.dart';
import 'package:masark/state/providers.dart';

final _at = DateTime(2026, 12, 1);
final _topic = TopicState(
    id: 'a', name: 'Electric circuits and Kirchhoff\'s laws', subjectName: 'Physics', status: 'recurring',
    estimate: 0.3, count: 6, teacherVerified: true,
    history: [TopicStep('weak', 0.2, _at), TopicStep('improving', 0.6, _at), TopicStep('recurring', 0.3, _at)]);

Future<void> _show(WidgetTester tester, String lang, Widget home) async {
  tester.view.physicalSize = const Size(360, 2400);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [
      stringsProvider.overrideWithValue(S(lang)),
      academicProvider.overrideWith((ref) async => AcademicProfile(
            subjects: const [SubjectLevel(name: 'Physics', color: '#6366F1', level: 0.46, topics: 2, needsWork: 2)],
            needsWork: [_topic],
            resolved: [_topic],
            recent: [AssessmentSummary(kind: 'exam', source: 'teacher', title: 'November exam', subjectName: 'Math',
                marks: 7, maxMarks: 15, at: _at)],
          )),
      accessProvider.overrideWith((ref) async => AccessInfo(
            people: const [AccessPerson('p', 'Hoda Samir', 'parent', ['progress', 'results', 'plan'])],
            visits: [AccessVisit('Hoda Samir', 'viewed:results', _at), AccessVisit('Hoda Samir', 'linked', _at)],
          )),
      curriculumProvider.overrideWith((ref, k) async => const CurriculumTree(
          units: [CurriculumUnit('Electricity', [CurriculumTopic('o', 'Ohm\'s law'), CurriculumTopic('c', 'Circuits')])],
          suggested: ['o'])),
    ],
    child: MaterialApp(
      builder: (_, child) =>
          Directionality(textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr, child: child!),
      home: home,
    ),
  ));
  await tester.pump();
  await tester.pump(const Duration(seconds: 2));
}

void main() {
  for (final lang in ['ar', 'en']) {
    final s = S(lang);
    testWidgets('academic profile ($lang)', (tester) async {
      await _show(tester, lang, const AcademicScreen());
      expect(find.text(s('aca.st_recurring')), findsNWidgets(2));
      expect(find.text('7/15'), findsOneWidget);
    });

    testWidgets('who can see my data ($lang)', (tester) async {
      await _show(tester, lang, const AccessScreen());
      expect(find.text('Hoda Samir'), findsOneWidget);
      await tester.tap(find.text(s('acc.new')));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      await tester.tap(find.text(s('acc.role_teacher')));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text(s('acc.teacher_note')), findsOneWidget);
    });

    testWidgets('topic picker ($lang)', (tester) async {
      await _show(tester, lang, Builder(builder: (context) => Scaffold(
          body: TextButton(
              onPressed: () => showTopicPicker(context, const Lecture(id: 'l', enrollmentId: 'e', title: 'Lecture 1')),
              child: const Text('open')))));
      await tester.tap(find.text('open'));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      await tester.tap(find.text('Circuits'));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text('${s('common.save')} (1)'), findsOneWidget);
      await tester.enterText(find.byType(TextField), 'space');
      await tester.pump();
      expect(find.text(s('topic.none')), findsOneWidget);
    });
  }
}
