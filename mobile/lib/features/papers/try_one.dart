import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart';
import '../../widgets/math_text.dart';

/// "Try one like it": right after an explanation, one new question on the same point. Wrong the first time brings a
/// hint and another go, wrong again the full solution.
class TryOne extends ConsumerStatefulWidget {
  final String paperId, itemKey;
  const TryOne({super.key, required this.paperId, required this.itemKey});

  @override
  ConsumerState<TryOne> createState() => _TryOneState();
}

class _TryOneState extends ConsumerState<TryOne> {
  SimilarQuestion? _q;
  bool _busy = false;
  String? _error;
  final _answer = TextEditingController();

  @override
  void dispose() {
    _answer.dispose();
    super.dispose();
  }

  Future<void> _run(Future<SimilarQuestion> Function(StudyHelpActions a) work) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final q = await work(ref.read(studyHelpProvider));
      if (!mounted) return;
      if (q.tries > 0) q.right ? HapticFeedback.mediumImpact() : HapticFeedback.lightImpact();
      setState(() => _q = q);
    } catch (e) {
      if (mounted) setState(() => _error = chatErrorKey(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _start() {
    _answer.clear();
    _run((a) => a.similar(widget.paperId, widget.itemKey));
  }

  void _send(String text) {
    FocusScope.of(context).unfocus();
    _run((a) => a.answerSimilar(_q!.id, text));
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final q = _q;
    Widget text(String t, {TextStyle? style}) =>
        MathText(t, textDirection: directionOf(t, context), style: style ?? T.body(context).copyWith(height: 1.7));

    Widget note(IconData icon, String title, Color color, Color back, [Widget? body]) => Container(
          margin: const EdgeInsets.only(top: Sp.s3),
          padding: const EdgeInsets.all(Sp.s3),
          decoration: BoxDecoration(color: back, borderRadius: BorderRadius.circular(Rd.md)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Icon(icon, size: 20, color: color),
              const SizedBox(width: 7),
              Expanded(child: Text(title, style: T.h3(context).copyWith(color: color))),
            ]),
            if (body != null) ...[const SizedBox(height: 6), body],
          ]),
        );

    return Container(
      margin: const EdgeInsets.only(top: Sp.s3),
      padding: const EdgeInsets.all(Sp.s4),
      decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(Rd.lg), border: Border.all(color: c.accentStrong.withValues(alpha: 0.45))),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Icon(Icons.flag_rounded, color: c.accentStrong),
          const SizedBox(width: Sp.s2),
          Expanded(child: Text(s('try.title'), style: T.h3(context))),
        ]),
        const SizedBox(height: 4),
        if (q == null) ...[
          Text(s('try.text'), style: T.small(context).copyWith(height: 1.5)),
          const SizedBox(height: Sp.s3),
          BrandButton(label: s(_busy ? 'try.writing' : 'try.start'), small: true, loading: _busy, onPressed: _busy ? null : _start),
        ] else ...[
          const SizedBox(height: Sp.s2),
          text(q.question, style: T.body(context).copyWith(fontSize: 16, fontWeight: FontWeight.w700, height: 1.7)),
          if (!q.done && q.tries > 0)
            note(Icons.lightbulb_outline_rounded, s('try.again'), c.accentStrong, c.recessed, q.hint.isEmpty ? null : text(q.hint)),
          if (!q.done) ...[
            const SizedBox(height: Sp.s3),
            TextField(
                controller: _answer,
                enabled: !_busy,
                minLines: 2,
                maxLines: 6,
                maxLength: 2000,
                onChanged: (_) => setState(() {}),
                decoration: InputDecoration(hintText: s('rev.answer_hint'), counterText: '')),
            const SizedBox(height: Sp.s3),
            BrandButton(
                label: s('rev.check'),
                icon: Icons.check_rounded,
                small: true,
                loading: _busy,
                onPressed: _busy || _answer.text.trim().isEmpty ? null : () => _send(_answer.text.trim())),
            TextButton(onPressed: _busy ? null : () => _send(''), child: Text(s('tr.dont_know'))),
          ] else ...[
            q.right
                ? note(Icons.verified_rounded, s('try.right'), c.good, c.goodBg)
                : note(Icons.menu_book_rounded, s('try.solution'), c.accentStrong, c.recessed,
                    Directionality(
                        textDirection: directionOf(q.solution, context), child: RichAiText(q.solution, board: true, large: true))),
            const SizedBox(height: Sp.s3),
            BrandButton(
                label: s('try.another'), kind: BrandButtonKind.ghost, small: true, loading: _busy, onPressed: _busy ? null : _start),
          ],
        ],
        if (_error != null)
          Padding(
              padding: const EdgeInsets.only(top: Sp.s2),
              child: Text(s(_error!), style: T.small(context).copyWith(color: c.bad))),
      ]),
    );
  }
}
