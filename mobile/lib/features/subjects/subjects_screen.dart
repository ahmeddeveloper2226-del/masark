import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/models.dart';
import '../../state/providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/entrance.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/skeleton_box.dart';
import 'add_subject_screen.dart';
import 'subject_detail_screen.dart';
import 'subject_utils.dart';

class SubjectsScreen extends ConsumerWidget {
  const SubjectsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final subjects = ref.watch(subjectsProvider);

    void add() => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const AddSubjectScreen()));

    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        color: context.c.accent,
        onRefresh: () async {
          ref.invalidate(subjectsProvider);
          try {
            await ref.read(subjectsProvider.future);
          } catch (_) {}
        },
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s4, Sp.s4, 120),
          children: [
            Row(children: [
              Expanded(child: Text(s('subj.title'), style: T.h1(context))),
              BrandButton(label: s('subj.add'), icon: Icons.add_rounded, small: true, block: false, onPressed: add),
            ]),
            const SizedBox(height: Sp.s4),
            ...subjects.when(
              loading: () => const [
                SkeletonBox(height: 96, radius: Rd.lg),
                SizedBox(height: Sp.s3),
                SkeletonBox(height: 96, radius: Rd.lg),
              ],
              error: (e, _) => [
                StateCard(
                  icon: Icons.cloud_off_rounded,
                  title: s('home.load_error'),
                  text: (e is ApiException && e.network) ? s('common.offline') : s('common.error'),
                  actionLabel: s('common.retry'),
                  onAction: () => ref.invalidate(subjectsProvider),
                ),
              ],
              data: (list) => list.isEmpty
                  ? [StateCard(icon: Icons.menu_book_rounded, title: s('subj.empty'), actionLabel: s('subj.add'), onAction: add)]
                  : [
                      for (int i = 0; i < list.length; i++)
                        Entrance(
                          key: ValueKey('subj-${list[i].id}'),
                          index: i,
                          child: Padding(
                            padding: const EdgeInsets.only(bottom: Sp.s3),
                            child: _SubjectCard(subject: list[i], s: s),
                          ),
                        ),
                    ],
            ),
          ],
        ),
      ),
    );
  }
}

class _SubjectCard extends StatelessWidget {
  final Subject subject;
  final S s;
  const _SubjectCard({required this.subject, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final color = Color(hexToArgb(subject.color));
    final pct = subject.total == 0 ? 0.0 : subject.completed / subject.total;
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => SubjectDetailScreen(subjectId: subject.id))),
      child: Row(
        children: [
          Container(
            width: 8,
            height: 62,
            decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(Rd.pill)),
          ),
          const SizedBox(width: Sp.s4),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(subject.name, style: T.h3(context)),
                const SizedBox(height: 2),
                Text(scheduleSummary(subject, s), style: T.small(context), maxLines: 2, overflow: TextOverflow.ellipsis),
                const SizedBox(height: Sp.s3),
                Row(children: [
                  Expanded(
                    child: ClipRRect(
                      borderRadius: BorderRadius.circular(Rd.pill),
                      // the bar fills up when the card appears, and glides when progress changes
                      child: TweenAnimationBuilder<double>(
                        tween: Tween(begin: 0, end: pct),
                        duration: const Duration(milliseconds: 900),
                        curve: Motion.easeOut,
                        builder: (_, v, __) => LinearProgressIndicator(
                          value: v,
                          minHeight: 8,
                          backgroundColor: c.recessed,
                          valueColor: AlwaysStoppedAnimation(color),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: Sp.s3),
                  Text('${subject.completed}/${subject.total}', style: T.tiny(context)),
                ]),
              ],
            ),
          ),
          const SizedBox(width: Sp.s2),
          Icon(Icons.chevron_right_rounded, color: c.ink300),
        ],
      ),
    );
  }
}
