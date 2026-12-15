import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/models.dart';
import '../../data/models/social.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/entrance.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/math_text.dart';
import '../../widgets/subject_icon.dart';
import '../../widgets/voice_button.dart';

enum _Phase { loading, self, quiz, result }

/// One spaced review of a finished lecture: 3 questions built from the student's own explanation
/// and notes (graded one by one), or an honest self-rating when nothing was written about it yet.
/// The result decides when the lecture comes back.
class ReviewScreen extends ConsumerStatefulWidget {
  final ReviewDue item;
  const ReviewScreen({super.key, required this.item});

  @override
  ConsumerState<ReviewScreen> createState() => _ReviewScreenState();
}

class _ReviewScreenState extends ConsumerState<ReviewScreen> {
  _Phase _phase = _Phase.loading;
  List<String> _questions = const [];
  int _i = 0;
  final List<GradeResult> _graded = [];
  GradeResult? _current;
  bool _busy = false;
  final _answer = TextEditingController();
  ReviewResult? _result;
  double _score = 0;

  ReviewDue get _it => widget.item;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _answer.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final (mode, qs) = await ref.read(socialProvider).reviewQuestions(_it.enrollmentId, _it.lectureId);
      if (!mounted) return;
      setState(() {
        _questions = qs;
        _phase = mode == 'quiz' && qs.isNotEmpty ? _Phase.quiz : _Phase.self;
      });
    } catch (_) {
      if (mounted) setState(() => _phase = _Phase.self);
    }
  }

  void _error(Object e) {
    final s = ref.read(stringsProvider);
    ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e is ApiException && e.network ? s('common.offline') : s('common.error'))));
  }

  Future<void> _check() async {
    final text = _answer.text.trim();
    if (text.isEmpty || _busy) return;
    setState(() => _busy = true);
    try {
      final g = await ref.read(socialProvider).reviewGrade(_it.enrollmentId, _it.lectureId, _questions[_i], text);
      HapticFeedback.lightImpact();
      if (mounted) setState(() => _current = g);
    } catch (e) {
      if (mounted) _error(e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _next() {
    _graded.add(_current!);
    _current = null;
    _answer.clear();
    if (_i + 1 < _questions.length) {
      setState(() => _i++);
    } else {
      _finish(_graded.fold<double>(0, (a, g) => a + g.score) / _graded.length);
    }
  }

  Future<void> _finish(double score, {bool selfRated = false}) async {
    setState(() {
      _busy = true;
      _score = score;
    });
    try {
      final r = await ref.read(socialProvider).reviewComplete(_it.enrollmentId, _it.lectureId, score, selfRated: selfRated);
      HapticFeedback.mediumImpact();
      if (mounted) {
        setState(() {
          _result = r;
          _phase = _Phase.result;
        });
      }
    } catch (e) {
      if (mounted) _error(e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final color = Color(hexToArgb(_it.color));
    return Scaffold(
      body: SafeArea(
        child: Column(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s2, Sp.s2, Sp.s4, Sp.s2),
            child: Row(children: [
              IconButton(icon: Icon(Icons.close_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
              Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(12)),
                alignment: Alignment.center,
                child: SubjectIcon(_it.subjectSlug, size: 22),
              ),
              const SizedBox(width: Sp.s3),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(s('rev.title'), style: T.tiny(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
                  Text('${_it.subjectName} · ${_it.lectureTitle}',
                      style: T.h3(context), maxLines: 1, overflow: TextOverflow.ellipsis),
                ]),
              ),
            ]),
          ),
          Expanded(
            child: AnimatedSwitcher(
              duration: Motion.base,
              switchInCurve: Motion.easeOut,
              child: KeyedSubtree(key: ValueKey('$_phase-$_i'), child: _body(s, c, color)),
            ),
          ),
        ]),
      ),
    );
  }

  Widget _body(S s, MasarkColors c, Color color) {
    switch (_phase) {
      case _Phase.loading:
        return Center(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            SizedBox(width: 30, height: 30, child: CircularProgressIndicator(strokeWidth: 2.6, color: c.accent)),
            const SizedBox(height: Sp.s4),
            Text(s('rev.loading'), style: T.muted(context), textAlign: TextAlign.center),
          ]),
        );
      case _Phase.self:
        return ListView(padding: const EdgeInsets.all(Sp.s4), children: [
          Entrance(
            child: GlassCard(
              child: Column(children: [
                Icon(Icons.psychology_alt_rounded, size: 56, color: color),
                const SizedBox(height: Sp.s3),
                Text(s('rev.self_title'), style: T.h2(context), textAlign: TextAlign.center),
                const SizedBox(height: Sp.s2),
                Text(s('rev.self_hint'), style: T.body(context).copyWith(height: 1.7), textAlign: TextAlign.center),
              ]),
            ),
          ),
          const SizedBox(height: Sp.s4),
          for (final (i, label, icon, score, col) in [
            (0, s('rev.self_all'), Icons.sentiment_very_satisfied_rounded, 1.0, c.good),
            (1, s('rev.self_some'), Icons.sentiment_neutral_rounded, 0.6, const Color(0xFFF59E0B)),
            (2, s('rev.self_none'), Icons.sentiment_dissatisfied_rounded, 0.2, c.bad),
          ])
            Entrance(
              index: i + 1,
              child: Padding(
                padding: const EdgeInsets.only(bottom: Sp.s3),
                child: GlassCard(
                  padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s4),
                  onTap: _busy ? null : () => _finish(score, selfRated: true),
                  child: Row(children: [
                    Icon(icon, color: col, size: 30),
                    const SizedBox(width: Sp.s3),
                    Expanded(child: Text(label, style: T.h3(context))),
                    Icon(Directionality.of(context) == TextDirection.rtl
                        ? Icons.chevron_left_rounded
                        : Icons.chevron_right_rounded, color: c.ink300),
                  ]),
                ),
              ),
            ),
          const SizedBox(height: Sp.s2),
          Text(s('rev.self_tip'), style: T.small(context), textAlign: TextAlign.center),
        ]);
      case _Phase.quiz:
        final g = _current;
        return ListView(padding: const EdgeInsets.all(Sp.s4), children: [
          Row(children: [
            for (int k = 0; k < _questions.length; k++)
              Expanded(
                child: AnimatedContainer(
                  duration: Motion.base,
                  height: 6,
                  margin: const EdgeInsets.symmetric(horizontal: 3),
                  decoration: BoxDecoration(
                    color: k < _i ? c.accent : (k == _i ? c.accent.withAlpha(140) : c.recessed),
                    borderRadius: BorderRadius.circular(Rd.pill),
                  ),
                ),
              ),
          ]),
          const SizedBox(height: Sp.s4),
          Text(s('rev.question', {'i': '${_i + 1}', 'n': '${_questions.length}'}),
              style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
          const SizedBox(height: Sp.s2),
          MathText(_questions[_i], style: T.h2(context).copyWith(height: 1.5)),
          const SizedBox(height: Sp.s4),
          TextField(
            controller: _answer,
            enabled: g == null,
            minLines: 3,
            maxLines: 7,
            textInputAction: TextInputAction.newline,
            decoration: InputDecoration(hintText: s('rev.answer_hint')),
          ),
          const SizedBox(height: Sp.s3),
          if (g == null)
            Row(children: [
              VoiceButton(controller: _answer, subjectSlug: _it.subjectSlug, subjectName: _it.subjectName),
              const SizedBox(width: Sp.s3),
              Expanded(
                  child: BrandButton(label: s('rev.check'), icon: Icons.check_rounded, loading: _busy, onPressed: _check)),
            ])
          else ...[
            Entrance(child: VerdictCard(result: g, s: s)),
            const SizedBox(height: Sp.s3),
            BrandButton(
              label: _i + 1 < _questions.length ? s('rev.next') : s('rev.see_result'),
              icon: Icons.arrow_forward_rounded,
              loading: _busy,
              onPressed: _next,
            ),
          ],
        ]);
      case _Phase.result:
        final r = _result!;
        final missed = _graded.any((g) => g.verdict != 'correct');
        return ListView(padding: const EdgeInsets.all(Sp.s5), children: [
          const SizedBox(height: Sp.s4),
          Center(child: ScoreRing(score: _score, color: _score >= 0.8 ? c.good : (_score >= 0.5 ? c.accent : c.bad))),
          const SizedBox(height: Sp.s4),
          Text(s('rev.done_title'), style: T.h1(context), textAlign: TextAlign.center),
          const SizedBox(height: Sp.s2),
          Text(s('rev.next_due', {'n': '${r.intervalDays}'}), style: T.body(context), textAlign: TextAlign.center),
          if (r.points > 0) ...[
            const SizedBox(height: Sp.s3),
            Center(
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                decoration: BoxDecoration(gradient: c.gradientBrand, borderRadius: BorderRadius.circular(Rd.pill)),
                child: Text(s('rev.plus', {'n': '${r.points}'}),
                    style: T.body(context).copyWith(color: Colors.white, fontWeight: FontWeight.w800)),
              ),
            ),
          ],
          if (missed) ...[
            const SizedBox(height: Sp.s4),
            Text(s('rev.weak_saved'), style: T.small(context), textAlign: TextAlign.center),
          ],
          const SizedBox(height: Sp.s6),
          BrandButton(label: s('rev.close'), onPressed: () => Navigator.of(context).pop(true)),
        ]);
    }
  }
}

class VerdictCard extends StatelessWidget {
  final GradeResult result;
  final S s;
  const VerdictCard({super.key, required this.result, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final (label, icon, col, bg) = switch (result.verdict) {
      'correct' => (s('rev.correct'), Icons.check_circle_rounded, c.good, c.goodBg),
      'partial' => (s('rev.partial'), Icons.adjust_rounded, const Color(0xFFD97706), const Color(0x22F59E0B)),
      _ => (s('rev.wrong'), Icons.cancel_rounded, c.bad, c.badBg),
    };
    return Container(
      padding: const EdgeInsets.all(Sp.s4),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(Rd.md)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Icon(icon, color: col),
          const SizedBox(width: Sp.s2),
          Text(label, style: T.h3(context).copyWith(color: col)),
        ]),
        if (result.feedback.isNotEmpty) ...[
          const SizedBox(height: Sp.s2),
          MathText(result.feedback, style: T.body(context).copyWith(height: 1.6)),
        ],
      ]),
    );
  }
}

/// Animated ring with the score in the middle.
class ScoreRing extends StatelessWidget {
  final double score;
  final Color color;
  const ScoreRing({super.key, required this.score, required this.color});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: score),
      duration: const Duration(milliseconds: 1100),
      curve: Motion.easeOut,
      builder: (_, v, __) => SizedBox(
        width: 150,
        height: 150,
        child: CustomPaint(
          painter: _RingPainter(v, color, c.recessed),
          child: Center(
            child: Text('${(v * 100).round()}%', style: T.display(context).copyWith(color: color, fontSize: 38)),
          ),
        ),
      ),
    );
  }
}

class _RingPainter extends CustomPainter {
  final double v;
  final Color color, track;
  _RingPainter(this.v, this.color, this.track);

  @override
  void paint(Canvas canvas, Size size) {
    final r = Rect.fromLTWH(8, 8, size.width - 16, size.height - 16);
    final p = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 12
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(r, 0, math.pi * 2, false, p..color = track);
    canvas.drawArc(r, -math.pi / 2, math.pi * 2 * v, false, p..color = color);
  }

  @override
  bool shouldRepaint(_RingPainter o) => o.v != v || o.color != color;
}
