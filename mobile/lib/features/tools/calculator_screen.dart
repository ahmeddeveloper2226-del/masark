import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/calc_engine.dart';
import '../../state/providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';

/// Scientific calculator (the website's calculator tool, for Math): expressions with live preview,
/// DEG/RAD, Ans, history, and a quadratic-equation solver.
class CalculatorScreen extends ConsumerStatefulWidget {
  const CalculatorScreen({super.key});

  @override
  ConsumerState<CalculatorScreen> createState() => _CalculatorScreenState();
}

class _CalculatorScreenState extends ConsumerState<CalculatorScreen> {
  String _expr = '';
  String _result = '';
  bool _error = false;
  bool _deg = true;
  double _ans = 0;
  int _mode = 0; // 0 scientific, 1 quadratic
  final List<(String, String)> _history = [];

  final _a = TextEditingController(), _b = TextEditingController(), _c = TextEditingController();
  List<String>? _roots;
  bool _quadError = false;

  @override
  void dispose() {
    _a.dispose();
    _b.dispose();
    _c.dispose();
    super.dispose();
  }

  String? _preview() {
    if (_expr.isEmpty) return null;
    try {
      return formatCalc(CalcEngine(degrees: _deg, ans: _ans).evaluate(_expr));
    } catch (_) {
      return null;
    }
  }

  void _press(String k) {
    HapticFeedback.selectionClick();
    setState(() {
      _error = false;
      switch (k) {
        case 'AC':
          _expr = '';
          _result = '';
          break;
        case 'DEL':
          if (_expr.isEmpty) break;
          // delete a whole function name at once ("sin(")
          final m = RegExp(r'(asin\(|acos\(|atan\(|sin\(|cos\(|tan\(|log\(|ln\(|Ans)$').firstMatch(_expr);
          _expr = m != null ? _expr.substring(0, m.start) : _expr.substring(0, _expr.length - 1);
          break;
        case '=':
          _equals();
          break;
        case 'sin':
        case 'cos':
        case 'tan':
        case 'asin':
        case 'acos':
        case 'atan':
        case 'ln':
        case 'log':
          _startFresh();
          _expr += '$k(';
          break;
        case 'x²':
          _continueFromResult();
          _expr += '^2';
          break;
        case '^':
        case '×':
        case '÷':
        case '+':
        case '−':
        case '!':
        case '%':
          _continueFromResult();
          _expr += k;
          break;
        default:
          _startFresh();
          _expr += k;
      }
    });
  }

  /// After "=", typing a number starts a new expression; typing an operator continues with Ans.
  void _startFresh() {
    if (_result.isNotEmpty) {
      _expr = '';
      _result = '';
    }
  }

  void _continueFromResult() {
    if (_result.isNotEmpty) {
      _expr = 'Ans';
      _result = '';
    }
  }

  void _equals() {
    if (_expr.isEmpty) return;
    try {
      final v = CalcEngine(degrees: _deg, ans: _ans).evaluate(_expr);
      _ans = v;
      _result = formatCalc(v);
      _history.insert(0, (_expr, _result));
      if (_history.length > 30) _history.removeLast();
    } on CalcError catch (e) {
      _error = true;
      _result = e.message;
    } catch (_) {
      _error = true;
      _result = 'Syntax ERROR';
    }
  }

  void _solve() {
    double? p(TextEditingController c) => double.tryParse(c.text.trim().replaceAll('−', '-'));
    final a = p(_a), b = p(_b), c = p(_c);
    setState(() {
      _quadError = false;
      _roots = null;
      if (a == null || b == null || c == null) {
        _quadError = true;
        return;
      }
      try {
        _roots = solveQuadratic(a, b, c);
      } catch (_) {
        _quadError = true;
      }
    });
  }

  void _showHistory() {
    final s = ref.read(stringsProvider);
    showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          padding: const EdgeInsets.all(Sp.s4),
          children: [
            Text(s('calc.history'), style: T.h2(ctx)),
            const SizedBox(height: Sp.s3),
            for (final h in _history)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(h.$1, textDirection: TextDirection.ltr, style: T.small(ctx)),
                trailing: Text('= ${h.$2}', textDirection: TextDirection.ltr, style: T.h3(ctx)),
                onTap: () {
                  Navigator.of(ctx).pop();
                  setState(() {
                    _expr = h.$1;
                    _result = '';
                  });
                },
              ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final preview = _result.isEmpty ? _preview() : null;

    return Scaffold(
      body: SafeArea(
        child: Column(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s2, Sp.s2, Sp.s4, 0),
            child: Row(children: [
              IconButton(icon: Icon(Icons.arrow_back_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
              Expanded(child: Text(s('tools.calculator'), style: T.h1(context))),
              if (_mode == 0 && _history.isNotEmpty)
                IconButton(icon: Icon(Icons.history_rounded, color: c.ink700), onPressed: _showHistory, tooltip: s('calc.history')),
            ]),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s2),
            child: Row(children: [
              MasarkChip(label: s('calc.basic'), selected: _mode == 0, onTap: () => setState(() => _mode = 0)),
              const SizedBox(width: 8),
              MasarkChip(label: s('calc.quad'), selected: _mode == 1, onTap: () => setState(() => _mode = 1)),
              const Spacer(),
              if (_mode == 0)
                MasarkChip(label: _deg ? 'DEG' : 'RAD', icon: Icons.swap_horiz_rounded, onTap: () => setState(() => _deg = !_deg)),
            ]),
          ),
          Expanded(child: _mode == 0 ? _scientific(context, preview) : _quadratic(context)),
        ]),
      ),
    );
  }

  Widget _scientific(BuildContext context, String? preview) {
    final c = context.c;
    const rows = [
      ['sin', 'cos', 'tan', '^', '√'],
      ['asin', 'acos', 'atan', 'ln', 'log'],
      ['(', ')', 'π', 'e', 'x²'],
      ['7', '8', '9', 'DEL', 'AC'],
      ['4', '5', '6', '×', '÷'],
      ['1', '2', '3', '+', '−'],
      ['0', '.', '%', 'Ans', '='],
    ];
    return Column(children: [
      Padding(
        padding: const EdgeInsets.symmetric(horizontal: Sp.s4),
        child: GlassCard(
          padding: const EdgeInsets.all(Sp.s4),
          child: Directionality(
            textDirection: TextDirection.ltr,
            child: Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                reverse: true,
                child: Text(_expr.isEmpty ? '0' : _expr, style: T.h2(context).copyWith(color: c.ink700)),
              ),
              const SizedBox(height: Sp.s2),
              AnimatedSwitcher(
                duration: Motion.fast,
                child: Text(
                  _result.isNotEmpty ? '= $_result' : (preview ?? ' '),
                  key: ValueKey('$_result$preview'),
                  style: (_result.isNotEmpty ? T.display(context) : T.h2(context)).copyWith(
                    color: _error ? c.bad : (_result.isNotEmpty ? c.accentStrong : c.ink300),
                  ),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ]),
          ),
        ),
      ),
      const SizedBox(height: Sp.s3),
      Expanded(
        child: Directionality(
          textDirection: TextDirection.ltr,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s3, 0, Sp.s3, Sp.s3),
            child: Column(children: [
              for (final row in rows)
                Expanded(
                  child: Row(children: [
                    for (final k in row) Expanded(child: _Key(label: k, onTap: () => _press(k))),
                  ]),
                ),
            ]),
          ),
        ),
      ),
    ]);
  }

  Widget _quadratic(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    Widget field(TextEditingController ctl, String label) => Expanded(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 4),
            child: TextField(
              controller: ctl,
              textAlign: TextAlign.center,
              keyboardType: const TextInputType.numberWithOptions(decimal: true, signed: true),
              style: T.h3(context),
              decoration: InputDecoration(
                labelText: label,
                filled: true,
                fillColor: c.card,
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(Rd.md)),
              ),
            ),
          ),
        );
    return ListView(padding: const EdgeInsets.all(Sp.s4), children: [
      Directionality(
        textDirection: TextDirection.ltr,
        child: Column(children: [
          Text('ax² + bx + c = 0', style: T.h2(context), textAlign: TextAlign.center),
          const SizedBox(height: Sp.s4),
          Row(children: [field(_a, 'a'), field(_b, 'b'), field(_c, 'c')]),
        ]),
      ),
      const SizedBox(height: Sp.s4),
      BrandButton(label: s('calc.solve'), icon: Icons.functions_rounded, onPressed: _solve),
      const SizedBox(height: Sp.s4),
      if (_quadError) Text(s('calc.error'), style: T.h3(context).copyWith(color: c.bad), textAlign: TextAlign.center),
      if (_roots != null)
        GlassCard(
          child: Directionality(
            textDirection: TextDirection.ltr,
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s('calc.roots'), style: T.small(context)),
              const SizedBox(height: Sp.s2),
              for (int i = 0; i < _roots!.length; i++)
                Text('x${_roots!.length > 1 ? i + 1 : ''} = ${_roots![i]}', style: T.h2(context).copyWith(color: c.accentStrong)),
            ]),
          ),
        ),
    ]);
  }
}

class _Key extends StatelessWidget {
  final String label;
  final VoidCallback onTap;
  const _Key({required this.label, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final isNum = RegExp(r'^[0-9.]$').hasMatch(label);
    final isEq = label == '=';
    final isClear = label == 'AC' || label == 'DEL';
    final isFn = RegExp(r'^[a-z]').hasMatch(label);
    return Padding(
      padding: const EdgeInsets.all(3.5),
      child: Material(
        color: isEq ? Colors.transparent : (isNum ? c.card : (isClear ? c.badBg : c.recessed)),
        borderRadius: BorderRadius.circular(16),
        child: InkWell(
          borderRadius: BorderRadius.circular(16),
          onTap: onTap,
          child: Ink(
            decoration: isEq ? BoxDecoration(gradient: c.gradientBrand, borderRadius: BorderRadius.circular(16)) : null,
            child: Center(
              child: Text(
                label,
                style: (isFn ? T.small(context) : T.h3(context)).copyWith(
                  color: isEq ? Colors.white : (isClear ? c.bad : (isNum ? c.ink900 : c.accentStrong)),
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
