import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../data/models/social.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/brand_logo.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/subject_icon.dart';
import '../../widgets/tier_badge.dart';
import '../classes/classes_screen.dart' show TeacherHomeCard;
import '../academic/study_help_row.dart';
import '../catch_up/catch_up_screen.dart';
import '../community/community_screen.dart';
import '../exam/exam_screen.dart' show ExamHomeCard;
import '../profile/profile_screen.dart';
import '../review/review_screen.dart';

/// The Home cards that come from the learning features: a catch-up banner when the student fell
/// behind (or their plan's progress), today's spaced reviews, and their points & rank.
/// Each one appears only when it has something to say.
class LearningCards extends ConsumerWidget {
  const LearningCards({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final catchUp = ref.watch(catchUpProvider).valueOrNull;
    final today = ref.watch(reviewsDueProvider).valueOrNull;
    final reviews = today?.due ?? const <ReviewDue>[];
    final needs = today?.needsMaterial ?? 0;
    final points = ref.watch(pointsProvider).valueOrNull;
    final plan = catchUp?.plan;
    final showCatchUp = catchUp != null && ((plan != null && !plan.completed) || (plan == null && catchUp.behind));

    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const ExamHomeCard(),
      AnimatedSize(
        duration: Motion.base,
        curve: Motion.easeOut,
        child: showCatchUp
            ? Padding(padding: const EdgeInsets.only(bottom: Sp.s3), child: _CatchUpCard(cu: catchUp, s: s))
            : const SizedBox(width: double.infinity),
      ),
      AnimatedSize(
        duration: Motion.base,
        curve: Motion.easeOut,
        child: reviews.isNotEmpty
            ? Padding(
                padding: const EdgeInsets.only(bottom: Sp.s3), child: _ReviewCard(items: reviews, needs: needs, s: s))
            : needs > 0
                ? Padding(padding: const EdgeInsets.only(bottom: Sp.s3), child: _NeedsMaterialCard(n: needs, s: s))
                : const SizedBox(width: double.infinity),
      ),
      const TeacherHomeCard(),
      const Padding(padding: EdgeInsets.only(bottom: Sp.s3), child: StudyHelpRow()),
      if (points != null) Padding(padding: const EdgeInsets.only(bottom: Sp.s3), child: _PointsCard(p: points, s: s)),
    ]);
  }
}

class _CatchUpCard extends StatelessWidget {
  final CatchUp cu;
  final S s;
  const _CatchUpCard({required this.cu, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final plan = cu.plan;
    void open() => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const CatchUpScreen()));
    if (plan != null) {
      return GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        onTap: open,
        child: Row(children: [
          SizedBox(
            width: 48,
            height: 48,
            child: Stack(alignment: Alignment.center, children: [
              SizedBox.expand(
                child: CircularProgressIndicator(
                    value: plan.progress, strokeWidth: 5, strokeCap: StrokeCap.round,
                    backgroundColor: c.recessed, color: c.accent),
              ),
              Icon(Icons.route_rounded, color: c.accentStrong, size: 22),
            ]),
          ),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s('cu.title'), style: T.h3(context)),
              Text(s('cu.card', {'done': '${plan.doneItems}', 'total': '${plan.totalItems}'}), style: T.small(context)),
            ]),
          ),
          Icon(Directionality.of(context) == TextDirection.rtl ? Icons.chevron_left_rounded : Icons.chevron_right_rounded,
              color: c.ink300),
        ]),
      );
    }
    return GlassCard(
      onTap: open,
      padding: const EdgeInsets.all(Sp.s4),
      gradient: const LinearGradient(
          begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color(0xFFF97316), Color(0xFFDC2626)]),
      child: Row(children: [
        const Icon(Icons.route_rounded, color: Colors.white, size: 36),
        const SizedBox(width: Sp.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(s('cu.banner_title'), style: T.h3(context).copyWith(color: Colors.white)),
            const SizedBox(height: 2),
            Text(s('cu.banner_text', {'n': '${cu.overdueItems}', 'time': fmtMinutes(cu.overdueMinutes, s)}),
                style: T.small(context).copyWith(color: Colors.white.withAlpha(235))),
          ]),
        ),
        const Icon(Icons.arrow_forward_rounded, color: Colors.white),
      ]),
    );
  }
}

class _ReviewCard extends ConsumerWidget {
  final List<ReviewDue> items;
  final int needs; // finished lectures that cannot be reviewed yet
  final S s;
  const _ReviewCard({required this.items, required this.needs, required this.s});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Container(
            width: 40,
            height: 40,
            decoration: BoxDecoration(gradient: c.gradientBrand, borderRadius: BorderRadius.circular(12)),
            child: const Icon(Icons.replay_circle_filled_rounded, color: Colors.white),
          ),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s('rev.title'), style: T.h3(context)),
              Text(s('rev.sub'), style: T.tiny(context), maxLines: 2),
            ]),
          ),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
            decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.pill)),
            child: Text('${items.length}', style: T.small(context).copyWith(fontWeight: FontWeight.w800, color: c.accentStrong)),
          ),
        ]),
        const SizedBox(height: Sp.s3),
        for (final it in items)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Material(
              color: c.recessed,
              borderRadius: BorderRadius.circular(16),
              child: InkWell(
                borderRadius: BorderRadius.circular(16),
                onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => ReviewScreen(item: it))),
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: Sp.s3, vertical: 10),
                  child: Row(children: [
                    Container(
                      width: 32,
                      height: 32,
                      decoration: BoxDecoration(color: Color(hexToArgb(it.color)), borderRadius: BorderRadius.circular(10)),
                      alignment: Alignment.center,
                      child: SubjectIcon(it.subjectSlug, size: 18),
                    ),
                    const SizedBox(width: Sp.s3),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(it.lectureTitle, style: T.body(context).copyWith(fontWeight: FontWeight.w700),
                            maxLines: 1, overflow: TextOverflow.ellipsis),
                        Text(
                          it.overdueDays > 0 ? '${it.subjectName} · ${s('rev.overdue', {'n': '${it.overdueDays}'})}' : it.subjectName,
                          style: T.tiny(context).copyWith(color: it.overdueDays > 0 ? c.bad : c.ink500),
                        ),
                      ]),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                      decoration: BoxDecoration(gradient: c.gradientBrand, borderRadius: BorderRadius.circular(Rd.pill)),
                      child: Text(s('rev.start'),
                          style: T.small(context).copyWith(color: Colors.white, fontWeight: FontWeight.w800)),
                    ),
                  ]),
                ),
              ),
            ),
          ),
        if (needs > 0) ...[
          const SizedBox(height: Sp.s3),
          Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Icon(Icons.edit_note_rounded, size: 18, color: c.accentStrong),
            const SizedBox(width: 6),
            Expanded(
              child: Text('${s('rev.needs_title', {'n': '$needs'})}. ${s('lec.review_hint')}',
                  style: T.tiny(context).copyWith(height: 1.5)),
            ),
          ]),
        ],
      ]),
    );
  }
}

/// No review can run yet: the finished lectures have no notes and no "Test yourself" chat.
class _NeedsMaterialCard extends ConsumerWidget {
  final int n;
  final S s;
  const _NeedsMaterialCard({required this.n, required this.s});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      onTap: () => ref.read(tabRequestProvider.notifier).state = 1, // the subjects: open a lecture
      child: Row(children: [
        Container(
          width: 44,
          height: 44,
          decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(14)),
          child: Icon(Icons.sticky_note_2_outlined, color: c.accentStrong),
        ),
        const SizedBox(width: Sp.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(s('rev.needs_title', {'n': '$n'}), style: T.h3(context)),
            const SizedBox(height: 2),
            Text(s('rev.needs_text'), style: T.small(context).copyWith(height: 1.5)),
          ]),
        ),
      ]),
    );
  }
}

class _PointsCard extends ConsumerWidget {
  final PointsSummary p;
  final S s;
  const _PointsCard({required this.p, required this.s});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    final st = TierStyle.of(p.tier.key);
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      onTap: () {
        ref.read(communitySectionProvider.notifier).state = 2;
        ref.read(tabRequestProvider.notifier).state = 4;
      },
      child: Row(children: [
        TierBadge(tier: p.tier.key, size: 46),
        const SizedBox(width: Sp.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Text(s('tier.${p.tier.key}'), style: T.h3(context).copyWith(color: st.colors.last)),
              const SizedBox(width: 8),
              Text(s('pts.points', {'n': p.total.round().toString()}),
                  style: T.small(context).copyWith(fontWeight: FontWeight.w800, color: c.ink900)),
            ]),
            const SizedBox(height: 6),
            ClipRRect(
              borderRadius: BorderRadius.circular(Rd.pill),
              child: LinearProgressIndicator(
                  value: p.tier.progress, minHeight: 6, backgroundColor: c.recessed, color: st.colors.last),
            ),
          ]),
        ),
        const SizedBox(width: Sp.s3),
        if (p.rankInGrade != null)
          Column(children: [
            Text('#${p.rankInGrade}', style: T.h2(context).copyWith(color: c.accentStrong)),
            Text(s('pts.week', {'n': p.weekPoints.round().toString()}), style: T.tiny(context)),
          ]),
      ]),
    );
  }
}

/// Home header button: opens the account page (profile & settings) now that Community has the tab.
class AccountButton extends ConsumerWidget {
  const AccountButton({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    return GestureDetector(
      onTap: () => Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => Scaffold(
          appBar: AppBar(
            backgroundColor: Colors.transparent,
            elevation: 0,
            scrolledUnderElevation: 0,
            title: Text(s('home.profile'), style: T.h3(context)),
          ),
          body: const ProfileScreen(),
        ),
      )),
      child: Stack(clipBehavior: Clip.none, children: [
        const BrandLogo(size: BrandLogoSize.md),
        PositionedDirectional(
          end: -4,
          bottom: -4,
          child: Container(
            width: 24,
            height: 24,
            decoration: BoxDecoration(
              color: c.card,
              shape: BoxShape.circle,
              border: Border.all(color: c.accent, width: 1.5),
            ),
            child: Icon(Icons.person_rounded, size: 15, color: c.accentStrong),
          ),
        ),
      ]),
    );
  }
}
