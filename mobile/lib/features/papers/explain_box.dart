import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart';
import '../../widgets/math_text.dart';
import '../../widgets/visual.dart';
import 'try_one.dart';

/// Which explanations are open, so switching the language keeps them open.
final _openProvider = StateProvider.autoDispose.family<bool, (String, String)>((ref, k) => false);

/// "Explain it to me": the mistake, the idea from zero, how to do every operation, the solution step by
/// step. [lang] is a key of kExplainNames.
class ExplainBox extends ConsumerStatefulWidget {
  final String paperId, itemKey, lang, subject;
  const ExplainBox({super.key, required this.paperId, required this.itemKey, required this.lang, this.subject = ''});

  @override
  ConsumerState<ExplainBox> createState() => _ExplainBoxState();
}

class _ExplainBoxState extends ConsumerState<ExplainBox> {
  Explanation? _e;
  String? _error;
  bool _busy = false;

  (String, String) get _k => (widget.paperId, widget.itemKey);

  @override
  void initState() {
    super.initState();
    if (ref.read(_openProvider(_k))) _load();
  }

  Future<void> _load() async {
    if (_busy || _e != null) return;
    _busy = true;
    if (_error != null) setState(() => _error = null);
    try {
      final e = await ref.read(studyHelpProvider).explain(widget.paperId, widget.itemKey, widget.lang);
      if (mounted) setState(() => _e = e);
    } catch (e) {
      if (mounted) setState(() => _error = chatErrorKey(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final open = ref.watch(_openProvider(_k));
    final e = _e;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      BrandButton(
          label: s(open ? 'pap.explain_close' : 'pap.explain'),
          icon: open ? Icons.expand_less_rounded : Icons.school_rounded,
          kind: BrandButtonKind.ghost,
          small: true,
          onPressed: () {
            ref.read(_openProvider(_k).notifier).state = !open;
            if (!open) _load();
          }),
      if (open)
        Padding(
          padding: const EdgeInsets.only(top: Sp.s3),
          child: e != null
              ? _text(e, c)
              : _error != null
                  ? Row(children: [
                      Expanded(child: Text(s(_error!), style: T.small(context).copyWith(color: c.bad))),
                      TextButton(onPressed: _load, child: Text(s('common.retry'))),
                    ])
                  : Row(children: [
                      SizedBox(
                          width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2.2, color: c.accent)),
                      const SizedBox(width: Sp.s3),
                      Expanded(child: Text(s('pap.explaining'), style: T.small(context))),
                    ]),
        ),
    ]);
  }

  Widget _text(Explanation e, MasarkColors c) {
    final s = S(widget.lang == 'en' ? 'en' : 'ar'); // the headings follow the explanation, not the app
    Widget title(IconData icon, String text, Color color) => Padding(
          padding: const EdgeInsets.only(bottom: Sp.s2),
          child: Row(children: [
            Icon(icon, size: 20, color: color),
            const SizedBox(width: 7),
            Expanded(child: Text(text, style: T.h3(context).copyWith(color: color))),
          ]),
        );
    Widget talk(String text) => RichAiText(text, board: true, large: true);

    /// A short note that should catch the eye: the mistake, the answer, what to remember.
    Widget note(IconData icon, String head, String text, Color color, Color back) => Container(
          margin: const EdgeInsets.only(bottom: Sp.s4),
          padding: const EdgeInsets.fromLTRB(Sp.s3, Sp.s3, Sp.s3, Sp.s3),
          decoration: BoxDecoration(
              color: back,
              borderRadius: BorderRadius.circular(Rd.md),
              border: Border.all(color: color.withValues(alpha: 0.35))),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [title(icon, head, color), talk(text)]),
        );

    return Directionality(
      textDirection: widget.lang == 'en' ? TextDirection.ltr : TextDirection.rtl,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        note(Icons.error_outline_rounded, s('exp.wrong'), e.wrong, c.bad, c.badBg),
        title(Icons.lightbulb_outline_rounded, s('exp.idea'), c.accentStrong),
        talk(e.idea),
        VisualFor([e.idea, ...e.steps, e.answer].where((x) => x.isNotEmpty).join('\n'), subject: widget.subject, lang: widget.lang),
        const SizedBox(height: Sp.s4),
        if (e.how.isNotEmpty) ...[
          title(Icons.handyman_outlined, s('exp.how'), c.accentStrong),
          for (int i = 0; i < e.how.length; i++) _Skill(e.how[i], open: i == 0),
          const SizedBox(height: Sp.s3),
        ],
        title(Icons.format_list_numbered_rounded, s('exp.steps'), c.accentStrong),
        for (int i = 0; i < e.steps.length; i++)
          _Step(n: i + 1, label: s('exp.step_n', {'n': '${i + 1}', 'of': '${e.steps.length}'}), last: i == e.steps.length - 1, child: talk(e.steps[i])),
        const SizedBox(height: Sp.s2),
        if (e.answer.isNotEmpty) note(Icons.check_circle_outline_rounded, s('exp.answer'), e.answer, c.good, c.goodBg),
        if (e.remember.isNotEmpty)
          note(Icons.push_pin_outlined, s('exp.remember'), e.remember, c.accentStrong, c.recessed),
        Text(s('exp.note'), style: T.tiny(context)),
        TryOne(paperId: widget.paperId, itemKey: widget.itemKey),
      ]),
    );
  }
}

/// One step: its number on the line that leads to the next one, the board across the whole width, the talk under it.
class _Step extends StatelessWidget {
  final int n;
  final String label;
  final bool last;
  final Widget child;
  const _Step({required this.n, required this.label, required this.last, required this.child});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Container(
      padding: EdgeInsets.only(top: n == 1 ? 0 : Sp.s3, bottom: Sp.s3),
      decoration: BoxDecoration(border: last ? null : Border(bottom: BorderSide(color: c.border))),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          CircleAvatar(
              radius: 13,
              backgroundColor: c.accentStrong,
              child: Text('$n',
                  textScaler: TextScaler.noScaling,
                  style: T.tiny(context).copyWith(color: c.isDark ? Colors.black : Colors.white, fontWeight: FontWeight.w800))),
          const SizedBox(width: Sp.s2),
          Text(label, style: T.small(context).copyWith(fontWeight: FontWeight.w700)),
        ]),
        const SizedBox(height: 2),
        child,
      ]),
    );
  }
}

/// "How do I integrate a constant?": the question is always in sight, its answer opens with a tap, so the page is not a wall.
class _Skill extends StatefulWidget {
  final String text; // the first line is the question
  final bool open;
  const _Skill(this.text, {required this.open});

  @override
  State<_Skill> createState() => _SkillState();
}

class _SkillState extends State<_Skill> {
  late bool _open = widget.open;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    var cut = widget.text.indexOf('\n');
    final ask = widget.text.indexOf(RegExp('[؟?]'));
    if (ask > 0 && (cut < 0 || ask < cut)) cut = ask + 1; // "How...? Like this: ..." in one line
    final head = (cut < 0 ? widget.text : widget.text.substring(0, cut)).replaceAll('**', '').trim();
    final body = cut < 0 ? '' : widget.text.substring(cut).replaceFirst(RegExp(r'^[*\s]+'), '');
    return Container(
      margin: const EdgeInsets.only(bottom: Sp.s2),
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(borderRadius: BorderRadius.circular(Rd.md), border: Border.all(color: c.border)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Semantics(
          button: true,
          expanded: body.isEmpty ? null : _open,
          child: InkWell(
            onTap: body.isEmpty ? null : () => setState(() => _open = !_open),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: Sp.s3, vertical: 12),
              child: Row(children: [
                Expanded(child: MathText(head, style: T.body(context).copyWith(fontSize: 16, fontWeight: FontWeight.w800, height: 1.5))),
                if (body.isNotEmpty)
                  Icon(_open ? Icons.expand_less_rounded : Icons.expand_more_rounded, color: c.accentStrong),
              ]),
            ),
          ),
        ),
        if (_open && body.isNotEmpty)
          Padding(
              padding: const EdgeInsets.fromLTRB(Sp.s3, 0, Sp.s3, Sp.s3), child: RichAiText(body, board: true, large: true)),
      ]),
    );
  }
}
