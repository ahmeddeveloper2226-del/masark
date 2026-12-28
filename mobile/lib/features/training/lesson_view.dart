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
import '../../widgets/visual.dart';

/// A lesson from zero, one small part on the screen at a time. After a part: a tiny question, "explain it simpler", and on.
/// The session can still be writing its later parts while the first ones are read.
class LessonView extends ConsumerStatefulWidget {
  final TrainingSession session;
  final VoidCallback onDone; // to the questions
  final void Function(int part, String text) onSimpler;
  const LessonView({super.key, required this.session, required this.onDone, required this.onSimpler});

  @override
  ConsumerState<LessonView> createState() => _LessonViewState();
}

class _LessonViewState extends ConsumerState<LessonView> {
  int _i = 0;
  bool _answer = false, _busy = false;
  final _scroll = ScrollController(), _again = GlobalKey();

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  void _go(int i) {
    HapticFeedback.selectionClick();
    setState(() {
      _i = i;
      _answer = false;
    });
    if (_scroll.hasClients) _scroll.jumpTo(0);
  }

  Future<void> _simpler() async {
    final s = ref.read(stringsProvider), part = _i;
    setState(() => _busy = true);
    try {
      widget.onSimpler(part, await ref.read(studyHelpProvider).simpler(widget.session.id, part));
      WidgetsBinding.instance.addPostFrameCallback((_) {
        final at = _again.currentContext;
        if (at != null && at.mounted && part == _i) Scrollable.ensureVisible(at, duration: const Duration(milliseconds: 350), alignment: 0.05);
      });
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s(chatErrorKey(e)))));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _text(String text) => Directionality(textDirection: directionOf(text, context), child: RichAiText(text, board: true, large: true));

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider), c = context.c, x = widget.session;
    final waits = _i >= x.parts.length; // the next part is still being written
    final part = waits ? null : x.parts[_i];
    final last = _i + 1 >= x.parts.length && !x.lessonWriting;
    return Column(children: [
      Padding(
        padding: const EdgeInsets.symmetric(horizontal: Sp.s4),
        child: Row(children: [
          Expanded(
            child: Row(children: [
              for (int k = 0; k < x.parts.length + (x.lessonWriting ? 1 : 0); k++)
                Expanded(
                  child: Container(
                    height: 6,
                    margin: const EdgeInsetsDirectional.only(end: 4),
                    decoration: BoxDecoration(
                        color: k < _i ? c.accent : (k == _i ? c.accent.withAlpha(140) : c.recessed), borderRadius: BorderRadius.circular(Rd.pill)),
                  ),
                ),
            ]),
          ),
          TextButton(onPressed: widget.onDone, child: Text(s('les.skip'))),
        ]),
      ),
      Expanded(
        child: ListView(controller: _scroll, padding: const EdgeInsets.all(Sp.s4), children: [
          if (part == null)
            Padding(
              padding: const EdgeInsets.only(top: 80),
              child: Column(children: [
                SizedBox(width: 30, height: 30, child: CircularProgressIndicator(strokeWidth: 2.6, color: c.accent)),
                const SizedBox(height: Sp.s4),
                Text(s('les.next_coming'), style: T.muted(context), textAlign: TextAlign.center),
              ]),
            )
          else ...[
            MathText(part.title, textDirection: directionOf(part.title, context), style: T.h2(context).copyWith(height: 1.5)),
            const SizedBox(height: Sp.s3),
            _text(part.text),
            VisualFor(part.text, subject: x.subjectSlug, session: x.id),
            if (part.simpler.isNotEmpty) ...[
              const SizedBox(height: Sp.s4),
              Container(
                key: _again,
                padding: const EdgeInsets.all(Sp.s4),
                decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.lg)),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Text(s('les.another_way'), style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
                  const SizedBox(height: Sp.s2),
                  _text(part.simpler),
                  VisualFor(part.simpler, subject: x.subjectSlug, margin: const EdgeInsets.only(top: Sp.s4)),
                ]),
              ),
            ],
            if (part.ask.isNotEmpty) ...[
              const SizedBox(height: Sp.s5),
              Container(
                padding: const EdgeInsets.all(Sp.s4),
                decoration: BoxDecoration(border: Border.all(color: c.accent.withAlpha(110), width: 1.4), borderRadius: BorderRadius.circular(Rd.lg)),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Text(s('les.try'), style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
                  const SizedBox(height: Sp.s2),
                  MathText(part.ask, textDirection: directionOf(part.ask, context), style: T.h3(context).copyWith(height: 1.6)),
                  const SizedBox(height: Sp.s2),
                  if (_answer)
                    _text(part.answer)
                  else
                    Align(
                        alignment: AlignmentDirectional.centerStart,
                        child: TextButton(onPressed: () => setState(() => _answer = true), child: Text(s('les.show_answer')))),
                ]),
              ),
            ],
          ],
        ]),
      ),
      if (part != null)
        Padding(
          padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s3),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            BrandButton(
                label: s(last ? 'les.to_questions' : 'les.got_it'),
                icon: last ? Icons.edit_rounded : Icons.check_rounded,
                onPressed: last ? widget.onDone : () => _go(_i + 1)),
            Wrap(alignment: WrapAlignment.center, spacing: Sp.s2, children: [
              if (_i > 0) TextButton(onPressed: () => _go(_i - 1), child: Text(s('les.back'))),
              if (part.simpler.isEmpty)
                TextButton.icon(
                    onPressed: _busy ? null : _simpler,
                    icon: _busy
                        ? SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: c.accent))
                        : const Icon(Icons.replay_rounded, size: 18),
                    label: Text(s(_busy ? 'les.thinking' : 'les.simpler'))),
            ]),
          ]),
        )
      else if (_i > 0)
        Padding(padding: const EdgeInsets.only(bottom: Sp.s3), child: TextButton(onPressed: () => _go(_i - 1), child: Text(s('les.back')))),
    ]);
  }
}
