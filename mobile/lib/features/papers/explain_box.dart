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

/// Which explanations are open, so switching the language keeps them open.
final _openProvider = StateProvider.autoDispose.family<bool, (String, String)>((ref, k) => false);

/// "Explain it to me": the mistake, the idea from zero, how to do every operation, the solution step by
/// step. [lang] is a key of kExplainNames.
class ExplainBox extends ConsumerStatefulWidget {
  final String paperId, itemKey, lang;
  const ExplainBox({super.key, required this.paperId, required this.itemKey, required this.lang});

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
    Widget part(IconData icon, String title, Widget body, {Color? color}) => Padding(
          padding: const EdgeInsets.only(bottom: Sp.s4),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Icon(icon, size: 19, color: color ?? c.accentStrong),
              const SizedBox(width: 6),
              Expanded(child: Text(title, style: T.h3(context).copyWith(color: color ?? c.accentStrong))),
            ]),
            const SizedBox(height: 6),
            body,
          ]),
        );
    Widget list(List<String> rows) => Column(children: [
      for (int i = 0; i < rows.length; i++)
        Padding(
          padding: const EdgeInsets.only(bottom: Sp.s3),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            CircleAvatar(
                radius: 12,
                backgroundColor: c.recessed,
                child: Text('${i + 1}', style: T.tiny(context).copyWith(color: c.accentStrong))),
            const SizedBox(width: Sp.s3),
            Expanded(child: RichAiText(rows[i], board: true)),
          ]),
        ),
    ]);
    return Directionality(
      textDirection: widget.lang == 'en' ? TextDirection.ltr : TextDirection.rtl,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        part(Icons.error_outline_rounded, s('exp.wrong'), RichAiText(e.wrong, board: true), color: c.bad),
        part(Icons.lightbulb_outline_rounded, s('exp.idea'), RichAiText(e.idea, board: true)),
        if (e.how.isNotEmpty) part(Icons.handyman_outlined, s('exp.how'), list(e.how)),
        part(
          Icons.format_list_numbered_rounded,
          s('exp.steps'),
          list(e.steps),
        ),
        if (e.answer.isNotEmpty) part(Icons.check_circle_outline_rounded, s('exp.answer'), RichAiText(e.answer, board: true), color: c.good),
        if (e.remember.isNotEmpty)
          Container(
            padding: const EdgeInsets.all(Sp.s3),
            decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
            child: part(Icons.push_pin_outlined, s('exp.remember'), RichAiText(e.remember, board: true)),
          ),
        const SizedBox(height: Sp.s2),
        Text(s('exp.note'), style: T.tiny(context)),
      ]),
    );
  }
}
