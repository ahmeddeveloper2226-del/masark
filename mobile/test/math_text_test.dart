import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/widgets/math_text.dart';

void main() {
  test('formulas nobody marked are found, sentences are left alone', () {
    List<String> found(String t) => [for (final (x, m) in splitMath(t)) if (m) x];
    expect(found('Find the integral ∫_2^6 v(t) dt of the car.'), ['∫_2^6 v(t) dt']);
    expect(found('Solve x^2 + 3x - 4 = 0, then draw it.'), ['x^2 + 3x - 4 = 0']);
    expect(found('A car has a mass of 5 kg and I push it.'), isEmpty);
    expect(found('احسب x^2 لما x = 3'), ['x^2']);
    expect(found('see https://a.b/c_d or my file'), isEmpty);
    for (final t in ['Find ∫_2^6 v(t) dt now', 'a  b\nx^2, y', '']) {
      expect([for (final (x, _) in splitMath(t)) x].join(), t); // nothing is lost
    }
  });

  testWidgets('every way of writing a formula is drawn', (tester) async {
    for (final f in [
      'a^b', 'x²', 'x^{n+1}', 'e^(kt/2)', '∫_2^6 v(t) dt', '∫₂⁶ v(t) dt', '(a + b)/(c)', '((x² + 1)/(2))/(3)', '√(x + 1)', '√2', '∛(8)', //
      '[t³/3]₂⁶', '((a)/(b))²', 'Na^+', '5 m/s²', 'm/s', '1/2m', '^', '_', '(', 'a^', 'x^^2', '//', '√', ')(', '{a', 'س² + ٢س', '', //
      'log_2(8) = 3', '2 / 3', 'f(x)/g(x)', '-1/2', '10^-3', 'SO₄²⁻',
    ]) {
      await tester.pumpWidget(MaterialApp(home: Center(child: MathText('نص `$f` نص', style: const TextStyle(fontSize: 16)))));
      expect(tester.takeException(), isNull, reason: f);
    }
  });

  testWidgets('powers are raised, fractions stand over a line, units stay on it', (tester) async {
    Future<void> show(String f) => tester.pumpWidget(MaterialApp(home: Center(child: MathText('`$f`', style: const TextStyle(fontSize: 20)))));
    await show('a^b');
    expect(tester.getCenter(find.text('b', findRichText: true).last).dy, lessThan(tester.getCenter(find.text('a', findRichText: true).last).dy - 3));
    await show('∫_2^6 x dx');
    expect(tester.getCenter(find.text('6', findRichText: true).last).dy, lessThan(tester.getCenter(find.text('2', findRichText: true).last).dy - 8));
    await show('(v - u)/(t)');
    expect(tester.getCenter(find.text('t', findRichText: true).last).dy, greaterThan(tester.getCenter(find.textContaining('u', findRichText: true).last).dy + 8));
    await show('5 m/s');
    expect(find.byType(IntrinsicWidth), findsNothing);
    await show('F/m');
    expect(find.byType(IntrinsicWidth), findsOneWidget);
  });

  test('English and mathematics inside Arabic are told apart', () {
    List<String> of(String t, Piece k) => [for (final (x, p) in arabicPieces(t)) if (p == k) x];
    expect(of('إنت كتبت (c) 6. السؤال من t=2 لـ t=6 s، والـ |v(t)| بـ -4t', Piece.math), ['(c) 6', 't=2', 't=6 s', '|v(t)|', '-4t']);
    expect(of('الـ net displacement، وبعدها الـ speed (absolute value) والـ constant 16.', Piece.words),
        ['net displacement', 'speed (absolute value)', 'constant 16']);
    expect(of('مشي 5 م و 10 م – يعني 15 = كله (6)', Piece.math), isEmpty);
    for (final t in ['كتب 6\u202Fm و t=2.\n2² = 4، ×2 = 8.', 'كلام بس', '(', '- ) الـ x', 'a', 'أ = ب (c']) {
      expect([for (final (x, _) in arabicPieces(t)) x].join(), t.replaceAll('\u202F', ' ')); // nothing is lost
    }
  });

  test('a long calculation leaves the sentence and breaks at its equals signs', () {
    expect(liftFormulas('نضرب في `t²`: `∫ 5t dt = 5 × (t²)/(2)`. وخلاص.'),
        [('نضرب في `t²`:', false), ('∫ 5t dt = 5 × (t²)/(2)', true), ('وخلاص.', false)]);
    expect(liftFormulas('عند `t = 2` بس'), [('عند `t = 2` بس', false)]);
    expect(liftFormulas('so `∫ 5t dt = 5 × (t²)/(2)` it is'), hasLength(1)); // English wraps well by itself
    expect(BoardLine.parts('s = 24 - 24 = 0 m'), ['s = 24 - 24', '= 0 m']);
    expect(BoardLine.parts('v(t) < 0, so |v(t)| = -(a = b) = 4t'), ['v(t) < 0,', 'so |v(t)|', '= -(a = b)', '= 4t']);
    expect(BoardLine.parts('= 2t⁴'), ['= 2t⁴']);
  });

  testWidgets('a formula in an Arabic line is one piece on a narrow phone', (tester) async {
    await tester.pumpWidget(const MaterialApp(
        home: Directionality(
            textDirection: TextDirection.rtl,
            child: Align(
                alignment: Alignment.topRight,
                child: SizedBox(width: 210, child: MathText('كلام طويل قبل المعادلة `a + b = c + d` وبعدها (c) 6 كمان', style: TextStyle(fontSize: 16)))))));
    expect(tester.takeException(), isNull);
    final line = tester.getRect(find.byWidgetPredicate((w) => w is MathLine && w.formula == 'a + b = c + d'));
    expect(line.height, lessThan(34)); // not broken over two lines
    expect(find.byWidgetPredicate((w) => w is MathLine && w.formula == '(c) 6'), findsOneWidget);
  });

  test('the choices of a question are told from its text', () {
    expect(QuestionText.split('5. s = ... m. (a) 0 (b) 1 (c) 6 (d) 16'), ['5. s = ... m.', '(a) 0', '(b) 1', '(c) 6', '(d) 16']);
    expect(QuestionText.split('If f(a) = 2 and g(b) = 3, find f(a) + g(b)'), hasLength(1));
    expect(QuestionText.split('وحدة القوة؟ (أ) نيوتن (ب) جول (ج) وات'), hasLength(4));
    expect(arabicPieces('إنت اخترت (ب) 1. تمام').where((p) => p.$2 != Piece.text), isEmpty);
  });

  testWidgets('pieces keep their order and their room, also where the line fills a card', (tester) async {
    Widget page(Widget child) => MaterialApp(home: Directionality(textDirection: TextDirection.rtl, child: Align(alignment: Alignment.topRight, child: child)));
    for (final width in [900.0, 330.0]) {
      await tester.pumpWidget(page(SizedBox(width: width, child: const MathText('بين r(6) و r(5) من t = 5 لـ t = 6 بس', style: TextStyle(fontSize: 16)))));
      Rect at(String f) => tester.getRect(find.byWidgetPredicate((w) => w is MathLine && w.formula == f));
      final all = [at('r(6)'), at('r(5)'), at('t = 5'), at('t = 6')];
      for (int i = 0; i + 1 < all.length; i++) {
        final sameLine = (all[i].center.dy - all[i + 1].center.dy).abs() < 8;
        expect(sameLine ? all[i].left > all[i + 1].right : all[i].bottom <= all[i + 1].top + 4, isTrue, reason: '$width $i ${all[i]} ${all[i + 1]}');
      }
      // the text starts at the right edge of its card: three letters and a space, then the first piece
      expect(800 - all.first.right, closeTo(4 * 16, 1));
    }
  });

  testWidgets('several formulas in an Arabic line stay in their places', (tester) async {
    await tester.pumpWidget(const MaterialApp(
        home: Directionality(
            textDirection: TextDirection.rtl,
            child: Center(child: SizedBox(width: 700, child: MathText('عندنا `a^1 × b^2 = c^3` و `d^4` و `e^5`', style: TextStyle(fontSize: 16)))))));
    double x(String t) => tester.getCenter(find.text(t, findRichText: true).last).dx;
    // the first formula reads left to right, and is the one nearest to the right
    expect([x('e'), x('d'), x('a'), x('b'), x('c')], orderedEquals([x('e'), x('d'), x('a'), x('b'), x('c')]..sort()));
  });
}
