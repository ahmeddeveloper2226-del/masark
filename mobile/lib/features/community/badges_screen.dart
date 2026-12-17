import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/social.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';

const kBadgeIcons = <String, IconData>{
  'fixer': Icons.healing_rounded,
  'climber': Icons.keyboard_double_arrow_up_rounded,
  'steady': Icons.event_available_rounded,
  'proof': Icons.verified_rounded,
  'helper': Icons.volunteer_activism_rounded,
  'answerer': Icons.question_answer_rounded,
  'recommended': Icons.school_rounded,
  'champion': Icons.emoji_events_rounded,
};

/// bronze, silver, gold. The level is also written: never the colour alone.
const _metals = [Color(0xFFB45309), Color(0xFF64748B), Color(0xFFCA8A04)];

class BadgeMedal extends StatelessWidget {
  final PointBadge badge;
  final double size;
  const BadgeMedal(this.badge, {super.key, this.size = 48});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final won = badge.level > 0;
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
          shape: BoxShape.circle,
          color: won ? _metals[badge.level - 1] : c.recessed,
          border: Border.all(color: won ? Colors.transparent : c.border, width: 1.5)),
      child: Icon(kBadgeIcons[badge.key] ?? Icons.star_rounded, size: size * 0.52, color: won ? Colors.white : c.ink300),
    );
  }
}

/// Badges for getting better and for helping, and what this student gave the others.
class BadgesScreen extends ConsumerWidget {
  const BadgesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final gave = ref.watch(contributionsProvider).valueOrNull;
    return AsyncPage<PointsSummary>(
      title: s('bdg.title'),
      subtitle: s('bdg.sub'),
      value: ref.watch(pointsProvider),
      reload: () {
        ref.invalidate(pointsProvider);
        ref.invalidate(contributionsProvider);
      },
      builder: (p) => [
        GlassCard(
          padding: const EdgeInsets.all(Sp.s4),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(s('bdg.week'), style: T.h3(context)),
            const SizedBox(height: Sp.s2),
            Row(children: [
              for (int i = 0; i < p.studyGoal; i++)
                Padding(
                  padding: const EdgeInsetsDirectional.only(end: 6),
                  child: Icon(i < p.studyDays ? Icons.check_circle_rounded : Icons.circle_outlined,
                      size: 26, color: i < p.studyDays ? context.c.good : context.c.ink300),
                ),
            ]),
            const SizedBox(height: Sp.s2),
            Text(s('bdg.week_text', {'a': '${p.studyDays}', 'b': '${p.studyGoal}'}), style: T.small(context)),
          ]),
        ),
        const SizedBox(height: Sp.s4),
        for (final b in p.badges) Padding(padding: const EdgeInsets.only(bottom: Sp.s3), child: _Row(b, s)),
        if (gave != null) ...[
          SectionTitle(s('bdg.gave')),
          GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            child: Wrap(spacing: Sp.s5, runSpacing: Sp.s3, children: [
              for (final (key, n) in [
                ('bdg.posts', gave.posts),
                ('bdg.helpful', gave.helpful),
                ('bdg.answers', gave.answers),
                ('bdg.picked', gave.picked),
                ('bdg.wins', gave.wins),
              ])
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('$n', style: T.h2(context)),
                  Text(s(key), style: T.small(context)),
                ]),
            ]),
          ),
        ],
      ],
    );
  }
}

class _Row extends StatelessWidget {
  final PointBadge b;
  final S s;
  const _Row(this.b, this.s);

  @override
  Widget build(BuildContext context) => GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: Row(children: [
          BadgeMedal(b),
          const SizedBox(width: Sp.s4),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s('bdg.${b.key}'), style: T.h3(context)),
              Text(s('bdg.${b.key}_how'), style: T.small(context)),
              const SizedBox(height: 4),
              Text([if (b.level > 0) s('bdg.level_${b.level}'), b.next == null ? s('bdg.top') : s('bdg.next', {'a': '${b.count}', 'b': '${b.next}'})].join(' · '),
                  style: T.tiny(context).copyWith(color: context.c.accentStrong)),
            ]),
          ),
        ]),
      );
}
