import 'dart:math' as math;

/// A small, dependency-free scientific expression evaluator for the calculator tool.
///
/// Grammar (lowest to highest precedence):
///   expr   := term (('+' | '-') term)*
///   term   := unary (('×' | '*' | '÷' | '/') unary | implicit-multiplication)*
///   unary  := ('-' | '+') unary | power
///   power  := postfix ('^' unary)?          (right-associative)
///   postfix:= primary ('!' | '%')*
///   primary:= number | 'π' | 'e' | 'Ans' | func '(' expr ')' | '√' unary | '(' expr ')'
/// Missing closing brackets at the end are allowed ("sin(30" works), like a real calculator.
class CalcError implements Exception {
  final String message;
  const CalcError([this.message = 'Math ERROR']);
  @override
  String toString() => message;
}

class CalcEngine {
  final bool degrees;
  final double ans;
  CalcEngine({this.degrees = true, this.ans = 0});

  late List<String> _t;
  int _p = 0;

  static const _funcs = {'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'ln', 'log', 'abs', 'sqrt', 'cbrt'};

  double evaluate(String input) {
    _t = _tokenize(input);
    _p = 0;
    if (_t.isEmpty) throw const CalcError('Syntax ERROR');
    final v = _expr();
    if (_p < _t.length) throw const CalcError('Syntax ERROR');
    if (v.isNaN || v.isInfinite) throw const CalcError();
    return v;
  }

  // ------------------------------------------------------------------ tokens
  List<String> _tokenize(String s) {
    final out = <String>[];
    var i = 0;
    while (i < s.length) {
      final ch = s[i];
      if (ch == ' ') {
        i++;
        continue;
      }
      if (RegExp(r'[0-9.]').hasMatch(ch)) {
        final start = i;
        while (i < s.length && RegExp(r'[0-9.]').hasMatch(s[i])) {
          i++;
        }
        // scientific notation: 1.5E3 / 1.5E-3
        if (i < s.length && s[i] == 'E') {
          var j = i + 1;
          if (j < s.length && (s[j] == '-' || s[j] == '+')) j++;
          if (j < s.length && RegExp(r'[0-9]').hasMatch(s[j])) {
            i = j;
            while (i < s.length && RegExp(r'[0-9]').hasMatch(s[i])) {
              i++;
            }
          }
        }
        out.add(s.substring(start, i));
        continue;
      }
      if (RegExp(r'[a-zA-Z]').hasMatch(ch)) {
        final start = i;
        while (i < s.length && RegExp(r'[a-zA-Z]').hasMatch(s[i])) {
          i++;
        }
        final word = s.substring(start, i);
        if (_funcs.contains(word) || word == 'Ans' || word == 'e') {
          out.add(word);
        } else if (word.length > 1 && word.split('').every((c) => c == 'e')) {
          out.addAll(word.split('')); // "ee" -> e × e
        } else {
          throw const CalcError('Syntax ERROR');
        }
        continue;
      }
      out.add(ch);
      i++;
    }
    return out;
  }

  String? get _peek => _p < _t.length ? _t[_p] : null;
  String _next() => _t[_p++];

  bool _startsPrimary(String? t) {
    if (t == null) return false;
    return RegExp(r'^[0-9.]').hasMatch(t) || t == 'π' || t == 'e' || t == 'Ans' || t == '(' || t == '√' || _funcs.contains(t);
  }

  // ------------------------------------------------------------------ grammar
  double _expr() {
    var v = _term();
    while (_peek == '+' || _peek == '-' || _peek == '−') {
      final op = _next();
      final r = _term();
      v = op == '+' ? v + r : v - r;
    }
    return v;
  }

  double _term() {
    var v = _unary();
    while (true) {
      final t = _peek;
      if (t == '×' || t == '*') {
        _next();
        v *= _unary();
      } else if (t == '÷' || t == '/') {
        _next();
        final r = _unary();
        if (r == 0) throw const CalcError();
        v /= r;
      } else if (_startsPrimary(t)) {
        v *= _unary(); // implicit multiplication: 2π, 3(4), 2sin(30)
      } else {
        return v;
      }
    }
  }

  double _unary() {
    if (_peek == '-' || _peek == '−') {
      _next();
      return -_unary();
    }
    if (_peek == '+') {
      _next();
      return _unary();
    }
    return _power();
  }

  double _power() {
    final base = _postfix();
    if (_peek == '^') {
      _next();
      final exp = _unary();
      final r = math.pow(base, exp).toDouble();
      if (r.isNaN) throw const CalcError();
      return r;
    }
    return base;
  }

  double _postfix() {
    var v = _primary();
    while (_peek == '!' || _peek == '%') {
      final op = _next();
      if (op == '!') {
        v = _factorial(v);
      } else {
        v = v / 100;
      }
    }
    return v;
  }

  double _primary() {
    final t = _peek;
    if (t == null) throw const CalcError('Syntax ERROR');
    if (RegExp(r'^[0-9.]').hasMatch(t)) {
      _next();
      final v = double.tryParse(t);
      if (v == null) throw const CalcError('Syntax ERROR');
      return v;
    }
    if (t == 'π') {
      _next();
      return math.pi;
    }
    if (t == 'e') {
      _next();
      return math.e;
    }
    if (t == 'Ans') {
      _next();
      return ans;
    }
    if (t == '√') {
      _next();
      final v = _unary();
      if (v < 0) throw const CalcError();
      return math.sqrt(v);
    }
    if (t == '(') {
      _next();
      final v = _expr();
      if (_peek == ')') _next(); // a missing ")" at the end is fine
      return v;
    }
    if (_funcs.contains(t)) {
      _next();
      double arg;
      if (_peek == '(') {
        _next();
        arg = _expr();
        if (_peek == ')') _next();
      } else {
        arg = _unary();
      }
      return _apply(t, arg);
    }
    throw const CalcError('Syntax ERROR');
  }

  double _toRad(double x) => degrees ? x * math.pi / 180 : x;
  double _fromRad(double x) => degrees ? x * 180 / math.pi : x;

  double _apply(String f, double x) {
    switch (f) {
      case 'sin':
        return _clean(math.sin(_toRad(x)));
      case 'cos':
        return _clean(math.cos(_toRad(x)));
      case 'tan':
        final c = _clean(math.cos(_toRad(x)));
        if (c == 0) throw const CalcError();
        return _clean(math.tan(_toRad(x)));
      case 'asin':
        if (x < -1 || x > 1) throw const CalcError();
        return _fromRad(math.asin(x));
      case 'acos':
        if (x < -1 || x > 1) throw const CalcError();
        return _fromRad(math.acos(x));
      case 'atan':
        return _fromRad(math.atan(x));
      case 'ln':
        if (x <= 0) throw const CalcError();
        return math.log(x);
      case 'log':
        if (x <= 0) throw const CalcError();
        return math.log(x) / math.ln10;
      case 'abs':
        return x.abs();
      case 'sqrt':
        if (x < 0) throw const CalcError();
        return math.sqrt(x);
      case 'cbrt':
        return x < 0 ? -math.pow(-x, 1 / 3).toDouble() : math.pow(x, 1 / 3).toDouble();
    }
    throw const CalcError('Syntax ERROR');
  }

  /// sin(180°) is 1.2e-16 in floating point; a calculator shows 0.
  double _clean(double v) => v.abs() < 1e-12 ? 0 : v;

  double _factorial(double v) {
    if (v < 0 || v != v.roundToDouble() || v > 170) throw const CalcError();
    var r = 1.0;
    for (var i = 2; i <= v; i++) {
      r *= i;
    }
    return r;
  }
}

/// 0.30000000000000004 -> "0.3", 1e21 -> "1E21", 12345678901 -> "1.23456789E10".
String formatCalc(double v) {
  if (v == v.roundToDouble() && v.abs() < 1e15) return v.toInt().toString();
  final abs = v.abs();
  if (abs != 0 && (abs >= 1e10 || abs < 1e-6)) {
    final s = v.toStringAsExponential(8);
    final parts = s.split('e');
    var mant = parts[0];
    if (mant.contains('.')) mant = mant.replaceFirst(RegExp(r'0+$'), '').replaceFirst(RegExp(r'\.$'), '');
    return '${mant}E${int.parse(parts[1])}';
  }
  var s = v.toStringAsPrecision(10);
  if (s.contains('.') && !s.contains('e')) s = s.replaceFirst(RegExp(r'0+$'), '').replaceFirst(RegExp(r'\.$'), '');
  return s;
}

/// Roots of ax² + bx + c = 0, as display strings (complex roots as "p ± qi").
List<String> solveQuadratic(double a, double b, double c) {
  if (a == 0) {
    if (b == 0) throw const CalcError();
    return [formatCalc(-c / b)];
  }
  final d = b * b - 4 * a * c;
  if (d >= 0) {
    final s = math.sqrt(d);
    final x1 = (-b + s) / (2 * a), x2 = (-b - s) / (2 * a);
    return d == 0 ? [formatCalc(x1)] : [formatCalc(x1), formatCalc(x2)];
  }
  final re = -b / (2 * a), im = math.sqrt(-d) / (2 * a).abs();
  final r = re == 0 ? '' : formatCalc(re);
  return ['$r${r.isEmpty ? '' : ' + '}${formatCalc(im)}i', '$r${r.isEmpty ? '-' : ' - '}${formatCalc(im)}i'];
}
