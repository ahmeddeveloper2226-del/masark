import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';

/// Everything that happened, day by day: lectures finished, results, and how each weakness moved.
class TimelineScreen extends ConsumerWidget {
  const TimelineScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return AsyncPage<List<TimelineEvent>>(
      title: s('tl.title'),
      subtitle: s('tl.sub'),
      value: ref.watch(timelineProvider),
      reload: () => ref.invalidate(timelineProvider),
      builder: (events) {
        if (events.isEmpty) {
          return [StateCard(icon: Icons.timeline_rounded, title: s('aca.empty_title'), text: s('aca.empty_text'))];
        }
        final days = <String, List<TimelineEvent>>{};
        for (final e in events) {
          if (e.at != null) days.putIfAbsent(toIso(e.at!), () => []).add(e);
        }
        return [
          for (final d in days.entries) ...[
            SectionTitle(relativeDay(d.key, s)),
            GlassCard(
              padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s3),
              child: Column(children: [for (final e in d.value) _row(context, e, s)]),
            ),
          ],
        ];
      },
    );
  }

  Widget _row(BuildContext context, TimelineEvent e, S s) {
    final c = context.c;
    final (IconData icon, Color color, String what) = switch (e.type) {
      'lecture' => (Icons.task_alt_rounded, c.accentStrong, s('tl.lecture')),
      'topic' => switch (e.status) {
          'resolved' => (Icons.verified_rounded, c.good, s('tl.resolved')),
          'improving' => (Icons.trending_up_rounded, c.accentStrong, s('tl.improving')),
          'recurring' => (Icons.replay_rounded, c.bad, s('tl.recurring')),
          _ => (Icons.trending_down_rounded, c.bad, s('tl.weak')),
        },
      _ => (Icons.fact_check_rounded, c.ink700, s('aca.kind_${e.kind}')),
    };
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: Sp.s2),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icon, size: 20, color: color),
        const SizedBox(width: Sp.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(e.title.isEmpty ? what : e.title, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
            Text([e.subjectName, what].join(' · '), style: T.tiny(context)),
          ]),
        ),
        if (e.type == 'result' && e.score != null) Text('${(e.score! * 100).round()}%', style: T.h3(context)),
      ]),
    );
  }
}
