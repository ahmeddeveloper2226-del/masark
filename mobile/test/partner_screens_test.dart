// Sahahly in the app: nothing while it is off, the teacher's question, the code, and a paper that came by itself.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/data/models/study_help.dart';
import 'package:masark/features/papers/connection_screen.dart';
import 'package:masark/features/papers/paper_screen.dart';
import 'package:masark/features/papers/papers_screen.dart';
import 'package:masark/state/providers.dart';
import 'package:masark/state/study_help_providers.dart';

const _items = [
  PaperItem(key: 'a', number: '1(a)', question: 'State Ohm\'s law.', answer: 'V = IR', marks: 2, maxMarks: 2),
  PaperItem(key: 'b', number: '1(b)', question: 'Find R.', answer: '6', marks: 1, maxMarks: 3, note: 'The formula was turned round.'),
];
const _paper = Paper(id: 'x', status: 'confirmed', source: 'sahahly', verified: 'teacher', title: 'Mock 3', subjectName: 'Physics', pages: 0, marks: 3, maxMarks: 5, items: _items);

class _Fake extends StudyHelpActions {
  _Fake(super.ref);
  final List<String> did = [];
  @override
  Future<Paper> paper(String id) async => _paper;
  @override
  Future<String> partnerCode(String partner) async => 'ABCDE23456';
  @override
  Future<void> answerInvite(String invite, bool yes) async => did.add('$invite $yes');
  @override
  Future<void> endPartner(String partner, {required bool deleteResults}) async => did.add('end $deleteResults');
}

late _Fake _fake;

Future<void> _show(WidgetTester tester, String lang, Widget home, List<PartnerLink> partners) async {
  tester.view.physicalSize = const Size(360, 1500);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    key: UniqueKey(),
    overrides: [
      stringsProvider.overrideWithValue(S(lang)),
      studyHelpProvider.overrideWith((ref) => _fake = _Fake(ref)),
      papersProvider.overrideWith((ref) async => const [_paper]),
      partnersProvider.overrideWith((ref) async => partners),
    ],
    child: MaterialApp(
        home: Directionality(
            textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr, child: KeyedSubtree(key: UniqueKey(), child: home))),
  ));
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 700));
}

void main() {
  const asked = PartnerLink(id: 'sahahly', name: 'صححلي', invites: [PartnerInvite('i1', 'أستاذ سمير عادل', 'تالتة ثانوي، مجموعة السبت')]);
  final connected = PartnerLink(id: 'sahahly', name: 'Sahahly', connected: true, since: DateTime(2026, 12, 1), results: 2);

  for (final lang in ['ar', 'en']) {
    testWidgets('fits a small phone ($lang)', (tester) async {
      final s = S(lang);
      await _show(tester, lang, const PapersScreen(), const []);
      expect(find.byType(PartnerCards), findsOneWidget);
      expect(find.textContaining(s('con.sahahly')), findsOneWidget); // only the label of the paper: the connection is off
      await _show(tester, lang, const PapersScreen(), const [asked]);
      expect(find.text(s('con.yes')), findsOneWidget);
      await _show(tester, lang, const ConnectionScreen(partner: 'sahahly'), const [asked]);
      await tester.tap(find.text(s('acc.make')));
      await tester.pump(const Duration(milliseconds: 400));
      expect(find.text('ABCDE23456'), findsOneWidget);
      await _show(tester, lang, const PaperScreen(paper: _paper), const []);
      expect(find.text(s('con.by_sahahly')), findsOneWidget);
      expect(find.byTooltip(s('pap.delete')), findsNothing);
      expect(find.text(s('pap.add_question')), findsNothing);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('yes, no, and ending it', (tester) async {
    await _show(tester, 'en', const PapersScreen(), const [asked]);
    await tester.tap(find.text('No'));
    await tester.tap(find.text('I agree'));
    expect(_fake.did, ['i1 false', 'i1 true']);
    await _show(tester, 'en', const ConnectionScreen(partner: 'sahahly'), [connected]);
    await tester.tap(find.text('Disconnect'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Disconnect, keep results'));
    await tester.pumpAndSettle();
    expect(_fake.did, ['end false']);
  });
}
