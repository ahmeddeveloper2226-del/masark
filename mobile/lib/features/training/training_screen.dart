import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../academic/academic_screen.dart' show StatusPill;
import 'session_screen.dart';

/// What to work on next: re-checks that are due, then the weakest topics.
class TrainingScreen extends ConsumerWidget {
  const TrainingScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    void open(String topic, String name, String kind) => Navigator.of(context)
        .push(MaterialPageRoute<void>(builder: (_) => SessionScreen(topicId: topic, topicName: name, kind: kind)));
    final unfinished = <String>{};
    return AsyncPage<TrainingAgenda>(
      title: s('tr.title'),
      subtitle: s('tr.sub'),
      value: ref.watch(trainingProvider),
      reload: () => ref.invalidate(trainingProvider),
      builder: (a) {
        if (a.isEmpty) {
          return [StateCard(icon: Icons.fitness_center_rounded, title: s('tr.none'), text: s('tr.none_text'))];
        }
        unfinished.addAll([for (final x in a.open) '${x.topicId}:${x.kind}']);
        Widget card(WorkTopic t, {required bool recheck}) {
          final color = Color(hexToArgb(t.color));
          final going = unfinished.contains('${t.id}:${recheck ? 'recheck' : 'training'}');
          final waits = recheck && !t.ready;
          return Padding(
            padding: const EdgeInsets.only(bottom: Sp.s3),
            child: GlassCard(
              padding: const EdgeInsets.all(Sp.s4),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Wrap(spacing: 6, runSpacing: 6, children: [
                  TagPill(text: t.subjectName, color: color, background: color.withAlpha(34)),
                  StatusPill(status: t.status, s: s),
                ]),
                const SizedBox(height: Sp.s2),
                Text(t.name, style: T.h3(context).copyWith(height: 1.4)),
                if (!recheck && t.missed > 0)
                  Text(s(t.missed == 1 ? 'tr.missed_one' : 'tr.missed', {'n': '${t.missed}'}),
                      style: T.body(context).copyWith(color: c.bad, fontWeight: FontWeight.w700)),
                const SizedBox(height: 2),
                Text(
                    waits
                        ? s('tr.recheck_on', {'day': relativeDay(t.due!, s)})
                        : s(recheck ? 'tr.recheck_about' : 'tr.training_about'),
                    style: T.small(context).copyWith(height: 1.5)),
                if (!waits) ...[
                  const SizedBox(height: Sp.s3),
                  BrandButton(
                      label: s(going ? 'tr.continue' : (recheck ? 'tr.start_recheck' : 'tr.start')),
                      icon: recheck ? Icons.verified_rounded : Icons.fitness_center_rounded,
                      small: true,
                      onPressed: () => open(t.id, t.name, recheck ? 'recheck' : 'training')),
                ],
              ]),
            ),
          );
        }

        final ready = [for (final r in a.rechecks) if (r.ready) r], later = [for (final r in a.rechecks) if (!r.ready) r];
        return [
          if (ready.isNotEmpty) SectionTitle(s('tr.rechecks')),
          for (final t in ready) card(t, recheck: true),
          SectionTitle(s('tr.weak')),
          if (a.weak.isEmpty) GlassCard(child: Text(s('tr.no_weak'), style: T.body(context))),
          for (final t in a.weak) card(t, recheck: false),
          if (later.isNotEmpty) SectionTitle(s('tr.later')),
          for (final t in later) card(t, recheck: true),
          if (a.recent.isNotEmpty) ...[
            SectionTitle(s('tr.recent')),
            GlassCard(
              padding: const EdgeInsets.all(Sp.s4),
              child: Column(children: [for (final x in a.recent) _recent(context, x, s, c)]),
            ),
          ],
        ];
      },
    );
  }

  Widget _recent(BuildContext context, TrainingSession x, S s, MasarkColors c) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(children: [
          Icon(x.isRecheck ? Icons.verified_rounded : Icons.fitness_center_rounded, size: 18, color: c.accentStrong),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(x.topicName, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
              Text('${x.subjectName} · ${s('aca.kind_${x.isRecheck ? 'reassessment' : 'training'}')}',
                  style: T.tiny(context)),
            ]),
          ),
          Text('${(x.score * 100).round()}%', style: T.h3(context)),
        ]),
      );
}
