import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/social.dart' show GradeResult;
import '../../data/models/study_help.dart';
import '../../state/class_providers.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/math_text.dart';
import '../../widgets/visual.dart';
import '../../widgets/voice_button.dart';
import '../academic/academic_screen.dart' show StatusPill;
import '../review/review_screen.dart' show ScoreRing, VerdictCard;
import 'lesson_view.dart';

/// A training session (lesson, then questions corrected one by one) or a re-check (new questions, no
/// help, the result at the end). An unfinished session carries on where it stopped.
class SessionScreen extends ConsumerStatefulWidget {
  final String topicId, topicName, kind; // training | recheck | mock (topicId = the subject)
  final String? taskId; // a session the teacher set up
  const SessionScreen({super.key, required this.topicId, required this.topicName, required this.kind, this.taskId});

  @override
  ConsumerState<SessionScreen> createState() => _SessionScreenState();
}

class _SessionScreenState extends ConsumerState<SessionScreen> {
  TrainingSession? _x;
  int _i = 0; // the question on screen
  bool _busy = false, _hint = false, _spoken = false, _lesson = true, _result = false, _reading = false;
  Timer? _poll;
  int _missed = 0; // looks for news that failed, one after another
  String? _error;
  final _answer = TextEditingController();

  @override
  void initState() {
    super.initState();
    _start();
  }

  @override
  void dispose() {
    _poll?.cancel();
    _answer.dispose();
    super.dispose();
  }

  /// A lesson and its questions are written while the student already reads: look every few seconds how far they are.
  void _watch() {
    _poll?.cancel();
    if (_x?.writing != true) return;
    _poll = Timer(const Duration(seconds: 4), () async {
      try {
        final x = await ref.read(studyHelpProvider).session(_x!.id);
        _missed = 0;
        if (mounted) setState(() => _x = x);
      } catch (_) {
        if (++_missed > 8 && mounted) return setState(() => _error = 'common.offline');
      }
      if (mounted) _watch();
    });
  }

  Future<void> _start() async {
    if (_error != null) setState(() => _error = null);
    try {
      final task = widget.taskId;
      final x = widget.kind == 'mock'
          ? await ref.read(studyHelpProvider).startMock(widget.topicId)
          : task == null
          ? await ref.read(studyHelpProvider).startTraining(widget.topicId, widget.kind)
          : await ref.read(classActionsProvider).startSession(task);
      if (mounted) {
        setState(() {
          _x = x;
          _i = x.answered;
          _lesson = x.answered == 0;
          _result = x.done;
          _reading = !x.done && x.answered == 0 && (x.parts.isNotEmpty || x.lessonWriting);
          _missed = 0;
        });
        _watch();
      }
    } catch (e) {
      if (mounted) setState(() => _error = chatErrorKey(e));
    }
  }

  Future<void> _send(String text) async {
    final s = ref.read(stringsProvider);
    if (_busy) return;
    FocusScope.of(context).unfocus();
    setState(() => _busy = true);
    try {
      final x = await ref.read(studyHelpProvider).answer(_x!.id, _i, text, _spoken && text.isNotEmpty);
      HapticFeedback.lightImpact();
      if (!mounted) return;
      setState(() => _x = x);
      if (x.done && widget.taskId != null) ref.read(classActionsProvider).sessionDone();
      if (x.isRecheck) _next(); // nothing is corrected before the end
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s(chatErrorKey(e)))));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _next() {
    _answer.clear();
    if (_i + 1 >= _x!.total) HapticFeedback.mediumImpact();
    setState(() {
      _hint = _spoken = false;
      _lesson = false;
      if (_i + 1 < _x!.total) {
        _i++;
      } else {
        _result = true;
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final x = _x;
    return Scaffold(
      body: SafeArea(
        child: Column(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s2, Sp.s2, Sp.s4, Sp.s2),
            child: Row(children: [
              IconButton(
                  tooltip: s('common.close'),
                  icon: Icon(Icons.close_rounded, color: c.ink900),
                  onPressed: () => Navigator.of(context).pop()),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(s(switch (widget.kind) { 'mock' => 'ex.mock', 'recheck' => 'aca.kind_reassessment', _ => 'aca.kind_training' }),
                      style: T.tiny(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
                  Text(widget.topicName, style: T.h3(context), maxLines: 1, overflow: TextOverflow.ellipsis),
                ]),
              ),
            ]),
          ),
          Expanded(
            child: _error != null
                ? ListView(padding: const EdgeInsets.all(Sp.s4), children: [
                    StateCard(
                        icon: Icons.cloud_off_rounded,
                        title: s('tr.not_ready'),
                        text: s(_error!),
                        actionLabel: s('common.retry'),
                        onAction: _start),
                  ])
                : x == null
                    ? _preparing(s, c)
                    : _result
                        ? _done(x, s, c)
                        : _reading && x.parts.isNotEmpty
                            ? LessonView(
                                session: x,
                                onDone: () => setState(() => _reading = _lesson = false),
                                onSimpler: (i, text) => setState(() => _x = _x!.withSimpler(i, text)))
                            : _reading && x.lessonWriting
                                ? _preparing(s, c, 'les.preparing')
                                : _i < x.questions.length
                                    ? _question(x, s, c)
                                    : x.questionsState == 'writing'
                                        ? _preparing(s, c, 'les.questions_coming')
                                        : ListView(padding: const EdgeInsets.all(Sp.s4), children: [
                                            StateCard(
                                                icon: Icons.refresh_rounded,
                                                title: s('tr.not_ready'),
                                                text: s('les.failed'),
                                                actionLabel: s('common.retry'),
                                                onAction: _start),
                                          ]),
          ),
        ]),
      ),
    );
  }

  Widget _preparing(S s, MasarkColors c, [String? what]) => Center(
        child: Padding(
          padding: const EdgeInsets.all(Sp.s5),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            SizedBox(width: 30, height: 30, child: CircularProgressIndicator(strokeWidth: 2.6, color: c.accent)),
            const SizedBox(height: Sp.s4),
            Text(s(what ?? (widget.kind == 'mock' ? 'ex.preparing' : 'tr.preparing')), style: T.muted(context), textAlign: TextAlign.center),
          ]),
        ),
      );

  Widget _question(TrainingSession x, S s, MasarkColors c) {
    final q = x.questions[_i];
    final answered = q.verdict != null;
    return ListView(key: ValueKey(_i), padding: const EdgeInsets.all(Sp.s4), children: [
      Row(children: [
        for (int k = 0; k < x.total; k++)
          Expanded(
            child: Container(
              height: 6,
              margin: const EdgeInsets.symmetric(horizontal: 3),
              decoration: BoxDecoration(
                  color: k < _i ? c.accent : (k == _i ? c.accent.withAlpha(140) : c.recessed),
                  borderRadius: BorderRadius.circular(Rd.pill)),
            ),
          ),
      ]),
      const SizedBox(height: Sp.s4),
      if (x.parts.isNotEmpty) ...[
        OutlinedButton.icon(
            onPressed: () => setState(() => _reading = true), icon: const Icon(Icons.menu_book_rounded, size: 20), label: Text(s('les.read_again'))),
        const SizedBox(height: Sp.s4),
      ] else if (x.lesson.isNotEmpty) ...[
        GlassCard(
          padding: const EdgeInsets.all(Sp.s4),
          onTap: () => setState(() => _lesson = !_lesson),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Icon(Icons.menu_book_rounded, color: c.accentStrong),
              const SizedBox(width: Sp.s2),
              Expanded(child: Text(s('tr.lesson'), style: T.h3(context))),
              Icon(_lesson ? Icons.expand_less_rounded : Icons.expand_more_rounded, color: c.ink500),
            ]),
            if (_lesson) ...[const SizedBox(height: Sp.s3), Directionality(textDirection: directionOf(x.lesson, context), child: RichAiText(x.lesson, board: true)), VisualFor(x.lesson, subject: x.subjectSlug, margin: const EdgeInsets.only(top: Sp.s4))],
          ]),
        ),
        const SizedBox(height: Sp.s4),
      ],
      if (x.isRecheck && _i == 0) ...[
        Text(s(x.isMock ? 'ex.rules' : 'tr.recheck_rules'), style: T.muted(context).copyWith(height: 1.6)),
        const SizedBox(height: Sp.s4),
      ],
      Text(s('rev.question', {'i': '${_i + 1}', 'n': '${x.total}'}),
          style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
      const SizedBox(height: Sp.s2),
      MathText(q.question, textDirection: directionOf(q.question, context), style: T.h3(context).copyWith(height: 1.6)),
      if (_hint && !answered) ...[
        const SizedBox(height: Sp.s3),
        Container(
          padding: const EdgeInsets.all(Sp.s3),
          decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
          child: MathText('💡 ${q.hint}', textDirection: directionOf(q.hint, context), style: T.body(context).copyWith(height: 1.6)),
        ),
      ],
      const SizedBox(height: Sp.s4),
      if (!answered) ...[
        TextField(
            controller: _answer,
            enabled: !_busy,
            minLines: 3,
            maxLines: 8,
            maxLength: 2000,
            onChanged: (_) => setState(() {}),
            decoration: InputDecoration(hintText: s('rev.answer_hint'), counterText: '')),
        const SizedBox(height: Sp.s3),
        Row(children: [
          VoiceButton(
              controller: _answer,
              subjectSlug: x.subjectSlug,
              subjectName: '${x.subjectName}: ${x.topicName}',
              onSpoken: () => setState(() => _spoken = true)),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: BrandButton(
                label: s(x.isRecheck ? 'rev.next' : 'rev.check'),
                icon: Icons.check_rounded,
                loading: _busy,
                onPressed: _busy || _answer.text.trim().isEmpty ? null : () => _send(_answer.text.trim())),
          ),
        ]),
        const SizedBox(height: Sp.s2),
        Wrap(alignment: WrapAlignment.center, spacing: Sp.s3, children: [
          if (q.hint.isNotEmpty && !_hint && !x.isRecheck)
            TextButton.icon(
                onPressed: () => setState(() => _hint = true),
                icon: const Icon(Icons.lightbulb_outline_rounded, size: 18),
                label: Text(s('tr.hint'))),
          TextButton(onPressed: _busy ? null : () => _send(''), child: Text(s('tr.dont_know'))),
        ]),
      ] else ...[
        _corrected(q, s),
        if (q.verdict != 'correct' && (q.modelAnswer ?? '').isNotEmpty) VisualFor('${q.question}\n${q.modelAnswer}', subject: x.subjectSlug),
        const SizedBox(height: Sp.s4),
        BrandButton(
            label: s(_i + 1 < x.total ? 'rev.next' : 'rev.see_result'),
            icon: Icons.arrow_forward_rounded,
            onPressed: _next),
      ],
    ]);
  }

  Widget _corrected(TrainingQuestion q, S s) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        if ((q.answer ?? '').isNotEmpty) ...[
          Text(s('pap.your_answer'), style: T.small(context).copyWith(fontWeight: FontWeight.w800)),
          const SizedBox(height: 4),
          MathText(q.answer!, textDirection: directionOf(q.answer!, context), style: T.body(context).copyWith(height: 1.6)),
          const SizedBox(height: Sp.s3),
        ],
        // "I don't know": the feedback already is the model answer
        VerdictCard(result: GradeResult(q.verdict!, q.feedback == q.modelAnswer ? '' : q.feedback ?? ''), s: s),
        if (q.verdict != 'correct' && (q.modelAnswer ?? '').isNotEmpty) ...[
          const SizedBox(height: Sp.s3),
          Text(s('tr.model'), style: T.small(context).copyWith(fontWeight: FontWeight.w800)),
          const SizedBox(height: 4),
          Directionality(textDirection: directionOf(q.modelAnswer!, context), child: RichAiText(q.modelAnswer!, board: true)),
        ],
      ]);

  Widget _done(TrainingSession x, S s, MasarkColors c) {
    final after = x.after ?? x.before;
    final fixed = after == 'resolved' || after == 'strong' || after == 'ok';
    final text = x.isMock
        ? s(x.score >= 0.75 ? 'ex.done_good' : 'ex.done_more')
        : x.recheckOn != null
        ? s(x.isRecheck ? 'tr.again_on' : 'tr.next_recheck', {'day': relativeDay(x.recheckOn!, s)})
        : fixed
            ? s('tr.fixed')
            : s('tr.more');
    return ListView(padding: const EdgeInsets.all(Sp.s4), children: [
      const SizedBox(height: Sp.s3),
      Center(child: ScoreRing(score: x.score, color: x.score >= 0.7 ? c.good : (x.score >= 0.5 ? c.accent : c.bad))),
      const SizedBox(height: Sp.s4),
      Text(s(x.isMock ? 'ex.mock_done' : x.isRecheck ? 'tr.recheck_done' : 'tr.done'), style: T.h1(context), textAlign: TextAlign.center),
      const SizedBox(height: Sp.s3),
      if (!x.isMock) Wrap(alignment: WrapAlignment.center, crossAxisAlignment: WrapCrossAlignment.center, spacing: 8, children: [
        StatusPill(status: x.before, s: s),
        if (after != x.before) ...[
          Icon(Icons.arrow_forward_rounded, size: 18, color: c.ink500),
          StatusPill(status: after, s: s),
        ],
      ]),
      const SizedBox(height: Sp.s3),
      Text(text, style: T.body(context).copyWith(height: 1.7), textAlign: TextAlign.center),
      if (x.points > 0) ...[
        const SizedBox(height: Sp.s3),
        Text(s('rev.plus', {'n': '${x.points}'}),
            textAlign: TextAlign.center, style: T.h3(context).copyWith(color: c.accentStrong)),
      ],
      if (x.isRecheck) ...[
        SectionTitle(s('tr.answers')),
        for (final q in x.questions)
          Padding(
            padding: const EdgeInsets.only(bottom: Sp.s3),
            child: GlassCard(
              padding: const EdgeInsets.all(Sp.s4),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                MathText(q.question,
                    textDirection: directionOf(q.question, context),
                    style: T.body(context).copyWith(fontWeight: FontWeight.w700, height: 1.6)),
                const SizedBox(height: Sp.s3),
                if (q.verdict != null) _corrected(q, s),
              ]),
            ),
          ),
      ],
      const SizedBox(height: Sp.s5),
      BrandButton(label: s('rev.close'), onPressed: () => Navigator.of(context).pop()),
    ]);
  }
}
