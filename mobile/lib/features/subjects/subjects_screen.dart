import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../state/providers.dart';
import '../../widgets/common.dart';
import '../../widgets/skeleton_box.dart';
import 'add_subject_screen.dart';
import 'subject_detail_screen.dart';
import 'subject_tile.dart';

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
            // website ".sj-head": title + a glass chip with the count
            Row(children: [
              Expanded(child: Text(s('subj.title'), style: T.h1(context))),
              if (subjects.valueOrNull?.isNotEmpty ?? false)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                  decoration: BoxDecoration(
                    color: context.c.glass,
                    borderRadius: BorderRadius.circular(Rd.pill),
                    border: Border.all(color: context.c.glassBorder),
                  ),
                  child: Text(s('subj.count', {'n': '${subjects.value!.length}'}),
                      style: T.small(context).copyWith(color: context.c.ink900, fontWeight: FontWeight.w800)),
                ),
            ]),
            const SizedBox(height: Sp.s4),
            ...subjects.when(
              loading: () => [
                _grid([for (int i = 0; i < 4; i++) const SkeletonBox(height: _tileHeight, radius: 28)]),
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
                      _grid([
                        for (int i = 0; i < list.length; i++)
                          SubjectTile(
                            key: ValueKey('subj-${list[i].id}'),
                            subject: list[i],
                            s: s,
                            index: i,
                            onTap: () => Navigator.of(context)
                                .push(MaterialPageRoute(builder: (_) => SubjectDetailScreen(subjectId: list[i].id))),
                          ),
                        AddSubjectTile(label: s('subj.add'), index: list.length, onTap: add),
                      ]),
                    ],
            ),
          ],
        ),
      ),
    );
  }
}

const double _tileHeight = 232;

/// Two tiles per row, like the website's grid on a phone.
Widget _grid(List<Widget> tiles) => GridView(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      padding: EdgeInsets.zero,
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 2,
        mainAxisSpacing: 14,
        crossAxisSpacing: 14,
        mainAxisExtent: _tileHeight,
      ),
      children: tiles,
    );
