import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';

/// Formulas drawn the way a hand writes them: raised powers (aᵇ, also e^(kt/2)), lowered indexes, the
/// limits of ∫ and Σ, fractions over a line, roots under a roof. Everything is normal text that wraps
/// with its line; anything not understood simply stays as it was written.
///
/// Accepts every usual way of writing: `x^2`, `x²`, `x^{n+1}`, `∫_2^6`, `∫₂⁶`, `(a + b)/(c)`, `√(x + 1)`.
/// The server already cleans AI text into one form (backend/app/services/mathtext.py).

const _sup = {
  '⁰': '0', '¹': '1', '²': '2', '³': '3', '⁴': '4', '⁵': '5', '⁶': '6', '⁷': '7', '⁸': '8', '⁹': '9', '⁺': '+',
  '⁻': '−', //
  '⁼': '=', '⁽': '(', '⁾': ')', 'ᵃ': 'a', 'ᵇ': 'b', 'ᶜ': 'c', 'ᵈ': 'd', 'ᵉ': 'e', 'ᶠ': 'f', 'ᵍ': 'g', 'ʰ': 'h',
  'ⁱ': 'i', 'ʲ': 'j', //
  'ᵏ': 'k', 'ˡ': 'l', 'ᵐ': 'm', 'ⁿ': 'n', 'ᵒ': 'o', 'ᵖ': 'p', 'ʳ': 'r', 'ˢ': 's', 'ᵗ': 't', 'ᵘ': 'u', 'ᵛ': 'v',
  'ʷ': 'w', 'ˣ': 'x', //
  'ʸ': 'y', 'ᶻ': 'z', 'ᴬ': 'A', 'ᴮ': 'B', 'ᴰ': 'D', 'ᴱ': 'E', 'ᴳ': 'G', 'ᴴ': 'H', 'ᴵ': 'I', 'ᴶ': 'J', 'ᴷ': 'K',
  'ᴸ': 'L', 'ᴹ': 'M', //
  'ᴺ': 'N', 'ᴼ': 'O', 'ᴾ': 'P', 'ᴿ': 'R', 'ᵀ': 'T', 'ᵁ': 'U', 'ⱽ': 'V', 'ᵂ': 'W', 'ᶿ': 'θ', //
};
const _sub = {
  '₀': '0', '₁': '1', '₂': '2', '₃': '3', '₄': '4', '₅': '5', '₆': '6', '₇': '7', '₈': '8', '₉': '9', '₊': '+',
  '₋': '−', '₌': '=', //
  '₍': '(', '₎': ')', 'ₐ': 'a', 'ₑ': 'e', 'ₕ': 'h', 'ᵢ': 'i', 'ⱼ': 'j', 'ₖ': 'k', 'ₗ': 'l', 'ₘ': 'm', 'ₙ': 'n',
  'ₒ': 'o', 'ₚ': 'p', //
  'ᵣ': 'r', 'ₛ': 's', 'ₜ': 't', 'ᵤ': 'u', 'ᵥ': 'v', 'ₓ': 'x', //
};

final _arabic = RegExp(r'[؀-ۿ]');
final _run = RegExp(r'[A-Za-z0-9Ͱ-Ͽ؀-ۿ.½¼¾⅓⅔°′%∞]');
final _unit = RegExp(
    r'^(?:m|cm|mm|km|g|kg|mg|N|J|kJ|C|W|V|mol|rad|L|متر|كم|م|جم|كجم)/(?:s|sec|ms|h|hr|min|m|cm|mm|L|g|kg|mol|K|C|A|ث|س|م)$');

// ------------------------------------------------------------------------------- reading
sealed class _Node {}

class _Txt extends _Node {
  final String text;
  _Txt(this.text);
}

/// Something with a power and / or an index on it; big = ∫ Σ ∏ with limits.
class _Script extends _Node {
  final _Node base;
  final List<_Node>? up, down;
  _Script(this.base, this.up, this.down);
}

class _Group extends _Node {
  final String open, close;
  final List<_Node> inside;
  _Group(this.open, this.inside, this.close);
}

class _Frac extends _Node {
  final List<_Node> top, bottom;
  _Frac(this.top, this.bottom);
}

class _Root extends _Node {
  final String sign;
  final List<_Node> inside;
  _Root(this.sign, this.inside);
}

class _Reader {
  final String s;
  int i = 0;
  _Reader(this.s);

  static const _pairs = {'(': ')', '[': ']', '{': '}'};

  List<_Node> read([String? until]) {
    final out = <_Node>[];
    while (i < s.length && s[i] != until) {
      if (s[i] == '/' && out.isNotEmpty) {
        final f = _fraction(out);
        if (f != null) {
          out.add(f);
          continue;
        }
      }
      out.add(_atom());
    }
    return out;
  }

  /// `top / bottom` -> one over the other, only when it is clear what belongs to each side.
  _Node? _fraction(List<_Node> out) {
    final start = i;
    i++;
    while (i < s.length && s[i] == ' ') {
      i++;
    }
    final bottom = <_Node>[];
    while (i < s.length && (_run.hasMatch(s[i]) || '([{√∛'.contains(s[i]) || (bottom.isEmpty && '-−'.contains(s[i])))) {
      bottom.add(_atom());
    }
    // what is glued to the slash on the left: 3x², (a + b), f(x)
    var k = out.length;
    if (k > 0 && _plain([out[k - 1]]) == ' ') k--;
    final end = k;
    while (k > 0 && !(out[k - 1] is _Txt && !_glued((out[k - 1] as _Txt).text))) {
      k--;
    }
    final top = out.sublist(k, end);
    final words = [...top, ...bottom].whereType<_Txt>().any((t) => RegExp(r'^[A-Za-z]{4,}$').hasMatch(t.text));
    final unit = _unit.hasMatch('${_plain(top)}/${_plain(bottom)}') &&
        (k == 0 ||
            (out.take(k).lastWhere((n) => n is! _Txt || n.text != ' ', orElse: () => _Txt('=')) is! _Txt) ||
            RegExp(r'[0-9٠-٩.]$').hasMatch(_plain(out.sublist(0, k)).trimRight()));
    // "1/2m" could be ½ m or 1/(2m): leave it as it was written
    final unclear = bottom.length > 1 && bottom.first is _Txt && bottom.every((n) => n is _Txt);
    if (top.isEmpty || bottom.isEmpty || words || unit || unclear) {
      i = start;
      return null;
    }
    out.removeRange(k, out.length);
    return _Frac(_bare(top), _bare(bottom));
  }

  static bool _glued(String t) => t.isNotEmpty && _run.hasMatch(t[0]);

  /// Brackets that only hold a side together are not drawn.
  static List<_Node> _bare(List<_Node> n) =>
      n.length == 1 && n.first is _Group && (n.first as _Group).open != '[' ? (n.first as _Group).inside : n;

  static String _plain(List<_Node> nodes) => nodes
      .map((n) => switch (n) {
            _Txt() => n.text,
            _Script() => _plain([n.base]),
            _Group() => '${n.open}${_plain(n.inside)}${n.close}',
            _ => '#',
          })
      .join();

  _Node _atom() {
    final ch = s[i];
    _Node base;
    if (_pairs[ch] != null && _closes(ch)) {
      i++;
      final inside = read(_pairs[ch]);
      i++;
      base = _Group(ch, inside, _pairs[ch]!);
    } else if ('√∛'.contains(ch) && i + 1 < s.length && s[i + 1] != ' ') {
      i++;
      base = _Root(ch, _bare([s[i] == '(' ? _atomNoScript() : _Txt(_word())]));
    } else if (RegExp(r'[0-9٠-٩]').hasMatch(ch)) {
      base = _Txt(_take(RegExp(r'[0-9٠-٩.,٫]')));
    } else if (_run.hasMatch(ch)) {
      base = _Txt(_take(RegExp(r'[A-Za-zͰ-Ͽ؀-ۿ]'), orOne: true));
    } else {
      i++;
      base = _Txt(ch);
    }
    return _scripts(base);
  }

  bool _closes(String open) {
    var depth = 0;
    for (var k = i; k < s.length; k++) {
      if (s[k] == open) depth++;
      if (s[k] == _pairs[open] && --depth == 0) return true;
    }
    return false;
  }

  _Node _atomNoScript() {
    if (!_closes(s[i])) return _Txt(s[i++]);
    i++;
    final inside = read(')');
    i++;
    return _Group('(', inside, ')');
  }

  String _take(RegExp what, {bool orOne = false}) {
    final from = i;
    while (i < s.length && what.hasMatch(s[i])) {
      i++;
    }
    if (i == from && orOne) i++;
    // "5." at the end of a sentence is not a decimal
    if (i > from + 1 && '.,'.contains(s[i - 1])) i--;
    return s.substring(from, i);
  }

  String _word() => _run.hasMatch(s[i]) ? _take(RegExp(r'[A-Za-z0-9Ͱ-Ͽ؀-ۿ.]')) : s[i++];

  _Node _scripts(_Node base) {
    List<_Node>? up, down;
    while (i < s.length) {
      final ch = s[i];
      if (up == null && ch == '^' && i + 1 < s.length) {
        i++;
        up = _operand();
      } else if (down == null && ch == '_' && i + 1 < s.length) {
        i++;
        down = _operand();
      } else if (up == null && _sup.containsKey(ch)) {
        up = _Reader(_signs(_sup)).read();
      } else if (down == null && _sub.containsKey(ch)) {
        down = _Reader(_signs(_sub)).read();
      } else {
        break;
      }
    }
    return up == null && down == null ? base : _Script(base, up, down);
  }

  String _signs(Map<String, String> table) {
    final b = StringBuffer();
    while (i < s.length && table.containsKey(s[i])) {
      b.write(table[s[i++]]);
    }
    return b.toString();
  }

  /// What a ^ or _ lifts: a bracket, or a short run like 10, -1, n.
  List<_Node> _operand() {
    while (i < s.length && s[i] == ' ') {
      i++;
    }
    if (i >= s.length) return [];
    if (_pairs[s[i]] != null && s[i] != '[' && _closes(s[i])) {
      final close = _pairs[s[i]]!;
      i++;
      final inside = read(close);
      i++;
      return inside;
    }
    var sign = '';
    if ('+-−'.contains(s[i])) {
      sign = s[i++] == '+' ? '+' : '−';
      if (i >= s.length || !_run.hasMatch(s[i])) return [_Txt(sign)]; // Na^+
    }
    if (i >= s.length) return [_Txt(sign)];
    final digits = _take(RegExp(r'[0-9٠-٩.]'));
    if (digits.isNotEmpty) {
      final pi = i < s.length && 'πθ∞'.contains(s[i]) ? s[i++] : '';
      return [_Txt('$sign$digits$pi')];
    }
    return [_Txt('$sign${s[i++]}')];
  }
}

// ------------------------------------------------------------------------------- drawing
class _Draw {
  final TextStyle style;
  final TextDirection dir;
  const _Draw(this.style, this.dir);

  double get _size => style.fontSize ?? 16;
  _Draw _scaled(double k) => _Draw(style.copyWith(fontSize: _size * k, height: 1.15), dir);
  _Draw get _tight => _Draw(style.copyWith(height: 1.15), dir);

  static bool _tall(List<_Node> n) => n.any((x) => switch (x) {
        _Frac() => true,
        _Group() => _tall(x.inside),
        _Script() => _tall([x.base]),
        _Root() => _tall(x.inside),
        _ => false,
      });

  Widget _box(List<_Node> nodes) => _line(TextSpan(children: spans(nodes), style: style), dir, wrap: false);

  WidgetSpan _inline(Widget w, {bool middle = false}) => WidgetSpan(
      alignment: middle ? PlaceholderAlignment.middle : PlaceholderAlignment.baseline,
      baseline: TextBaseline.alphabetic,
      child: w);

  List<InlineSpan> spans(List<_Node> nodes) {
    final out = <InlineSpan>[];
    for (final n in nodes) {
      switch (n) {
        case _Txt():
          out.add(TextSpan(text: n.text == '-' ? '−' : n.text, style: style));
        case _Group():
          final tall = _tall(n.inside);
          final edge = tall ? style.copyWith(fontSize: _size * 1.7, fontWeight: FontWeight.w400, height: 1.1) : style;
          out.add(tall
              ? _inline(Text(n.open, style: edge, textDirection: dir, textScaler: TextScaler.noScaling), middle: true)
              : TextSpan(text: n.open, style: style));
          out.addAll(spans(n.inside));
          out.add(tall
              ? _inline(Text(n.close, style: edge, textDirection: dir, textScaler: TextScaler.noScaling), middle: true)
              : TextSpan(text: n.close, style: style));
        case _Script():
          out.addAll(_script(n));
        case _Frac():
          final small = _scaled(0.88);
          out.add(_inline(
              FittedBox(
                  fit: BoxFit.scaleDown, // wider than the phone: smaller instead of cut off
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 3, vertical: 2),
                    child: IntrinsicWidth(
                      child: Column(mainAxisSize: MainAxisSize.min, children: [
                        Padding(padding: const EdgeInsets.symmetric(horizontal: 3), child: small._box(n.top)),
                        Container(height: 1.4, margin: const EdgeInsets.symmetric(vertical: 1), color: style.color),
                        Padding(padding: const EdgeInsets.symmetric(horizontal: 3), child: small._box(n.bottom)),
                      ]),
                    ),
                  )),
              middle: true));
        case _Root():
          out.add(_inline(
              FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Row(mainAxisSize: MainAxisSize.min, textDirection: TextDirection.ltr, children: [
                    Text(n.sign, style: _tight.style, textScaler: TextScaler.noScaling),
                    Container(
                        decoration: BoxDecoration(
                            border: Border(top: BorderSide(color: style.color ?? Colors.white, width: 1.4))),
                        padding: const EdgeInsets.symmetric(horizontal: 2),
                        child: _tight._box(n.inside)),
                  ])),
              middle: true));
      }
    }
    return out;
  }

  /// The base and its scripts are one piece, so a line never breaks between a letter and its power.
  List<InlineSpan> _script(_Script n) {
    final base = n.base;
    final big = base is _Txt && '∫∮Σ∑∏'.contains(base.text);
    final evaluated = base is _Group && base.open == '['; // [t³]₂⁶
    final b =
        big ? _Draw(style.copyWith(fontSize: _size * 1.45, fontWeight: FontWeight.w500, height: 1.15), dir) : _tight;
    final small = _scaled(0.68);
    final high = _size *
            (big
                ? 0.62
                : evaluated
                    ? 0.5
                    : 0.42),
        low = _size * (big ? 0.42 : 0.22);
    Widget shift(List<_Node> x, double dy) => Transform.translate(offset: Offset(0, dy), child: small._box(x));
    final scripts = Padding(
      padding: EdgeInsetsDirectional.only(start: 0.5, end: big ? 4 : 0.5),
      child: Stack(alignment: AlignmentDirectional.topStart, textDirection: dir, clipBehavior: Clip.none, children: [
        if (n.up != null && n.up!.isNotEmpty) shift(n.up!, -high),
        if (n.down != null && n.down!.isNotEmpty) shift(n.down!, low),
      ]),
    );
    Widget glue(Widget w) => Padding(
        // room above and below for what is shifted out of the line
        padding: EdgeInsets.only(top: n.up != null ? _size * 0.2 : 0, bottom: n.down != null ? _size * 0.18 : 0),
        child: Row(
            mainAxisSize: MainAxisSize.min,
            textDirection: dir,
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [w, scripts]));
    // a long bracket stays normal text that can wrap; only its closing bracket carries the power
    if (base is _Group && !_tall(base.inside)) {
      return [
        TextSpan(text: base.open, style: style),
        ...spans(base.inside),
        _inline(glue(Text(base.close, style: b.style, textDirection: dir, textScaler: TextScaler.noScaling))),
      ];
    }
    return [
      _inline(glue(b._box([base])))
    ];
  }
}

/// One formula as spans for a line of text: left to right (Arabic symbols: right to left), in any paragraph.
List<InlineSpan> mathSpans(String formula, TextStyle style) {
  final dir = _arabic.hasMatch(formula) ? TextDirection.rtl : TextDirection.ltr;
  return [
    TextSpan(text: dir == TextDirection.rtl ? '\u2067' : '\u2066'),
    ..._Draw(style, dir).spans(_Reader(formula).read()),
    const TextSpan(text: '\u2069'),
  ];
}

// ------------------------------------------------------------------------------- text with formulas in it
final _trigger = RegExp(r'\^|∫|√\S|[\w)\]]_\{?\w|[²³¹⁰⁴-⁹ⁿˣ₀-₉]|\)/\(');
final _mathToken = RegExp(
    r'^[(\[{]*(?:[A-Za-zͰ-Ͽ]|\d[\d.,]*[A-Za-z]{0,2}|d[a-z]|[A-Za-z]\([^()]*\)|sin|cos|tan|cot|sec|csc|ln|log|lim|[+\-−=×÷*·/<>≤≥≠≈→±]+)[)\]},.;:?]*$');

/// Finds formulas nobody marked ("Find ∫_2^6 v(t) dt" on a paper, "x^2" typed by a student).
List<(String, bool)> splitMath(String text) {
  final out = <(String, bool)>[];
  final words = text.split(RegExp(r'(?<=\s)(?=\S)'));
  var plain = StringBuffer();
  var run = <String>[];
  void close() {
    if (run.isEmpty) return;
    var all = run.join();
    if (_trigger.hasMatch(all)) {
      final end = RegExp(r'[\s,.;:?!]+$').firstMatch(all)?.start ?? all.length;
      if (plain.isNotEmpty) out.add((plain.toString(), false));
      out.add((all.substring(0, end), true));
      plain = StringBuffer(all.substring(end));
    } else {
      plain.write(all);
    }
    run = [];
  }

  for (final w in words) {
    final t = w.trim();
    final arabic = _arabic.hasMatch(t) && !RegExp(r'^[(\[]*[؀-ۿ]?[٠-٩]*[\^²³]').hasMatch(t);
    final math = t.isNotEmpty && !arabic && !t.contains('://') && (_trigger.hasMatch(t) || _mathToken.hasMatch(t));
    // "a", "I" start a sentence more often than a formula
    if (math && !(run.isEmpty && RegExp(r'^[AaI]$').hasMatch(t))) {
      run.add(w);
      if (w.contains('\n') || RegExp(r'[,;:?]\s*$').hasMatch(w)) close();
    } else {
      close();
      plain.write(w);
    }
  }
  close();
  if (plain.isNotEmpty) out.add((plain.toString(), false));
  return out;
}

enum Piece { text, words, math }

const _ops = r'=+×÷·→⇒–—−\-';
final _ltrRun = RegExp(r'[^\s؀-ۿ\u200E\u200F\u2066-\u2069«»]+(?:[ \u00A0\u2009\u202F]+[^\s؀-ۿ\u200E\u200F\u2066-\u2069«»]+)*');
final _sentenceEnd = RegExp(r'(?<=[.:;!?])\s+');

/// Arabic text -> what is Arabic, what is an English word, and what is mathematics nobody marked ("t=2", "6 m", "(c) 6",
/// "-4t"). Left to itself the phone orders these pieces by guessing: "(c) 6" becomes "6 (c)" and "-4t" becomes "4t-".
List<(String, Piece)> arabicPieces(String raw) {
  final text = raw.replaceAll(RegExp('[\u00A0\u2009\u202F]'), ' '); // the AI's narrow spaces
  final out = <(String, Piece)>[];
  void add(String t, Piece k) {
    if (t.isEmpty) return;
    if (k == Piece.text && out.isNotEmpty && out.last.$2 == k) {
      out.last = (out.last.$1 + t, k);
    } else {
      out.add((t, k));
    }
  }

  var last = 0;
  for (final m in _ltrRun.allMatches(text)) {
    add(text.substring(last, m.start), Piece.text);
    last = m.end;
    var from = 0;
    final run = m[0]!;
    for (final cut in [..._sentenceEnd.allMatches(run).map((x) => (x.start, x.end)), (run.length, run.length)]) {
      final part = run.substring(from, cut.$1);
      final (a, b) = _core(part);
      add(part.substring(0, a), Piece.text);
      if (b > a) add(part.substring(a, b), _kind(part.substring(a, b)));
      add(part.substring(math.max(a, b)), Piece.text);
      add(run.substring(cut.$1, cut.$2), Piece.text);
      from = cut.$2;
    }
  }
  add(text.substring(last), Piece.text);
  return out;
}

/// Without the punctuation, loose signs and brackets that belong to the Arabic sentence around it.
(int, int) _core(String t) {
  var a = 0, b = t.length;
  while (true) {
    final s = t.substring(a, b);
    final front = RegExp('^(?:[\\s.,:;!?"\'…]+|[$_ops]+(?=\\s|\$))').firstMatch(s);
    if (front != null && front.end > 0) {
      a += front.end;
      continue;
    }
    final back = RegExp('(?:[\\s.,:;!?"\'…]+|(?<=\\s)[$_ops]+|(?<=^)[$_ops]+)\$').firstMatch(s);
    if (back != null && back.start < s.length) {
      b = a + back.start;
      continue;
    }
    if (s.isEmpty) break;
    final open = '('.allMatches(s).length, close = ')'.allMatches(s).length;
    if (s.startsWith(')') || (s.startsWith('(') && open > close)) {
      a++; // also the end of an Arabic bracket: (ب) 1
    } else if (s.endsWith(')') && close > open) {
      b--;
    } else if (s.endsWith('(')) {
      b--;
    } else if (s.startsWith('(') && s.endsWith(')') && RegExp(r'^\((?:[A-Za-z][A-Za-z\-]+(?: [A-Za-z\-]+)*|[\d.]+)\)$').hasMatch(s) && s.length > 3) {
      a++; // (absolute value): the brackets are part of the sentence
      b--;
    } else {
      break;
    }
  }
  return a < b ? (a, b) : (0, 0);
}

Piece _kind(String t) {
  if (RegExp(r'^\(?[\d٠-٩.,%]+\)?$').hasMatch(t) || !RegExp(r'[A-Za-zͰ-Ͽ\d]').hasMatch(t)) return Piece.text;
  final long = RegExp(r'[A-Za-z]{4,}').hasMatch(t);
  if (RegExp(r'[=<>≤≥≠≈±×÷+^√∫Σ|²³¹⁰⁴-⁹₀-₉]|[A-Za-z]\(').hasMatch(t) && t.length < 40) return Piece.math;
  if (!long && (RegExp(r'\d').hasMatch(t) || RegExp(r'^[(\[]*[A-Za-zͰ-Ͽ]{1,2}[)\]]*(?:[ ,/][A-Za-zͰ-Ͽ]{1,2})*$').hasMatch(t))) return Piece.math;
  return Piece.words;
}

/// How much room a formula needs, roughly, in letters.
int _length(String f) => f.replaceAll(RegExp(r'[\s^_{}]|\)/\('), '').length;

/// Too long for the middle of a sentence: it gets a line of its own.
bool ownLine(String f) {
  final n = _length(f);
  return !_arabic.hasMatch(f) && (n > 20 || (n > 12 && RegExp(r'[=<>≤≥→⇒∫Σ]').hasMatch(f)));
}

/// An Arabic line with long formulas in it -> (text, false) and (formula, true), one under the other.
List<(String, bool)> liftFormulas(String line) {
  final parts = line.split('`');
  if (parts.length.isEven || !_arabic.hasMatch(line)) return [(line, false)];
  final out = <(String, bool)>[];
  var text = StringBuffer();
  void close() {
    var t = text.toString().trim();
    if (out.isNotEmpty) t = t.replaceFirst(RegExp(r'^[\s.,،؛;:]+'), '');
    if ('**'.allMatches(t).length.isOdd) t = t.replaceAll('**', '');
    if (RegExp(r'[A-Za-z0-9؀-ۿ]').hasMatch(t.replaceAll(RegExp(r'[،؛؟]'), ''))) out.add((t, false));
    text = StringBuffer();
  }

  for (int i = 0; i < parts.length; i++) {
    if (i.isOdd && ownLine(parts[i])) {
      close();
      out.add((parts[i], true));
    } else {
      text.write(i.isOdd ? '`${parts[i]}`' : parts[i]);
    }
  }
  close();
  return out;
}

/// A formula that never breaks and never mixes with the words around it. Wider than the line: drawn smaller.
/// `after`: the full stop or comma behind it, so that it does not start the next line.
WidgetSpan _solid(String formula, TextStyle style, {String after = '', TextStyle? plain}) => WidgetSpan(
    alignment: PlaceholderAlignment.baseline,
    baseline: TextBaseline.alphabetic,
    child: FittedBox(fit: BoxFit.scaleDown, child: MathLine(formula, style: style, after: after, plain: plain)));

/// One formula on one line, left to right.
class MathLine extends StatelessWidget {
  final String formula;
  final TextStyle style; // already scaled
  final String after;
  final TextStyle? plain;
  const MathLine(this.formula, {super.key, required this.style, this.after = '', this.plain});

  @override
  Widget build(BuildContext context) {
    final spaced = formula.replaceAllMapped(RegExp(r'(?<=[^\s=<>≤≥≠≈])\s*([=≤≥≠≈])\s*(?=[^\s=])'), (m) => ' ${m[1]} ');
    return _line(
        TextSpan(style: style, children: [
          ..._Draw(style, TextDirection.ltr).spans(_Reader(spaced.trim()).read()),
          if (after.isNotEmpty) TextSpan(text: after, style: plain),
        ]),
        TextDirection.ltr,
        wrap: false);
  }
}

/// A calculation on the board. When it is too long for one line it goes on under it, always at an "=".
class BoardLine extends StatelessWidget {
  final String formula;
  final TextStyle style;
  const BoardLine(this.formula, {super.key, required this.style});

  static List<String> parts(String f) {
    final out = <String>[];
    var depth = 0, from = 0;
    for (int i = 0; i < f.length; i++) {
      if ('([{'.contains(f[i])) depth++;
      if (')]}'.contains(f[i])) depth--;
      if (depth > 0 || i == 0) continue;
      final rest = f.substring(i);
      final word = RegExp(r'^, (?:so|then|and) ').hasMatch(rest);
      if (word || (f[i - 1] == ' ' && RegExp(r'^[=≈→⇒](?: |$)').hasMatch(rest))) {
        // the left side stays with its first "=": "s" alone on a line says nothing
        if (out.isEmpty && !word && !RegExp(r'[=≈→⇒]').hasMatch(f.substring(0, i))) continue;
        final at = word ? i + 1 : i;
        out.add(f.substring(from, at).trim());
        from = at;
      }
    }
    out.add(f.substring(from).trim());
    return out.where((x) => x.isNotEmpty).toList();
  }

  @override
  Widget build(BuildContext context) {
    final st = style.copyWith(fontSize: MediaQuery.textScalerOf(context).scale(style.fontSize ?? 16));
    if (_arabic.hasMatch(formula)) return MathText('`$formula`', style: style);
    return Wrap(
        textDirection: TextDirection.ltr,
        spacing: 7,
        runSpacing: 2,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          for (final p in parts(formula))
            _length(p) > 34
                ? MathText('`$p`', style: style, textDirection: TextDirection.ltr)
                : FittedBox(fit: BoxFit.scaleDown, alignment: Alignment.centerLeft, child: MathLine(p, style: st))
        ]);
  }
}

/// Text with `formulas` (marked or not) -> spans. `arabic`: the line it stands in is Arabic.
List<InlineSpan> textWithMath(String text, TextStyle style, {TextStyle? formula, bool? arabic}) {
  final parts = text.split('`');
  if (parts.length.isEven) return textWithMath(text.replaceAll('`', ''), style, formula: formula, arabic: arabic);
  final ar = arabic ?? _arabic.hasMatch(text);
  bool solid(String f) => !_arabic.hasMatch(f) && _length(f) <= (ar ? 34 : 16);
  final ends = List.filled(parts.length, '');
  for (int i = 1; !ar && i < parts.length; i += 2) {
    if (!solid(parts[i]) || i + 1 >= parts.length) continue;
    ends[i] = RegExp(r'^[.,;:?!)]+').stringMatch(parts[i + 1]) ?? '';
    parts[i + 1] = parts[i + 1].substring(ends[i].length);
  }
  return [
    for (int i = 0; i < parts.length; i++)
      if (parts[i].isNotEmpty)
        if (i.isOdd)
          ...solid(parts[i]) ? [_solid(parts[i], formula ?? style, after: ends[i], plain: style)] : mathSpans(parts[i], formula ?? style)
        else if (ar)
          for (final (t, k) in arabicPieces(parts[i]))
            switch (k) {
              Piece.text => TextSpan(
                  // "then" points the way one reads, and الـ stays with its word
                  text: t.replaceAll('→', '←').replaceFirst(RegExp(r'(?<=ـ) $'), '\u00A0')),
              // a short name of two words ("net displacement") is not torn over two lines
              Piece.words => TextSpan(text: '\u2066${t.length <= 26 ? t.replaceAll(' ', '\u00A0') : t}\u2069'),
              Piece.math => _solid(t, style),
            }
        else
          for (final (t, m) in splitMath(parts[i]))
            if (m) ...mathSpans(t, style) else TextSpan(text: t),
  ];
}

/// Text() for anything that can hold a formula: questions, answers, hints, feedback.
class MathText extends StatelessWidget {
  final String text;
  final TextStyle? style;
  final TextDirection? textDirection;
  final TextAlign? textAlign;
  const MathText(this.text, {super.key, this.style, this.textDirection, this.textAlign});

  @override
  Widget build(BuildContext context) {
    Widget line(String t) =>
        RichMath((st) => textWithMath(t, st), style: style, textDirection: textDirection, textAlign: textAlign);
    final lines = liftFormulas(text);
    if (lines.length < 2) return line(text);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
      for (final (t, own) in lines)
        own
            ? Padding(
                padding: const EdgeInsets.symmetric(vertical: 5),
                child: BoardLine(t, style: DefaultTextStyle.of(context).style.merge(style).copyWith(fontWeight: FontWeight.w700)))
            : line(t)
    ]);
  }
}

/// A question as it stands on a paper: its choices (a) (b) (c) under it, not inside the sentence.
class QuestionText extends StatelessWidget {
  final String text;
  final TextStyle? style;
  final TextDirection? textDirection;
  const QuestionText(this.text, {super.key, this.style, this.textDirection});

  /// -> [question, choice, choice...]; only [text] when it has no row of choices.
  static List<String> split(String text) {
    for (final names in ['abcdef', 'ABCDEF', 'أبجده', 'ابجده']) {
      final at = <int>[];
      for (final n in names.split('')) {
        final from = at.isEmpty ? 0 : at.last + 3;
        final i = text.indexOf('($n)', from);
        if (i < 0) break;
        at.add(i);
      }
      if (at.length < 3 || at.first == 0) continue;
      return [
        text.substring(0, at.first).trim(),
        for (int k = 0; k < at.length; k++) text.substring(at[k], k + 1 < at.length ? at[k + 1] : text.length).trim()
      ];
    }
    return [text];
  }

  @override
  Widget build(BuildContext context) {
    final parts = split(text);
    final question = MathText(parts.first, style: style, textDirection: textDirection);
    if (parts.length == 1) return question;
    final dir = textDirection ?? Directionality.of(context);
    return Directionality(
      textDirection: dir,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
        question,
        const SizedBox(height: 6),
        Wrap(spacing: 18, runSpacing: 2, children: [
          for (final p in parts.skip(1))
            MathText(p, style: (style ?? const TextStyle()).copyWith(fontWeight: FontWeight.w500), textDirection: dir)
        ]),
      ]),
    );
  }
}

/// Text.rich() for lines built with [textWithMath].
class RichMath extends StatelessWidget {
  final List<InlineSpan> Function(TextStyle style) spans;
  final TextStyle? style;
  final TextDirection? textDirection;
  final TextAlign? textAlign;
  const RichMath(this.spans, {super.key, this.style, this.textDirection, this.textAlign});

  @override
  Widget build(BuildContext context) {
    final base = DefaultTextStyle.of(context).style.merge(style);
    // scaled once here, so the pieces and the text around them grow together
    final st = base.copyWith(fontSize: MediaQuery.textScalerOf(context).scale(base.fontSize ?? 14));
    return _line(TextSpan(style: st, children: spans(st)), textDirection ?? Directionality.of(context),
        align: textAlign);
  }
}

/// One paragraph. Flutter hands the drawn pieces of a line out from left to right, which mixes up the
/// formulas of a right-to-left line, and lets a line end between a formula and its full stop; those paragraphs are laid out by [_RtlMath] instead.
Widget _line(TextSpan text, TextDirection dir, {TextAlign? align, bool wrap = true}) {
  final pieces = <WidgetSpan>[];
  text.visitChildren((s) {
    if (s is WidgetSpan) pieces.add(s);
    return true;
  });
  if (pieces.isNotEmpty && dir == TextDirection.rtl) {
    return Semantics(
        label: text.toPlainText(includePlaceholders: false),
        child: _RtlMath(text, pieces, align ?? TextAlign.start, wrap));
  }
  return Text.rich(text, textDirection: dir, textAlign: align, softWrap: wrap, textScaler: TextScaler.noScaling);
}

/// Text with drawn pieces in it, each put where its own character stands in the line.
class _RtlMath extends MultiChildRenderObjectWidget {
  final TextSpan text;
  final TextAlign align;
  final bool wrap;
  _RtlMath(this.text, List<WidgetSpan> pieces, this.align, this.wrap)
      : super(children: [
          for (final p in pieces) _Piece(middle: p.alignment == PlaceholderAlignment.middle, child: p.child)
        ]);

  @override
  RenderObject createRenderObject(BuildContext context) => _RenderRtlMath(text, align, wrap);
  @override
  void updateRenderObject(BuildContext context, _RenderRtlMath renderObject) => renderObject
    ..text = text
    ..align = align
    ..wrap = wrap
    ..markNeedsLayout();
}

class _PieceData extends ContainerBoxParentData<RenderBox> {
  bool middle = false;
}

class _Piece extends ParentDataWidget<_PieceData> {
  final bool middle; // centred on the line (a fraction) instead of standing on it (a power)
  const _Piece({required this.middle, required super.child});

  @override
  void applyParentData(RenderObject renderObject) {
    final data = renderObject.parentData! as _PieceData;
    if (data.middle == middle) return;
    data.middle = middle;
    renderObject.parent?.markNeedsLayout();
  }

  @override
  Type get debugTypicalAncestorWidgetClass => _RtlMath;
}

class _RenderRtlMath extends RenderBox
    with ContainerRenderObjectMixin<RenderBox, _PieceData>, RenderBoxContainerDefaultsMixin<RenderBox, _PieceData> {
  TextSpan text;
  TextAlign align;
  bool wrap;
  _RenderRtlMath(this.text, this.align, this.wrap);

  final _painter = TextPainter(textDirection: TextDirection.rtl);

  @override
  void setupParentData(RenderBox child) {
    if (child.parentData is! _PieceData) child.parentData = _PieceData();
  }

  /// Lays the text out with room for pieces of these sizes; -> the characters (from, to) that keep the room of each.
  /// The room is a row of ordinary hard spaces, set a little larger or smaller to fit. Not one widened space: Cairo
  /// ignores the width inside Arabic. Not the engine's own placeholders: it mixes them up in a right-to-left line.
  List<(int, int)> _fill(TextPainter painter, double maxWidth, List<(Size, double, bool)> sizes, {double minWidth = 0}) {
    final places = <(int, int)>[];
    var k = 0, length = 0;
    var side = '\u200F';
    InlineSpan walk(InlineSpan s, TextStyle around) {
      if (s is WidgetSpan) {
        final (size, baseline, middle) = sizes[k++];
        final font = around.copyWith(letterSpacing: 0, wordSpacing: 0, height: 1);
        final ten = TextPainter(text: TextSpan(text: '\u00A0' * 10, style: font), textDirection: TextDirection.ltr)..layout();
        final one = math.max(0.5, ten.width / 10), count = math.max(1, (size.width / one).round());
        final fontSize = (font.fontSize ?? 14) * size.width / (count * one);
        // room above and below the middle of the letters
        final mid = ten.computeDistanceToActualBaseline(TextBaseline.alphabetic) - ten.height / 2;
        ten.dispose();
        final half = middle ? size.height / 2 : math.max(baseline - mid, size.height - baseline + mid);
        final room = font.copyWith(
            fontSize: fontSize, height: math.max(1.0, 2 * half / fontSize), leadingDistribution: TextLeadingDistribution.even);
        places.add((length + 1, length + 1 + count));
        length += count + 2;
        return TextSpan(children: [TextSpan(text: side), TextSpan(text: '\u00A0' * count, style: room), TextSpan(text: side)]);
      }
      final t = s as TextSpan;
      final own = around.merge(t.style);
      // the direction inside a formula decides on which side of its piece a neighbour stands
      if (t.text == '\u2066') side = '\u200E';
      if (t.text == '\u2067' || t.text == '\u2069') side = '\u200F';
      length += (t.text ?? '').length;
      return TextSpan(
          text: t.text, style: t.style, children: [for (final c in t.children ?? const <InlineSpan>[]) walk(c, own)]);
    }

    painter
      ..text = walk(text, const TextStyle())
      ..textAlign = align
      ..layout(minWidth: minWidth, maxWidth: wrap ? maxWidth : double.infinity);
    return places;
  }

  List<(Size, double, bool)> _measure(BoxConstraints inner, {required bool dry}) {
    final out = <(Size, double, bool)>[];
    for (var c = firstChild; c != null; c = childAfter(c)) {
      final Size size;
      final double baseline;
      if (dry) {
        size = c.getDryLayout(inner);
        baseline = c.getDryBaseline(inner, TextBaseline.alphabetic) ?? size.height;
      } else {
        c.layout(inner, parentUsesSize: true);
        size = c.size;
        baseline = c.getDistanceToBaseline(TextBaseline.alphabetic) ?? size.height;
      }
      out.add((size, baseline, (c.parentData! as _PieceData).middle));
    }
    return out;
  }

  BoxConstraints _inner(double maxWidth) => wrap ? BoxConstraints(maxWidth: maxWidth) : const BoxConstraints();

  @override
  void performLayout() {
    final sizes = _measure(_inner(constraints.maxWidth), dry: false);
    // as wide as it has to be: the text starts at the right edge, and the pieces are measured from the same edge
    final places = _fill(_painter, constraints.maxWidth, sizes, minWidth: constraints.minWidth);
    size = constraints.constrain(Size(_painter.width, _painter.height));
    final lines = _painter.computeLineMetrics();
    var k = 0;
    for (var c = firstChild; c != null; c = childAfter(c), k++) {
      final (box, baseline, middle) = sizes[k];
      final (from, to) = places[k];
      final at = _painter.getBoxesForSelection(TextSelection(baseOffset: from, extentOffset: to));
      if (at.isEmpty) continue;
      final r = [for (final b in at) b.toRect()].reduce((x, y) => x.expandToInclude(y));
      final line = lines.firstWhere((l) => r.center.dy < l.baseline + l.descent, orElse: () => lines.last);
      (c.parentData! as _PieceData).offset =
          Offset(r.center.dx - box.width / 2, middle ? r.center.dy - box.height / 2 : line.baseline - baseline);
    }
  }

  T _ask<T>(double maxWidth, T Function(TextPainter p) answer) {
    final p = TextPainter(textDirection: TextDirection.rtl);
    _fill(p, maxWidth, _measure(_inner(maxWidth), dry: true));
    final out = answer(p);
    p.dispose();
    return out;
  }

  @override
  Size computeDryLayout(BoxConstraints constraints) =>
      constraints.constrain(_ask(constraints.maxWidth, (p) => Size(p.width, p.height)));

  @override
  double computeMaxIntrinsicWidth(double height) => _ask(double.infinity, (p) => p.maxIntrinsicWidth);

  @override
  double computeMinIntrinsicWidth(double height) => wrap ? 0 : computeMaxIntrinsicWidth(height);
  @override
  double computeMinIntrinsicHeight(double width) => computeDryLayout(BoxConstraints(maxWidth: width)).height;
  @override
  double computeMaxIntrinsicHeight(double width) => computeMinIntrinsicHeight(width);

  @override
  double? computeDistanceToActualBaseline(TextBaseline baseline) => _painter.computeDistanceToActualBaseline(baseline);

  @override
  double? computeDryBaseline(BoxConstraints constraints, TextBaseline baseline) =>
      _ask(constraints.maxWidth, (p) => p.computeDistanceToActualBaseline(baseline));

  @override
  void paint(PaintingContext context, Offset offset) {
    _painter.paint(context.canvas, offset);
    defaultPaint(context, offset);
  }

  @override
  bool hitTestChildren(BoxHitTestResult result, {required Offset position}) => false;

  @override
  void dispose() {
    _painter.dispose();
    super.dispose();
  }
}
