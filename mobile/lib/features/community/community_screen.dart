import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/classes.dart';
import '../../data/models/social.dart';
import '../../state/class_providers.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/entrance.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/pill_tabs.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';
import '../../widgets/subject_icon.dart';
import '../../widgets/tier_badge.dart';
import 'badges_screen.dart';
import 'community_rules.dart';
import 'new_post_screen.dart';
import 'post_card.dart';
import 'post_detail_screen.dart';

/// Which section of the Community tab is open (Home's points card jumps to the leaderboard).
final communitySectionProvider = StateProvider<int>((ref) => 0);

/// The class community: shared summaries / explanations, the weekly "best of" vote and the leaderboard.
class CommunityScreen extends ConsumerWidget {
  const CommunityScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final section = ref.watch(communitySectionProvider);
    return SafeArea(
      bottom: false,
      child: Stack(children: [
        Column(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s4, Sp.s4, Sp.s3),
            child: Row(children: [
              Expanded(child: Text(s('com.title'), style: T.h1(context))),
              const _MyPointsPill(),
            ]),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: Sp.s4),
            child: PillTabs(
              labels: [s('com.tab_feed'), s('com.tab_best'), s('com.tab_board')],
              index: section,
              dense: true,
              onChanged: (i) => ref.read(communitySectionProvider.notifier).state = i,
            ),
          ),
          const SizedBox(height: Sp.s3),
          Expanded(
            child: AnimatedSwitcher(
              duration: Motion.base,
              switchInCurve: Motion.easeOut,
              child: KeyedSubtree(
                key: ValueKey(section),
                child: switch (section) {
                  1 => const _BestTab(),
                  2 => const _LeaderboardTab(),
                  _ => const _FeedTab(),
                },
              ),
            ),
          ),
        ]),
        if (section == 0)
          PositionedDirectional(
            end: Sp.s4,
            bottom: 110,
            child: _ShareButton(label: s('com.share')),
          ),
      ]),
    );
  }
}

class _MyPointsPill extends ConsumerWidget {
  const _MyPointsPill();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final p = ref.watch(pointsProvider).valueOrNull;
    if (p == null) return const SizedBox.shrink();
    return GestureDetector(
      onTap: () => ref.read(communitySectionProvider.notifier).state = 2,
      child: Container(
        padding: const EdgeInsets.fromLTRB(6, 4, 12, 4),
        decoration: BoxDecoration(
          color: c.glass,
          borderRadius: BorderRadius.circular(Rd.pill),
          border: Border.all(color: c.glassBorder),
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          TierBadge(tier: p.tier.key, size: 26),
          const SizedBox(width: 6),
          Text(s('pts.points', {'n': p.total.round().toString()}),
              style: T.small(context).copyWith(fontWeight: FontWeight.w800, color: c.ink900)),
        ]),
      ),
    );
  }
}

class _ShareButton extends ConsumerWidget {
  final String label;
  const _ShareButton({required this.label});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    return GestureDetector(
      onTap: () async {
        HapticFeedback.mediumImpact();
        final s = ref.read(stringsProvider);
        if (!await ensureCommunityRules(context, ref) || !context.mounted) return;
        final post = await Navigator.of(context)
            .push<CommunityPost>(MaterialPageRoute(builder: (_) => const NewPostScreen()));
        if (post != null) {
          ref.read(feedProvider.notifier).prepend(post);
          if (context.mounted) {
            ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('com.published'))));
          }
        }
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
        decoration: BoxDecoration(
          gradient: c.gradientBrand,
          borderRadius: BorderRadius.circular(Rd.pill),
          boxShadow: c.shadowBrand,
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          const Icon(Icons.edit_note_rounded, color: Colors.white),
          const SizedBox(width: 6),
          Text(label, style: T.body(context).copyWith(color: Colors.white, fontWeight: FontWeight.w800)),
        ]),
      ),
    );
  }
}

// =============================================================================== feed
class _FeedTab extends ConsumerStatefulWidget {
  const _FeedTab();

  @override
  ConsumerState<_FeedTab> createState() => _FeedTabState();
}

class _FeedTabState extends ConsumerState<_FeedTab> {
  final _search = TextEditingController();
  Timer? _debounce;

  @override
  void initState() {
    super.initState();
    _search.text = ref.read(feedFilterProvider).query ?? '';
  }

  @override
  void dispose() {
    _search.dispose();
    _debounce?.cancel();
    super.dispose();
  }

  void _setFilter(FeedFilter f) => ref.read(feedFilterProvider.notifier).state = f;

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final filter = ref.watch(feedFilterProvider);
    final feed = ref.watch(feedProvider);
    final subjects = ref.watch(communitySubjectsProvider).valueOrNull ?? const <CommunitySubject>[];
    final mine = {for (final x in ref.watch(subjectsProvider).valueOrNull ?? const []) x.slug};
    final ordered = [...subjects.where((x) => mine.contains(x.slug)), ...subjects.where((x) => !mine.contains(x.slug))];

    return NotificationListener<ScrollNotification>(
      onNotification: (n) {
        if (n.metrics.pixels > n.metrics.maxScrollExtent - 600) ref.read(feedProvider.notifier).loadMore();
        return false;
      },
      child: RefreshIndicator(
        color: c.accent,
        onRefresh: () => ref.read(feedProvider.notifier).reload(),
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(Sp.s4, 0, Sp.s4, 180),
          children: [
            TextField(
              controller: _search,
              textInputAction: TextInputAction.search,
              onChanged: (v) {
                _debounce?.cancel();
                _debounce = Timer(const Duration(milliseconds: 450), () => _setFilter(filter.copyWith(query: v)));
              },
              decoration: InputDecoration(
                hintText: s('com.search'),
                prefixIcon: const Icon(Icons.search_rounded),
                suffixIcon: IconButton(
                  tooltip: s('com.filter'),
                  onPressed: () => showModalBottomSheet<void>(
                      context: context,
                      isScrollControlled: true,
                      backgroundColor: Colors.transparent,
                      builder: (_) => const _FilterSheet()),
                  icon: Badge(isLabelVisible: filter.extra > 0, label: Text('${filter.extra}'), child: const Icon(Icons.tune_rounded)),
                ),
                isDense: true,
              ),
            ),
            const SizedBox(height: Sp.s3),
            SizedBox(
              height: 40,
              child: ListView(scrollDirection: Axis.horizontal, children: [
                MasarkChip(
                  label: s('com.all_subjects'),
                  selected: filter.subject == null,
                  onTap: () => _setFilter(filter.copyWith(clearSubject: true)),
                ),
                for (final sub in ordered) ...[
                  const SizedBox(width: 8),
                  MasarkChip(
                    label: sub.name,
                    dot: Color(int.parse('FF${sub.color.replaceAll('#', '')}', radix: 16)),
                    selected: filter.subject == sub.slug,
                    onTap: () => _setFilter(filter.copyWith(subject: sub.slug)),
                  ),
                ],
              ]),
            ),
            const SizedBox(height: Sp.s2),
            SizedBox(
              height: 40,
              child: ListView(scrollDirection: Axis.horizontal, children: [
                MasarkChip(
                  label: s('com.sort_new'),
                  icon: Icons.schedule_rounded,
                  selected: filter.sort == 'new' && !filter.mine,
                  onTap: () => _setFilter(filter.copyWith(sort: 'new', mine: false)),
                ),
                const SizedBox(width: 8),
                MasarkChip(
                  label: s('com.sort_top'),
                  icon: Icons.local_fire_department_rounded,
                  selected: filter.sort == 'top' && !filter.mine,
                  onTap: () => _setFilter(filter.copyWith(sort: 'top', mine: false)),
                ),
                const SizedBox(width: 8),
                for (final k in kPostKinds.entries) ...[
                  MasarkChip(
                    label: s('com.${k.key}'),
                    icon: k.value,
                    selected: filter.kind == k.key,
                    onTap: () => _setFilter(filter.kind == k.key ? filter.copyWith(clearKind: true) : filter.copyWith(kind: k.key)),
                  ),
                  const SizedBox(width: 8),
                ],
                MasarkChip(
                  label: s('com.mine'),
                  icon: Icons.person_rounded,
                  selected: filter.mine,
                  onTap: () => _setFilter(filter.copyWith(mine: !filter.mine)),
                ),
              ]),
            ),
            if (filter.topic != null || filter.extra > 0)
              Padding(
                padding: const EdgeInsets.only(top: Sp.s3),
                child: Row(children: [
                  Expanded(
                    child: Text(
                        [
                          if (filter.topic != null) '# ${filter.topic!.name}',
                          if (filter.only != null) s('com.only_${filter.only}'),
                          if (filter.files != null) s('com.files_${filter.files}'),
                          if (filter.days != null) s('com.days_${filter.days}'),
                        ].join(' · '),
                        style: T.h3(context)),
                  ),
                  TextButton(onPressed: () => _setFilter(filter.advanced()), child: Text(s('com.clear'))),
                ]),
              ),
            const SizedBox(height: Sp.s4),
            if (feed.loading && feed.posts.isEmpty)
              for (int i = 0; i < 3; i++)
                const Padding(padding: EdgeInsets.only(bottom: Sp.s3), child: SkeletonBox(height: 220, radius: Rd.lg))
            else if (feed.error != null && feed.posts.isEmpty)
              StateCard(
                icon: Icons.cloud_off_rounded,
                title: s('home.load_error'),
                text: feed.error is ApiException && (feed.error as ApiException).network
                    ? s('common.offline')
                    : s('common.error'),
                actionLabel: s('common.retry'),
                onAction: () => ref.read(feedProvider.notifier).reload(),
              )
            else if (feed.posts.isEmpty)
              StateCard(icon: Icons.forum_rounded, title: s('com.empty_title'), text: s('com.empty_text'))
            else ...[
              for (int i = 0; i < feed.posts.length; i++)
                Entrance(
                  key: ValueKey(feed.posts[i].id),
                  index: i % 8,
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: Sp.s3),
                    child: RepaintBoundary(
                      child: PostCard(
                        post: feed.posts[i],
                        onOpen: () => openPost(context, ref, feed.posts[i]),
                        onChanged: ref.read(feedProvider.notifier).replace,
                        onTopic: (t) => _setFilter(FeedFilter(subject: feed.posts[i].subjectSlug, topic: t)),
                      ),
                    ),
                  ),
                ),
              if (feed.loadingMore)
                const Padding(padding: EdgeInsets.all(Sp.s4), child: Center(child: CircularProgressIndicator())),
            ],
          ],
        ),
      ),
    );
  }
}

/// Topic spaces of the chosen subject, and what else to look for.
class _FilterSheet extends ConsumerWidget {
  const _FilterSheet();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final f = ref.watch(feedFilterProvider);
    final spaces = f.subject == null ? null : ref.watch(spacesProvider(f.subject!));
    void set(FeedFilter x) => ref.read(feedFilterProvider.notifier).state = x;
    Widget title(String key) =>
        Padding(padding: const EdgeInsets.only(top: Sp.s4, bottom: Sp.s2), child: Text(s(key), style: T.h3(context)));
    Widget chip(String key, bool on, VoidCallback tap) => MasarkChip(label: s(key), selected: on, onTap: tap);
    return SheetShell(
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        SheetHeader(icon: Icons.tune_rounded, title: s('com.filter')),
        title('com.topics'),
        if (spaces == null)
          Text(s('com.topics_pick'), style: T.small(context))
        else
          ...spaces.when(
            loading: () => [const SkeletonBox(height: 40, radius: Rd.md)],
            error: (_, __) => [Text(s('common.error'), style: T.small(context))],
            data: (list) => [
              if (list.isEmpty) Text(s('com.topics_none'), style: T.small(context)),
              Wrap(spacing: 8, runSpacing: 8, children: [
                for (final t in list)
                  MasarkChip(
                    label: '${t.name} · ${t.posts}',
                    selected: f.topic?.id == t.id,
                    onTap: () => set(f.advanced(topic: f.topic?.id == t.id ? null : t, files: f.files, only: f.only, days: f.days)),
                  ),
              ]),
            ],
          ),
        title('com.show_only'),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final x in const ['open', 'picked'])
            chip('com.only_$x', f.only == x, () => set(f.advanced(topic: f.topic, files: f.files, only: f.only == x ? null : x, days: f.days))),
          for (final x in const ['image', 'pdf'])
            chip('com.files_$x', f.files == x, () => set(f.advanced(topic: f.topic, files: f.files == x ? null : x, only: f.only, days: f.days))),
        ]),
        title('com.when'),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final x in const [7, 30])
            chip('com.days_$x', f.days == x, () => set(f.advanced(topic: f.topic, files: f.files, only: f.only, days: f.days == x ? null : x))),
        ]),
        const SizedBox(height: Sp.s5),
        BrandButton(label: s('common.done'), onPressed: () => Navigator.of(context).pop()),
      ]),
    );
  }
}

// =============================================================================== best of the week
class _BestTab extends ConsumerWidget {
  const _BestTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final best = ref.watch(bestOfWeekProvider);
    final subjects = ref.watch(communitySubjectsProvider).valueOrNull ?? const <CommunitySubject>[];

    return RefreshIndicator(
      color: c.accent,
      onRefresh: () async {
        ref.invalidate(bestOfWeekProvider);
        try {
          await ref.read(bestOfWeekProvider.future);
        } catch (_) {}
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(Sp.s4, 0, Sp.s4, 130),
        children: best.when(
          loading: () => [const SkeletonBox(height: 160, radius: Rd.lg)],
          error: (e, _) => [
            StateCard(
              icon: Icons.cloud_off_rounded,
              title: s('home.load_error'),
              text: e is ApiException && e.network ? s('common.offline') : s('common.error'),
              actionLabel: s('common.retry'),
              onAction: () => ref.invalidate(bestOfWeekProvider),
            ),
          ],
          data: (b) => [
            // header: the trophy + when voting closes
            Entrance(
              child: GlassCard(
                gradient: const LinearGradient(
                    begin: Alignment.topLeft, end: Alignment.bottomRight,
                    colors: [Color(0xFFF59E0B), Color(0xFFB45309)]),
                child: Row(children: [
                  const Icon(Icons.emoji_events_rounded, color: Colors.white, size: 46),
                  const SizedBox(width: Sp.s3),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(s('com.race_title'), style: T.h2(context).copyWith(color: Colors.white)),
                      Text(b.daysLeft <= 0 ? s('com.week_ends_today') : s('com.week_ends', {'n': '${b.daysLeft}'}),
                          style: T.body(context).copyWith(color: Colors.white.withAlpha(235))),
                      const SizedBox(height: 4),
                      Text(s('com.vote_hint'), style: T.small(context).copyWith(color: Colors.white.withAlpha(220))),
                    ]),
                  ),
                ]),
              ),
            ),
            const SizedBox(height: Sp.s4),
            if (b.race.isEmpty)
              StateCard(icon: Icons.how_to_vote_rounded, title: s('com.race_empty'))
            else
              for (int i = 0; i < b.race.length; i++)
                Entrance(
                  index: i + 1,
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: Sp.s3),
                    child: _RaceCard(race: b.race[i], color: subjectColorOf(b.race[i].slug, subjects), s: s),
                  ),
                ),
            if (b.lastWeek.isNotEmpty) ...[
              SectionTitle(s('com.last_winners')),
              for (final w in b.lastWeek) _WinnerTile(w: w, color: subjectColorOf(w.subjectSlug, subjects), s: s, gold: true),
            ],
            if (b.hallOfFame.length > b.lastWeek.length) ...[
              SectionTitle(s('com.hall')),
              for (final w in b.hallOfFame.where((w) => !b.lastWeek.contains(w)))
                _WinnerTile(w: w, color: subjectColorOf(w.subjectSlug, subjects), s: s),
            ],
          ],
        ),
      ),
    );
  }
}

class _RaceCard extends ConsumerWidget {
  final RaceSubject race;
  final Color color;
  final S s;
  const _RaceCard({required this.race, required this.color, required this.s});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    const medals = [Color(0xFFF59E0B), Color(0xFF94A3B8), Color(0xFFB45309)];
    final top = race.posts.isEmpty ? 1 : race.posts.first.votesThisWeek;
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Container(
            width: 34,
            height: 34,
            decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(10)),
            alignment: Alignment.center,
            child: SubjectIcon(race.slug, size: 20),
          ),
          const SizedBox(width: Sp.s2),
          Expanded(child: Text(race.name, style: T.h3(context))),
        ]),
        const SizedBox(height: Sp.s3),
        for (int i = 0; i < race.posts.length; i++)
          InkWell(
            borderRadius: BorderRadius.circular(12),
            onTap: () => Navigator.of(context)
                .push(MaterialPageRoute(builder: (_) => PostDetailScreen(post: race.posts[i])))
                .then((_) => ref.invalidate(bestOfWeekProvider)),
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 6),
              child: Row(children: [
                Icon(Icons.workspace_premium_rounded, color: medals[i], size: 26),
                const SizedBox(width: Sp.s2),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(race.posts[i].lesson,
                        style: T.body(context).copyWith(fontWeight: FontWeight.w800), maxLines: 1,
                        overflow: TextOverflow.ellipsis),
                    Text(s('com.by', {'name': race.posts[i].author.isMe ? s('com.lb_you') : race.posts[i].author.name}),
                        style: T.tiny(context)),
                    const SizedBox(height: 4),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(Rd.pill),
                      child: TweenAnimationBuilder<double>(
                        tween: Tween(begin: 0, end: race.posts[i].votesThisWeek / (top == 0 ? 1 : top)),
                        duration: const Duration(milliseconds: 900),
                        curve: Motion.easeOut,
                        builder: (_, v, __) => LinearProgressIndicator(
                            value: v, minHeight: 6, backgroundColor: c.recessed, color: color),
                      ),
                    ),
                  ]),
                ),
                const SizedBox(width: Sp.s3),
                Column(children: [
                  Text('${race.posts[i].votesThisWeek}', style: T.h2(context).copyWith(color: medals[i])),
                  if (race.myVote == race.posts[i].id)
                    Icon(Icons.how_to_vote_rounded, size: 14, color: c.accentStrong),
                ]),
              ]),
            ),
          ),
      ]),
    );
  }
}

class _WinnerTile extends ConsumerWidget {
  final Winner w;
  final Color color;
  final S s;
  final bool gold;
  const _WinnerTile({required this.w, required this.color, required this.s, this.gold = false});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s2),
      child: GlassCard(
        padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s3),
        onTap: () async {
          try {
            final p = await ref.read(socialProvider).getPost(w.postId);
            if (context.mounted) {
              Navigator.of(context).push(MaterialPageRoute(builder: (_) => PostDetailScreen(post: p)));
            }
          } catch (_) {}
        },
        child: Row(children: [
          Container(
            width: 42,
            height: 42,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: gold
                  ? const LinearGradient(colors: [Color(0xFFFDE68A), Color(0xFFF59E0B)])
                  : LinearGradient(colors: [color.withAlpha(90), color]),
            ),
            child: Icon(Icons.emoji_events_rounded, color: gold ? const Color(0xFF7C2D12) : Colors.white),
          ),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(w.lesson, style: T.body(context).copyWith(fontWeight: FontWeight.w800), maxLines: 1,
                  overflow: TextOverflow.ellipsis),
              Text('${w.subjectName} · ${s('com.by', {'name': w.isMe ? s('com.lb_you') : w.authorName})}',
                  style: T.tiny(context)),
            ]),
          ),
          Text(s('com.votes', {'n': '${w.votes}'}), style: T.small(context).copyWith(color: c.accentStrong)),
        ]),
      ),
    );
  }
}

// =============================================================================== leaderboard
class _LeaderboardTab extends ConsumerStatefulWidget {
  const _LeaderboardTab();

  @override
  ConsumerState<_LeaderboardTab> createState() => _LeaderboardTabState();
}

class _LeaderboardTabState extends ConsumerState<_LeaderboardTab> {
  String _scope = 'grade'; // grade | all | a class id
  int _period = 0; // week / month / all time
  String _by = 'all'; // all | progress | community | a subject

  static const _periods = ['week', 'month', 'all'], _bys = ['all', 'progress', 'community'];

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final classes = ref.watch(myClassesProvider).valueOrNull?.classes ?? const <ClassInfo>[];
    final subjects = ref.watch(subjectsProvider).valueOrNull ?? const [];
    final inClass = _scope != 'grade' && _scope != 'all';
    final BoardKey key = (
      scope: inClass ? 'class' : _scope,
      period: _periods[_period],
      by: _bys.contains(_by) ? _by : 'all',
      subject: _bys.contains(_by) ? null : _by,
      classId: inClass ? _scope : null,
    );
    final board = ref.watch(leaderboardProvider(key));
    final me = ref.watch(pointsProvider).valueOrNull;

    return RefreshIndicator(
      color: c.accent,
      onRefresh: () async {
        ref.invalidate(leaderboardProvider(key));
        ref.invalidate(pointsProvider);
        try {
          await ref.read(leaderboardProvider(key).future);
        } catch (_) {}
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(Sp.s4, 0, Sp.s4, 130),
        children: [
          if (me != null) Entrance(child: _MyRankCard(p: me, s: s)),
          if (me != null && me.badges.isNotEmpty) ...[
            const SizedBox(height: Sp.s3),
            GlassCard(
              padding: const EdgeInsets.all(Sp.s4),
              onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const BadgesScreen())),
              child: Row(children: [
                Expanded(
                  child: Wrap(spacing: 6, runSpacing: 6, children: [
                    for (final b in [...me.badges]..sort((a, b) => b.level.compareTo(a.level))) BadgeMedal(b, size: 30),
                  ]),
                ),
                const SizedBox(width: Sp.s2),
                Text(s('bdg.title'), style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
              ]),
            ),
          ],
          const SizedBox(height: Sp.s3),
          PillTabs(
              dense: true,
              labels: [s('com.lb_week'), s('com.lb_month'), s('com.lb_all_time')],
              index: _period,
              onChanged: (i) => setState(() => _period = i)),
          const SizedBox(height: Sp.s3),
          SizedBox(
            height: 40,
            child: ListView(scrollDirection: Axis.horizontal, children: [
              for (final (id, name) in [('grade', s('com.lb_grade')), for (final k in classes) (k.id, k.name), ('all', s('com.lb_all'))])
                Padding(
                  padding: const EdgeInsetsDirectional.only(end: 8),
                  child: MasarkChip(label: name, selected: _scope == id, onTap: () => setState(() => _scope = id)),
                ),
            ]),
          ),
          const SizedBox(height: Sp.s2),
          SizedBox(
            height: 40,
            child: ListView(scrollDirection: Axis.horizontal, children: [
              for (final (id, name, icon) in [
                ('all', s('com.by_all'), Icons.star_rounded),
                ('progress', s('com.by_progress'), Icons.keyboard_double_arrow_up_rounded),
                ('community', s('com.by_community'), Icons.volunteer_activism_rounded),
                for (final x in subjects) (x.slug, x.name, Icons.menu_book_rounded),
              ])
                Padding(
                  padding: const EdgeInsetsDirectional.only(end: 8),
                  child: MasarkChip(label: name, icon: icon, selected: _by == id, onTap: () => setState(() => _by = id)),
                ),
            ]),
          ),
          if (_by == 'progress' || _by == 'community')
            Padding(
              padding: const EdgeInsets.fromLTRB(4, Sp.s3, 4, 0),
              child: Text(s('com.by_${_by}_text'), style: T.small(context).copyWith(height: 1.6)),
            ),
          const SizedBox(height: Sp.s4),
          ...board.when(
            loading: () => [const SkeletonBox(height: 260, radius: Rd.lg)],
            error: (e, _) => [
              StateCard(
                icon: Icons.cloud_off_rounded,
                title: s('home.load_error'),
                text: e is ApiException && e.network ? s('common.offline') : s('common.error'),
                actionLabel: s('common.retry'),
                onAction: () => ref.invalidate(leaderboardProvider(key)),
              ),
            ],
            data: (b) {
              if (b.entries.isEmpty) return [StateCard(icon: Icons.leaderboard_rounded, title: s('com.lb_empty'))];
              final podium = b.entries.take(3).toList();
              final rest = b.entries.skip(3).toList();
              final meOutside = b.me != null && !b.entries.any((e) => e.isMe);
              return [
                _Podium(top: podium, s: s),
                const SizedBox(height: Sp.s4),
                for (int i = 0; i < rest.length; i++)
                  Entrance(key: ValueKey('$key${rest[i].uid}'), index: i, child: _RankRow(e: rest[i], s: s)),
                if (meOutside) ...[
                  const Padding(
                      padding: EdgeInsets.symmetric(vertical: 4), child: Center(child: Icon(Icons.more_vert_rounded))),
                  _RankRow(e: b.me!, s: s),
                ],
              ];
            },
          ),
          const SizedBox(height: Sp.s4),
          GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Icon(Icons.help_outline_rounded, color: c.accentStrong, size: 20),
                const SizedBox(width: Sp.s2),
                Text(s('com.how_points'), style: T.h3(context)),
              ]),
              const SizedBox(height: Sp.s2),
              Text(s('com.how_points_text'), style: T.small(context).copyWith(height: 1.8)),
              const SizedBox(height: Sp.s2),
              Row(children: [
                Expanded(child: Text(s('com.lb_hide'), style: T.body(context))),
                Switch(
                  value: me?.hidden ?? false,
                  onChanged: me == null ? null : (v) => ref.read(socialProvider).setLeaderboardHidden(v),
                ),
              ]),
            ]),
          ),
        ],
      ),
    );
  }
}

class _MyRankCard extends StatelessWidget {
  final PointsSummary p;
  final S s;
  const _MyRankCard({required this.p, required this.s});

  @override
  Widget build(BuildContext context) {
    final st = TierStyle.of(p.tier.key);
    final nextKey = p.tier.index + 1 < kTierKeys.length ? kTierKeys[p.tier.index + 1] : null;
    return GlassCard(
      gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [
        Color.lerp(st.colors.first, Colors.black, 0.1)!,
        Color.lerp(st.colors.last, Colors.black, 0.25)!,
      ]),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          TierBadge(tier: p.tier.key, size: 58),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s('tier.${p.tier.key}'), style: T.h2(context).copyWith(color: Colors.white)),
              Text(s('pts.points', {'n': p.total.round().toString()}),
                  style: T.body(context).copyWith(color: Colors.white, fontWeight: FontWeight.w800)),
            ]),
          ),
          Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
            if (p.rankInGrade != null)
              Text('#${p.rankInGrade}', style: T.display(context).copyWith(color: Colors.white, fontSize: 30)),
            Text(s('pts.week', {'n': p.weekPoints.round().toString()}),
                style: T.tiny(context).copyWith(color: Colors.white.withAlpha(230))),
          ]),
        ]),
        const SizedBox(height: Sp.s3),
        ClipRRect(
          borderRadius: BorderRadius.circular(Rd.pill),
          child: TweenAnimationBuilder<double>(
            tween: Tween(begin: 0, end: p.tier.progress),
            duration: const Duration(milliseconds: 1000),
            curve: Motion.easeOut,
            builder: (_, v, __) => LinearProgressIndicator(
                value: v, minHeight: 8, backgroundColor: Colors.white.withAlpha(60),
                valueColor: const AlwaysStoppedAnimation(Colors.white)),
          ),
        ),
        const SizedBox(height: 6),
        Text(
          nextKey == null
              ? s('pts.top')
              : s('pts.next', {'n': '${((p.tier.nextMin ?? 0) - p.total).ceil()}', 'tier': s('tier.$nextKey')}),
          style: T.small(context).copyWith(color: Colors.white.withAlpha(235)),
        ),
      ]),
    );
  }
}

class _Podium extends StatelessWidget {
  final List<LeaderEntry> top;
  final S s;
  const _Podium({required this.top, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    // order on screen: 2nd, 1st, 3rd
    final slots = <(LeaderEntry?, double, Color)>[
      (top.length > 1 ? top[1] : null, 92, const Color(0xFF94A3B8)),
      (top.isNotEmpty ? top[0] : null, 124, const Color(0xFFF59E0B)),
      (top.length > 2 ? top[2] : null, 72, const Color(0xFFB45309)),
    ];
    return SizedBox(
      height: 266,
      child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
        for (int i = 0; i < 3; i++)
          Expanded(
            child: slots[i].$1 == null
                ? const SizedBox.shrink()
                : TweenAnimationBuilder<double>(
                    tween: Tween(begin: 0, end: 1),
                    duration: Duration(milliseconds: 700 + 150 * i),
                    curve: Motion.easeOut,
                    builder: (_, v, child) => Opacity(
                      opacity: v,
                      child: Transform.translate(offset: Offset(0, 30 * (1 - v)), child: child),
                    ),
                    child: Column(mainAxisAlignment: MainAxisAlignment.end, children: [
                      if (i == 1) const Icon(Icons.emoji_events_rounded, color: Color(0xFFF59E0B), size: 30),
                      AuthorAvatar(
                          name: slots[i].$1!.name, uid: slots[i].$1!.uid, tier: slots[i].$1!.tier, size: i == 1 ? 60 : 48),
                      const SizedBox(height: 4),
                      Text(slots[i].$1!.isMe ? s('com.lb_you') : slots[i].$1!.name,
                          style: T.small(context).copyWith(fontWeight: FontWeight.w800, color: c.ink900),
                          maxLines: 1, overflow: TextOverflow.ellipsis),
                      Text(s('pts.points', {'n': slots[i].$1!.score.round().toString()}), style: T.tiny(context)),
                      const SizedBox(height: 6),
                      Container(
                        height: slots[i].$2,
                        margin: const EdgeInsets.symmetric(horizontal: 6),
                        decoration: BoxDecoration(
                          borderRadius: const BorderRadius.vertical(top: Radius.circular(18)),
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            colors: [slots[i].$3, slots[i].$3.withAlpha(60)],
                          ),
                        ),
                        alignment: Alignment.topCenter,
                        padding: const EdgeInsets.only(top: 8),
                        child: Text('${slots[i].$1!.rank}',
                            style: const TextStyle(color: Colors.white, fontSize: 28, fontWeight: FontWeight.w900)),
                      ),
                    ]),
                  ),
          ),
      ]),
    );
  }
}

class _RankRow extends StatelessWidget {
  final LeaderEntry e;
  final S s;
  const _RankRow({required this.e, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s2),
      child: Container(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: e.isMe ? c.accent : Colors.transparent, width: 2),
        ),
        child: GlassCard(
          radius: 18,
          padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s3),
          child: Row(children: [
            SizedBox(width: 34, child: Text('#${e.rank}', style: T.h3(context).copyWith(color: c.ink500))),
            AuthorAvatar(name: e.name, uid: e.uid, tier: e.tier, size: 36),
            const SizedBox(width: Sp.s3),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(e.isMe ? s('com.lb_you') : e.name,
                    style: T.body(context).copyWith(fontWeight: FontWeight.w800), maxLines: 1,
                    overflow: TextOverflow.ellipsis),
                TierChip(tier: e.tier, s: s),
              ]),
            ),
            Text(s('pts.points', {'n': e.score.round().toString()}),
                style: T.body(context).copyWith(fontWeight: FontWeight.w800, color: c.accentStrong)),
          ]),
        ),
      ),
    );
  }
}
