import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../training/session_screen.dart';
import '../weak_spots/weak_spots_screen.dart';

String daysLeft(int n, S s) => n == 0 ? s('ex.today') : (n == 1 ? s('ex.tomorrow') : s(n <= 10 ? 'ex.days_few' : 'ex.days', {'n': '$n'}));

/// On Home while an exam is near: the nearest one, and the one thing that helps most now.
class ExamHomeCard extends ConsumerWidget {
  const ExamHomeCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final exams = ref.watch(examModeProvider).valueOrNull ?? const <ExamSubject>[];
    if (exams.isEmpty) return const SizedBox.shrink();
    final s = ref.watch(stringsProvider);
    final e = exams.first;
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s3),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        gradient: const LinearGradient(
            begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color(0xFF4F46E5), Color(0xFF0E7490)]),
        onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const ExamScreen())),
        child: Row(children: [
          const Icon(Icons.timer_outlined, color: Colors.white, size: 36),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${s('ex.exam_of', {'subject': e.subjectName})} · ${daysLeft(e.daysLeft, s)}',
                  style: T.h3(context).copyWith(color: Colors.white)),
              const SizedBox(height: 2),
              Text(s('ex.next_${e.next}', {'n': '${e.mistakesLeft}'}),
                  style: T.small(context).copyWith(color: Colors.white.withAlpha(235), height: 1.5)),
            ]),
          ),
          const Icon(Icons.arrow_forward_rounded, color: Colors.white),
        ]),
      ),
    );
  }
}

/// The last two weeks before an exam: my mistakes, the topics behind them, then a short mock exam.
class ExamScreen extends ConsumerWidget {
  const ExamScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return AsyncPage<List<ExamSubject>>(
      title: s('ex.title'),
      subtitle: s('ex.sub'),
      value: ref.watch(examModeProvider),
      reload: () => ref.invalidate(examModeProvider),
      builder: (exams) => [
        if (exams.isEmpty) StateCard(icon: Icons.event_available_rounded, title: s('ex.none'), text: s('ex.none_text')),
        for (final e in exams) _Subject(e: e),
      ],
    );
  }
}

class _Subject extends ConsumerWidget {
  final ExamSubject e;
  const _Subject({required this.e});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;

    Future<void> open(Widget page) async {
      await Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));
      ref.invalidate(weakSpotsProvider);
      ref.invalidate(examModeProvider);
    }

    final best = e.mockResults.isEmpty ? null : e.mockResults.reduce((a, b) => a > b ? a : b);
    final all = e.mistakesLeft + e.mistakesFixed;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Padding(
        padding: const EdgeInsets.only(top: Sp.s2, bottom: Sp.s3),
        child: Row(children: [
          Container(width: 12, height: 12, decoration: BoxDecoration(color: Color(hexToArgb(e.color)), shape: BoxShape.circle)),
          const SizedBox(width: Sp.s2),
          Expanded(child: Text(e.subjectName, style: T.h2(context))),
          TagPill(text: daysLeft(e.daysLeft, s), color: e.daysLeft <= 3 ? c.bad : c.accentStrong, background: e.daysLeft <= 3 ? c.badBg : c.recessed),
        ]),
      ),
      if (e.next == 'rest')
        Padding(
          padding: const EdgeInsets.only(bottom: Sp.s3),
          child: GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            child: Text(s(e.daysLeft <= 1 ? 'ex.rest_last' : 'ex.rest'), style: T.body(context).copyWith(height: 1.7)),
          ),
        ),
      _Part(
        n: 1,
        title: s('ex.mistakes'),
        text: all == 0
            ? s('ex.mistakes_none')
            : e.mistakesLeft == 0
                ? s('ex.mistakes_done', {'n': '$all'})
                : s('ex.mistakes_left', {'n': '${e.mistakesLeft}', 'fixed': '${e.mistakesFixed}'}),
        done: all > 0 && e.mistakesLeft == 0,
        now: e.next == 'mistakes',
        progress: all == 0 ? null : e.mistakesFixed / all,
        action: e.mistakesLeft == 0 ? null : s('ex.solve'),
        onAction: () => open(WeakSpotsScreen(enrollmentId: e.enrollmentId)),
      ),
      _Part(
        n: 2,
        title: s('ex.topics'),
        text: s(e.topics.isEmpty ? 'ex.topics_none' : 'ex.topics_text'),
        done: e.topics.isEmpty && all > 0,
        now: e.next == 'topics',
        child: Column(children: [
          for (final t in e.topics)
            Material(
              type: MaterialType.transparency,
              child: ListTile(
              contentPadding: EdgeInsets.zero,
              dense: true,
              title: Text(t.name, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
              trailing: Icon(Icons.fitness_center_rounded, color: c.accentStrong),
              onTap: () => open(SessionScreen(topicId: t.id, topicName: t.name, kind: 'training')),
            )),
        ]),
      ),
      _Part(
        n: 3,
        title: s('ex.mock'),
        text: best == null
            ? s('ex.mock_text', {'n': '${e.mockQuestions}', 'm': fmtMinutes(e.mockMinutes, s)})
            : s('ex.mock_best', {'p': '${(best * 100).round()}', 'n': '${e.mockResults.length}'}),
        done: false,
        now: e.next == 'mock',
        action: s(e.mockOpen ? 'tr.continue' : (best == null ? 'ex.mock_start' : 'ex.mock_again')),
        onAction: () => open(SessionScreen(topicId: e.enrollmentId, topicName: e.subjectName, kind: 'mock')),
      ),
      const SizedBox(height: Sp.s4),
    ]);
  }
}

class _Part extends StatelessWidget {
  final int n;
  final String title, text;
  final bool done, now; // now = what helps most at the moment
  final double? progress;
  final String? action;
  final VoidCallback? onAction;
  final Widget? child;
  const _Part(
      {required this.n,
      required this.title,
      required this.text,
      required this.done,
      required this.now,
      this.progress,
      this.action,
      this.onAction,
      this.child});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s3),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          CircleAvatar(
              radius: 15,
              backgroundColor: done ? c.good : (now ? c.accentStrong : c.recessed),
              child: done
                  ? const Icon(Icons.check_rounded, size: 18, color: Colors.white)
                  : Text('$n',
                      style: T.small(context).copyWith(
                          fontWeight: FontWeight.w800, color: now ? (c.isDark ? Colors.black : Colors.white) : c.ink700))),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(title, style: T.h3(context)),
              const SizedBox(height: 2),
              Text(text, style: T.small(context).copyWith(height: 1.6)),
              if (progress != null) ...[
                const SizedBox(height: Sp.s2),
                ClipRRect(
                    borderRadius: BorderRadius.circular(Rd.pill),
                    child: LinearProgressIndicator(value: progress, minHeight: 8, color: c.good, backgroundColor: c.recessed)),
              ],
              if (child != null) child!,
              if (action != null) ...[
                const SizedBox(height: Sp.s3),
                BrandButton(label: action!, small: true, kind: now ? BrandButtonKind.primary : BrandButtonKind.ghost, onPressed: onAction),
              ],
            ]),
          ),
        ]),
      ),
    );
  }
}
