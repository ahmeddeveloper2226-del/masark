// Every scene the server can make (test/animations.json, written by its own code) plays from start to end on a small phone.
import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/state/providers.dart';
import 'package:masark/widgets/animation.dart';
import 'package:masark/widgets/stage3d.dart';
import 'package:masark/widgets/visual.dart';

Widget _app(Widget child, [List<Override> overrides = const []]) => ProviderScope(
    overrides: [stringsProvider.overrideWithValue(const S('ar')), ...overrides],
    child: MaterialApp(
        home: Directionality(
            textDirection: TextDirection.rtl, child: Scaffold(body: SingleChildScrollView(child: SizedBox(width: 328, child: child))))));

void main() {
  final all = jsonDecode(File('test/animations.json').readAsStringSync()) as List;

  testWidgets('every scene plays to its end', (t) async {
    for (final j in all) {
      final p = AnimationProgram.read(j)!;
      await t.pumpWidget(_app(AnimationCard(p, key: UniqueKey())));
      for (double at = 0; at < p.seconds + 1; at += p.seconds / 6) {
        await t.pump(Duration(milliseconds: (p.seconds / 6 * 1000).round()));
      }
      expect(t.takeException(), isNull);
      await t.pumpWidget(const SizedBox());
    }
  });

  test('a program that cannot be read is no animation', () {
    expect(AnimationProgram.read(null), isNull);
    expect(AnimationProgram.read({'v': 2, 'items': []}), isNull);
    expect(AnimationProgram.read({'v': 1, 'items': ['x'], 'steps': [], 'w': 360}), isNull);
  });

  testWidgets('an explanation shows its animation, or nothing', (t) async {
    const v = (text: 'x', subject: 'physics', lang: null, session: null);
    await t.pumpWidget(_app(const VisualFor('x', subject: 'physics'), [visualProvider(v).overrideWith((_) async => AnimationProgram.read(all.first))]));
    await t.pump();
    expect(find.byType(AnimationCard), findsOneWidget);
    await t.pumpWidget(const SizedBox());
    await t.pumpWidget(_app(const VisualFor('x', subject: 'physics'), [visualProvider(v).overrideWith((_) async => null)]));
    await t.pump();
    expect(find.byType(AnimationCard), findsNothing);
    expect(t.takeException(), isNull);
  });

  test('a film in three dimensions is read, anything else is not', () {
    final f = StageFilm.read({'v': 3, 'kind': 'film', 'params': {'shots': []}, 'say': ['a', 'b']})!;
    expect(jsonDecode(f.json), {'kind': 'film', 'params': {'shots': []}, 'say': ['a', 'b']});
    expect(StageFilm.read(all.first), isNull);
    expect(StageFilm.read({'v': 3, 'kind': 'film'}), isNull);
  });

  testWidgets('without a web view the sentences are read instead', (t) async {
    final f = StageFilm.read({'v': 3, 'kind': 'film', 'params': {'shots': []}, 'say': ['first', 'second']})!;
    await t.pumpWidget(_app(Stage3dCard(f)));
    await t.pump();
    await t.pump(const Duration(milliseconds: 300));
    await t.pump(const Duration(seconds: 1));
    expect(find.textContaining('first', findRichText: true), findsWidgets);
    expect(find.textContaining('second', findRichText: true), findsWidgets);
    expect(t.takeException(), isNull);
  });
}
