// Draws the parent's screens at a small phone size in both languages (an overflow fails) and walks through them.
// Set SHOTS=<folder> to also save pictures.
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/api/api_client.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/data/models/family.dart';
import 'package:masark/features/family/child_screen.dart';
import 'package:masark/features/family/family_screen.dart';
import 'package:masark/features/family/family_settings.dart';
import 'package:masark/state/family_providers.dart';
import 'package:masark/state/providers.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _omar = ChildCard(uid: 'a', name: 'عمر خ.', state: 'attention', average: .69, change: -.18, unfinished: 3, weak: 1, reasons: [
  'حاجات متسلمتش للمدرس: 2', 'النتايج نزلت 18% الشهر ده', 'نقط ضعف بترجع: القوى وقوانين نيوتن، الاشتقاق الضمني']);
const _mona = ChildCard(uid: 'b', name: 'Mona Abdelrahman', state: 'good', reasons: ['Nothing is late'], scopes: ['progress'], unfinished: 0);
final _home = FamilyHome(name: 'Hany', unseen: 1, children: const [_omar, _mona], alerts: [
  FamilyAlert(id: '1', student: 'a', name: 'عمر خ.', kind: 'missed', tone: 'bad', text: '«واجب قانون أوم» (فيزياء) متسلمش في ميعاده', seen: false, at: DateTime(2026, 12, 17, 19)),
  FamilyAlert(id: '2', student: 'a', name: 'عمر خ.', kind: 'report', text: 'تقرير الأسبوع: متوسط النتايج 69%', at: DateTime(2026, 12, 11, 18), period: 'week', on: '2026-12-05'),
  FamilyAlert(id: '3', student: 'b', name: 'Mona', kind: 'fixed', tone: 'good', text: 'Fixed a weakness: Ohm\'s law (Physics)', at: DateTime(2026, 12, 10, 18)),
]);
const _trained = [
  Trained(name: 'القوى وقوانين نيوتن', subject: 'فيزياء', outcome: 'better', before: .3, now: .55),
  Trained(name: 'Ohm\'s law and resistance in circuits', subject: 'Physics', outcome: 'waiting', before: .4, testOn: '2026-12-19'),
  Trained(name: 'الاشتقاق', subject: 'رياضيات', outcome: 'same', before: .3, now: .3),
];
final _now = ChildNow(card: _omar, late: const [
  FamilyTask(type: 'homework', title: 'A homework with a rather long name about forces', subject: 'Physics', day: '2026-12-12', fromTeacher: true),
  FamilyTask(type: 'homework', title: 'محاضرة 2 · قوانين نيوتن', subject: 'فيزياء', day: '2026-12-08'),
], upcoming: const [
  FamilyTask(type: 'lecture', title: '', subject: 'فيزياء', day: '2026-12-19'),
  FamilyTask(type: 'exam', title: 'امتحان نص الترم', subject: 'فيزياء', day: '2026-12-21', fromTeacher: true),
], training: _trained, weeks: [for (int i = 0; i < 8; i++) WeekAverage('2026-11-${10 + i}', i == 2 ? null : .4 + i * .08)]);
const _report = FamilyReport(start: '2026-12-01', end: '2026-12-31', running: true, days: 9, lectures: 6, handed: 1, sessions: 2, average: .59, before: .73,
    advice: ['اسأله عن «واجب السرعة» اللي متسلمش. لو محتاج وقت، يقدر يكتب للمدرس من التطبيق.', 'النتايج نزلت في كيمياء. اسأله بهدوء إيه اللي كان صعب فيها.'],
    missed: [FamilyTask(type: 'homework', title: 'واجب السرعة', subject: 'فيزياء')], lateHomework: [FamilyTask(type: 'homework', title: 'محاضرة 3', subject: 'فيزياء')],
    subjects: [ReportSubject('كيمياء', .5, .8), ReportSubject('فيزياء', .68, .69)], newWeak: [ReportTopic('الألكانات', 'كيمياء', 'weak')],
    fixed: [ReportTopic('قانون أوم', 'فيزياء')], open: [ReportTopic('الألكانات', 'كيمياء', 'weak'), ReportTopic('القوى وقوانين نيوتن', 'فيزياء', 'recurring')], training: _trained,
    results: [ReportResult(title: 'ورقة 1', kind: 'exam', subject: 'كيمياء', score: .2, marks: 2, maxMarks: 10), ReportResult(title: '', kind: 'homework', subject: 'فيزياء', score: .75)]);

class _Fake extends FamilyActions {
  _Fake(super.ref);
  final List<String> did = [];
  @override
  Future<void> addChild(String code) async => did.add('add $code');
  @override
  Future<void> seen() async => did.add('seen');
  @override
  Future<void> setAlert(String kind, bool on) async => did.add('$kind $on');
  @override
  Future<void> becomeParent(String name) async => did.add('parent $name');
  @override
  Future<void> unfollow(String uid) async => did.add('stop $uid');
}

late _Fake _fake;
final _asked = <(String, String, String)>[];
final _shot = GlobalKey();

Future<void> _show(WidgetTester tester, String lang, Widget page, {double height = 1500, FamilyHome? home, ChildNow? now}) async {
  tester.view.physicalSize = Size(360, height);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  SharedPreferences.setMockInitialValues({});
  final prefs = await SharedPreferences.getInstance();
  for (final channel in ['masark/notifications', 'plugins.flutter.io/firebase_messaging']) {
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(MethodChannel(channel), (_) async => channel.startsWith('masark') ? true : null);
  }
  await tester.pumpWidget(ProviderScope(
    key: UniqueKey(),
    overrides: [
      apiProvider.overrideWithValue(ApiClient()),
      sharedPrefsProvider.overrideWithValue(prefs),
      stringsProvider.overrideWithValue(S(lang)),
      familyActionsProvider.overrideWith((ref) => _fake = _Fake(ref)),
      familyProvider.overrideWith((ref) async => home ?? _home),
      childProvider.overrideWith((ref, id) async => now ?? _now),
      familyReportProvider.overrideWith((ref, k) async {
        _asked.add(k);
        return _report;
      }),
      childTeacherReportsProvider.overrideWith((ref, id) async => []),
    ],
    child: MaterialApp(
      locale: Locale(lang),
      home: Directionality(
        textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr,
        child: RepaintBoundary(key: _shot, child: ColoredBox(color: const Color(0xFFFBFEFD), child: KeyedSubtree(key: UniqueKey(), child: page))),
      ),
    ),
  ));
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 600));
}

Future<void> _save(WidgetTester tester, String name) async {
  final dir = Platform.environment['SHOTS'];
  if (dir == null) return;
  await tester.runAsync(() async {
    final image = await (_shot.currentContext!.findRenderObject()! as RenderRepaintBoundary).toImage(pixelRatio: 2);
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
    testWidgets('every parent screen fits a small phone ($lang)', (tester) async {
      await _show(tester, lang, const FamilyShell());
      expect(find.text('عمر خ.'), findsWidgets);
      expect(_fake.did, contains('seen')); // what is new is marked as read
      await _save(tester, 'fam_home_$lang');
      await _show(tester, lang, const FamilyShell(), home: const FamilyHome());
      expect(find.text(S(lang)('fam.none')), findsOneWidget);
      await _show(tester, lang, const ChildScreen(uid: 'a', name: 'عمر خ.', children: [_omar, _mona]), height: 2100);
      await _save(tester, 'fam_child_$lang');
      await _show(tester, lang, const ChildScreen(uid: 'a', name: 'عمر خ.', tab: 1, period: 'month', children: [_omar, _mona]), height: 3000);
      expect(find.text(S(lang)('fam.advice')), findsOneWidget);
      await _save(tester, 'fam_report_$lang');
      await _show(tester, lang, const FamilySettingsScreen());
      await _save(tester, 'fam_settings_$lang');
      await _show(tester, lang, const ParentSetup(name: 'Hany'), height: 700);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('a part that is not shared says so, it never looks empty', (tester) async {
    const card = ChildCard(uid: 'b', name: 'Mona', scopes: ['plan']);
    await _show(tester, 'en', const ChildScreen(uid: 'b'), now: const ChildNow(card: card));
    expect(find.text('This part is not shared with you.'), findsNWidgets(3));
    expect(find.text('Nothing is late.'), findsNothing);
  });

  testWidgets('earlier and later reports, and the alert opens its own week', (tester) async {
    _asked.clear();
    await _show(tester, 'en', const ChildScreen(uid: 'a', tab: 1, on: '2026-12-05'), height: 2600);
    expect(_asked.last, ('a', 'week', '2026-12-05'));
    await tester.tap(find.byTooltip('Earlier'));
    await tester.pump(const Duration(milliseconds: 400));
    expect(_asked.last, ('a', 'week', '2026-11-30')); // the day before this one starts
    await tester.tap(find.text('Month'));
    await tester.pump(const Duration(milliseconds: 400));
    expect(_asked.last, ('a', 'month', ''));
  });

  testWidgets('settings and adding a child', (tester) async {
    await _show(tester, 'en', const FamilySettingsScreen());
    await tester.tap(find.byType(Switch).first);
    await tester.pump();
    expect(_fake.did, ['missed false']);
    await _show(tester, 'en', const FamilyShell());
    await tester.tap(find.byTooltip('Add a child'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField), 'AB');
    await tester.tap(find.text('Add'));
    await tester.pump();
    expect(_fake.did.where((d) => d.startsWith('add')), isEmpty);
    await tester.enterText(find.byType(TextFormField), 'ABCD2345');
    await tester.tap(find.text('Add'));
    await tester.pumpAndSettle();
    expect(_fake.did, contains('add ABCD2345'));
  });

  test('a server answer is read, with the parts that were not shared left out', () {
    final r = FamilyReport.fromJson({'start': '2026-12-01', 'end': '2026-12-31', 'days': 0, 'results': null, 'open': null, 'missed': [], 'advice': []});
    expect(r.results, isNull);
    expect(r.empty, isTrue);
    final h = FamilyHome.fromJson({
      'children': [{'uid': 'a', 'name': 'A', 'state': 'good', 'reasons': ['x'], 'scopes': ['plan'], 'average': null}],
      'alerts': [{'id': '1', 'student': 'a', 'name': 'A', 'kind': 'report', 'text': 't', 'report': {'period': 'month', 'on': '2026-11-01'}}],
      'unseen': 1, 'settings': {'missed': false},
    });
    expect(h.children.single.average, isNull);
    expect((h.alerts.single.period, h.alerts.single.on), ('month', '2026-11-01'));
    expect(h.settings['missed'], isFalse);
  });
}
