import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/models.dart';
import '../../state/providers.dart';
import '../../widgets/visual.dart';
import '../../widgets/app_text_field.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';
import '../../widgets/voice_button.dart';

/// The website's two per-lecture tools (lecture-tools.js):
///   1) Notes & rules         - free text the student keeps for the lecture (auto-saved on close)
///   2) "Got it? Explain"     - the student teaches the lecture to an AI classmate, then gets a summary
Future<void> showNotesSheet(BuildContext context, {required String enrollmentId, required Lecture lecture}) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    enableDrag: false, // a swipe would close without the save-on-close below
    backgroundColor: Colors.transparent,
    builder: (_) => _NotesSheet(enrollmentId: enrollmentId, lecture: lecture),
  );
}

Future<void> showExplainSheet(BuildContext context, {required String enrollmentId, required Lecture lecture}) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    backgroundColor: Colors.transparent,
    builder: (_) => _ExplainSheet(enrollmentId: enrollmentId, lecture: lecture),
  );
}

// ------------------------------------------------------------------------------------- notes
class _NotesSheet extends ConsumerStatefulWidget {
  final String enrollmentId;
  final Lecture lecture;
  const _NotesSheet({required this.enrollmentId, required this.lecture});

  @override
  ConsumerState<_NotesSheet> createState() => _NotesSheetState();
}

class _NotesSheetState extends ConsumerState<_NotesSheet> {
  final _notes = TextEditingController();
  final _rules = TextEditingController();
  LectureNotes _saved = const LectureNotes();
  bool _loaded = false, _saving = false, _failed = false;

  @override
  void initState() {
    super.initState();
    _load();
    _notes.addListener(() => setState(() {}));
    _rules.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _notes.dispose();
    _rules.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final n = await ref.read(actionsProvider).getNotes(widget.enrollmentId, widget.lecture.id);
      if (!mounted) return;
      _notes.text = n.notes;
      _rules.text = n.rules;
      setState(() {
        _saved = n;
        _loaded = true;
      });
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    }
  }

  bool get _dirty => _loaded && (_notes.text != _saved.notes || _rules.text != _saved.rules);

  Future<bool> _save() async {
    if (!_dirty) return true;
    setState(() => _saving = true);
    try {
      await ref.read(actionsProvider).saveNotes(widget.enrollmentId, widget.lecture.id, _notes.text, _rules.text);
      if (mounted) setState(() => _saved = LectureNotes(notes: _notes.text, rules: _rules.text));
      return true;
    } catch (_) {
      return false;
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final status = !_loaded
        ? (_failed ? s('common.error') : s('common.loading'))
        : _saving
            ? s('lt.saving')
            : (_dirty ? s('lt.unsaved') : ((_saved.notes + _saved.rules).trim().isEmpty ? '' : s('lt.saved')));

    // closing with unsaved text saves it first, so nothing is ever lost
    return PopScope(
      canPop: !_dirty,
      onPopInvokedWithResult: (didPop, _) async {
        if (didPop) return;
        final ok = await _save();
        if (!context.mounted) return;
        if (ok) {
          Navigator.of(context).pop();
        } else {
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('lt.save_failed'))));
        }
      },
      child: SheetShell(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
          SheetHeader(icon: Icons.sticky_note_2_outlined, title: s('lt.notes_title'), subtitle: widget.lecture.title),
          const SizedBox(height: Sp.s4),
          if (!_loaded && !_failed) ...[
            const SkeletonBox(height: 120, radius: Rd.md),
            const SizedBox(height: Sp.s3),
            const SkeletonBox(height: 100, radius: Rd.md),
          ] else ...[
            AppTextField(controller: _notes, label: s('lt.notes_label'), hint: s('lt.notes_ph'), maxLines: 7, maxLength: 20000),
            AppTextField(controller: _rules, label: s('lt.rules_label'), hint: s('lt.rules_ph'), maxLines: 6, maxLength: 20000),
          ],
          Row(children: [
            Expanded(child: Text(status, style: T.tiny(context).copyWith(color: _dirty ? c.bad : c.ink500))),
            BrandButton(
              label: s('common.save'),
              block: false,
              small: true,
              loading: _saving,
              onPressed: _dirty && !_saving
                  ? () async {
                      final ok = await _save();
                      if (context.mounted) {
                        ScaffoldMessenger.of(context)
                            .showSnackBar(SnackBar(content: Text(ok ? s('lt.saved') : s('lt.save_failed'))));
                      }
                    }
                  : null,
            ),
          ]),
        ]),
      ),
    );
  }
}

// ------------------------------------------------------------------------------------- explain
class _ExplainSheet extends ConsumerStatefulWidget {
  final String enrollmentId;
  final Lecture lecture;
  const _ExplainSheet({required this.enrollmentId, required this.lecture});

  @override
  ConsumerState<_ExplainSheet> createState() => _ExplainSheetState();
}

class _ExplainSheetState extends ConsumerState<_ExplainSheet> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  List<ChatMsg>? _messages;
  String _summary = '';
  QuizInfo? _quiz; // the "test your understanding" quiz, once started
  bool _busy = false;

  String get _e => widget.enrollmentId;
  String get _l => widget.lecture.id;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final st = await ref.read(actionsProvider).getExplain(_e, _l);
      if (!mounted) return;
      setState(() {
        _messages = st.messages;
        _summary = st.summary;
        _quiz = st.quiz;
      });
    } catch (_) {
      if (mounted) setState(() => _messages = []);
    }
    _toBottom();
  }

  void _toBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(_scroll.position.maxScrollExtent, duration: Motion.base, curve: Motion.easeOut);
      }
    });
  }

  void _error(Object e) {
    final s = ref.read(stringsProvider);
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s(chatErrorKey(e)))));
  }

  Future<void> _send() async {
    final text = _input.text.trim();
    if (text.isEmpty || _busy) return;
    _input.clear();
    setState(() {
      _busy = true;
      _messages = [...?_messages, ChatMsg('user', text)];
    });
    _toBottom();
    try {
      final r = await ref.read(actionsProvider).explainSend(_e, _l, text);
      if (mounted) {
        setState(() {
          _messages = [...?_messages, ChatMsg('model', r.reply)];
          if (r.quiz != null) _quiz = r.quiz;
        });
        if (r.quiz?.done == true) HapticFeedback.mediumImpact();
      }
    } catch (e) {
      if (mounted) setState(() => _messages = [...?_messages]..removeLast());
      _input.text = text;
      _error(e);
    } finally {
      if (mounted) setState(() => _busy = false);
      _toBottom();
    }
  }

  /// The AI's explanations of this visit get their animation; the questions of its test do not.
  final _fresh = Set<ChatMsg>.identity();
  bool _draws(int i, ChatMsg m) {
    if (m.fromUser || m.content.length < 160 || _quiz != null) return _fresh.contains(m);
    if (i == (_messages?.length ?? 0) - 1) _fresh.add(m);
    return _fresh.contains(m);
  }

  /// "I finished explaining": questions from the student's own explanation, one at a time.
  Future<void> _startQuiz() async {
    final s = ref.read(stringsProvider);
    if (_busy) return;
    if (!(_messages ?? const []).any((m) => m.fromUser)) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('lt.need_chat'))));
      return;
    }
    FocusScope.of(context).unfocus();
    setState(() => _busy = true);
    _toBottom();
    try {
      final r = await ref.read(actionsProvider).explainStartQuiz(_e, _l);
      if (mounted) {
        setState(() {
          _messages = [...?_messages, ChatMsg('model', r.reply)];
          _quiz = r.quiz;
        });
      }
    } catch (e) {
      _error(e);
    } finally {
      if (mounted) setState(() => _busy = false);
      _toBottom();
    }
  }

  Future<void> _finish() async {
    final s = ref.read(stringsProvider);
    if (_busy) return;
    if (!(_messages ?? const []).any((m) => m.fromUser)) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('lt.need_chat'))));
      return;
    }
    setState(() => _busy = true);
    _toBottom();
    try {
      final sum = await ref.read(actionsProvider).explainSummary(_e, _l);
      if (mounted) setState(() => _summary = sum);
    } catch (e) {
      _error(e);
    } finally {
      if (mounted) setState(() => _busy = false);
      _toBottom();
    }
  }

  Future<void> _reset() async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('lt.reset')),
        content: Text(s('lt.reset_confirm')),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('common.confirm'))),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(actionsProvider).explainReset(_e, _l);
      if (mounted) {
        setState(() {
          _messages = [];
          _summary = '';
          _quiz = null;
        });
      }
    } catch (e) {
      _error(e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final msgs = _messages;
    final hasUser = (msgs ?? const []).any((m) => m.fromUser);
    final quiz = _quiz;
    final quizRunning = quiz?.running ?? false;

    return SheetShell(
      scroll: false,
      height: MediaQuery.of(context).size.height * 0.88,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        SheetHeader(
          icon: Icons.auto_awesome,
          title: s('lt.explain_title'),
          subtitle: widget.lecture.title,
          actions: [
            IconButton(
              tooltip: s('lt.reset'),
              onPressed: _busy || !hasUser ? null : _reset,
              icon: Icon(Icons.restart_alt_rounded, color: c.ink500),
            ),
          ],
        ),
        const SizedBox(height: Sp.s2),
        // the test's progress: "Question 2 of 4" + a bar
        AnimatedSize(
          duration: Motion.base,
          curve: Motion.easeOut,
          child: quiz == null
              ? const SizedBox(width: double.infinity)
              : Padding(
                  padding: const EdgeInsets.only(bottom: Sp.s2),
                  child: _QuizProgress(quiz: quiz, s: s),
                ),
        ),
        Expanded(
          child: msgs == null
              ? const Column(children: [SkeletonBox(height: 90, radius: 18)])
              : ListView(
                  controller: _scroll,
                  children: [
                    ChatBubble(text: s('lt.explain_intro'), fromUser: false),
                    for (int i = 0; i < msgs.length; i++) ...[
                      _AppearOnce(
                        key: ValueKey('m$i'),
                        child: ChatBubble(text: msgs[i].content, fromUser: msgs[i].fromUser),
                      ),
                      if (_draws(i, msgs[i])) VisualFor(msgs[i].content, margin: const EdgeInsets.only(bottom: Sp.s4)),
                    ],
                    if (_summary.isNotEmpty)
                      Container(
                        margin: const EdgeInsets.only(bottom: Sp.s3),
                        padding: const EdgeInsets.all(Sp.s4),
                        decoration: BoxDecoration(
                          color: c.recessed,
                          borderRadius: BorderRadius.circular(Rd.md),
                          border: Border.all(color: c.accent.withAlpha(120)),
                        ),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            Icon(Icons.summarize_rounded, color: c.accentStrong, size: 20),
                            const SizedBox(width: 6),
                            Text(s('lt.summary_title'), style: T.h3(context).copyWith(color: c.accentStrong)),
                          ]),
                          const SizedBox(height: Sp.s2),
                          RichAiText(_summary),
                        ]),
                      ),
                    if (_busy) const TypingDots(),
                  ],
                ),
        ),
        const SizedBox(height: Sp.s2),
        // phase buttons: explaining -> "I finished, test me"; test done -> summary / test again
        if (!quizRunning)
          Wrap(spacing: Sp.s2, runSpacing: Sp.s2, children: [
            if (quiz == null)
              BrandButton(
                label: s('lt.start_quiz'),
                icon: Icons.quiz_outlined,
                small: true,
                block: false,
                onPressed: _busy || !hasUser ? null : _startQuiz,
              )
            else ...[
              BrandButton(
                label: s('lt.finish'),
                icon: Icons.summarize_outlined,
                small: true,
                block: false,
                onPressed: _busy ? null : _finish,
              ),
              BrandButton(
                label: s('lt.quiz_again'),
                icon: Icons.replay_rounded,
                kind: BrandButtonKind.outline,
                small: true,
                block: false,
                onPressed: _busy ? null : _startQuiz,
              ),
            ],
          ]),
        const SizedBox(height: Sp.s2),
        ChatInput(
          controller: _input,
          hint: quizRunning ? s('lt.answer_ph') : s('lt.explain_ph'),
          busy: _busy,
          onSend: _send,
          maxLength: 4000,
          leading: VoiceButton(
              controller: _input, subjectSlug: widget.lecture.subjectSlug, subjectName: widget.lecture.lessonName ?? ''),
        ),
      ]),
    );
  }
}

class _QuizProgress extends StatelessWidget {
  final QuizInfo quiz;
  final S s;
  const _QuizProgress({required this.quiz, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final done = quiz.done;
    final current = done ? quiz.total : (quiz.index + 1).clamp(1, quiz.total);
    final scoreText = quiz.score % 1 == 0 ? quiz.score.toInt().toString() : quiz.score.toStringAsFixed(1);
    return Container(
      padding: const EdgeInsets.fromLTRB(Sp.s3, Sp.s2, Sp.s3, Sp.s3),
      decoration: BoxDecoration(
        color: done ? c.goodBg : c.recessed,
        borderRadius: BorderRadius.circular(Rd.md),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Icon(done ? Icons.emoji_events_rounded : Icons.quiz_outlined, size: 18, color: done ? c.good : c.accentStrong),
          const SizedBox(width: 6),
          Expanded(
            child: Text(
              done
                  ? s('lt.quiz_score', {'score': scoreText, 'total': '${quiz.total}'})
                  : s('lt.quiz_progress', {'n': '$current', 'total': '${quiz.total}'}),
              style: T.small(context).copyWith(color: done ? c.good : c.ink700, fontWeight: FontWeight.w800),
            ),
          ),
        ]),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(Rd.pill),
          child: TweenAnimationBuilder<double>(
            tween: Tween(end: quiz.total == 0 ? 0 : (done ? quiz.score / quiz.total : quiz.index / quiz.total)),
            duration: Motion.slow,
            curve: Motion.easeOut,
            builder: (_, v, __) => LinearProgressIndicator(
              value: v.clamp(0.0, 1.0),
              minHeight: 6,
              backgroundColor: c.card,
              valueColor: AlwaysStoppedAnimation(done ? c.good : c.accent),
            ),
          ),
        ),
      ]),
    );
  }
}

/// New chat bubbles slide up and fade in once (old ones are already in place).
class _AppearOnce extends StatefulWidget {
  final Widget child;
  const _AppearOnce({super.key, required this.child});

  @override
  State<_AppearOnce> createState() => _AppearOnceState();
}

class _AppearOnceState extends State<_AppearOnce> with SingleTickerProviderStateMixin {
  late final AnimationController _a = AnimationController(vsync: this, duration: Motion.base)..forward();

  @override
  void dispose() {
    _a.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = CurvedAnimation(parent: _a, curve: Motion.easeOut);
    return FadeTransition(
      opacity: t,
      child: SlideTransition(position: Tween(begin: const Offset(0, 0.15), end: Offset.zero).animate(t), child: widget.child),
    );
  }
}

/// The two tool buttons shown on every lecture card (a dot marks saved content).
class LectureToolButtons extends StatelessWidget {
  final String enrollmentId;
  final Lecture lecture;
  final String notesLabel, explainLabel;
  const LectureToolButtons({
    super.key,
    required this.enrollmentId,
    required this.lecture,
    required this.notesLabel,
    required this.explainLabel,
  });

  @override
  Widget build(BuildContext context) {
    return Row(children: [
      Expanded(
        child: _ToolButton(
          icon: Icons.sticky_note_2_outlined,
          label: notesLabel,
          dot: lecture.hasNotes,
          onTap: () => showNotesSheet(context, enrollmentId: enrollmentId, lecture: lecture),
        ),
      ),
      const SizedBox(width: Sp.s2),
      Expanded(
        child: _ToolButton(
          icon: Icons.auto_awesome,
          label: explainLabel,
          dot: lecture.hasExplain,
          onTap: () => showExplainSheet(context, enrollmentId: enrollmentId, lecture: lecture),
        ),
      ),
    ]);
  }
}

class _ToolButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final bool dot;
  final VoidCallback onTap;
  const _ToolButton({required this.icon, required this.label, required this.dot, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Material(
      color: c.recessed,
      borderRadius: BorderRadius.circular(14),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 9),
          child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            Icon(icon, size: 17, color: c.accentStrong),
            const SizedBox(width: 6),
            Flexible(
              child: Text(label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
            ),
            if (dot) ...[
              const SizedBox(width: 6),
              Container(width: 7, height: 7, decoration: BoxDecoration(color: c.accent, shape: BoxShape.circle)),
            ],
          ]),
        ),
      ),
    );
  }
}
