import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/social.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/check_circle.dart';
import '../../widgets/common.dart';
import '../../widgets/entrance.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/pill_tabs.dart';
import '../../widgets/skeleton_box.dart';

/// "Fallen behind? We'll get you back": overdue work spread over the next days within the
/// student's study time. Ticks here are the same ticks as everywhere else.
class CatchUpScreen extends ConsumerStatefulWidget {
  const CatchUpScreen({super.key});

  @override
  ConsumerState<CatchUpScreen> createState() => _CatchUpScreenState();
}

class _CatchUpScreenState extends ConsumerState<CatchUpScreen> {
  static const _dayChoices = [5, 7, 10];
  int _days = 1; // index into _dayChoices
  bool _busy = false;
  final Set<String> _justDone = {};

  void _error(Object e) {
    final s = ref.read(stringsProvider);
    ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e is ApiException && e.network ? s('common.offline') : s('common.error'))));
  }

  Future<void> _make() async {
    setState(() => _busy = true);
    try {
      await ref.read(socialProvider).buildCatchUp(_dayChoices[_days]);
      HapticFeedback.mediumImpact();
    } catch (e) {
      if (mounted) _error(e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _tick(CatchUpItem it) async {
    final key = '${it.lectureId}:${it.kind}';
    HapticFeedback.mediumImpact();
    setState(() => _justDone.add(key));
    try {
      await ref.read(actionsProvider).setLectureFlag(it.enrollmentId, it.lectureId,
          watch: it.isWatch ? true : null, homework: it.isWatch ? null : true);
    } catch (e) {
      if (mounted) {
        setState(() => _justDone.remove(key));
        _error(e);
      }
    }
  }

  Future<void> _cancel() async {
    try {
      await ref.read(socialProvider).cancelCatchUp();
    } catch (e) {
      if (mounted) _error(e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final data = ref.watch(catchUpProvider);
    ref.listen(catchUpProvider, (_, next) {
      if (next.hasValue && !next.isLoading && _justDone.isNotEmpty) setState(_justDone.clear);
    });

    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6),
          children: [
            Row(children: [
              IconButton(icon: Icon(Icons.arrow_back_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
              Expanded(child: Text(s('cu.title'), style: T.h1(context))),
            ]),
            const SizedBox(height: Sp.s2),
            ...data.when(
              loading: () => const [SkeletonBox(height: 220, radius: Rd.lg)],
              error: (e, _) => [
                StateCard(
                  icon: Icons.cloud_off_rounded,
                  title: s('home.load_error'),
                  text: e is ApiException && e.network ? s('common.offline') : s('common.error'),
                  actionLabel: s('common.retry'),
                  onAction: () => ref.invalidate(catchUpProvider),
                ),
              ],
              data: (cu) => cu.plan == null ? _intro(s, c, cu) : _plan(s, c, cu, cu.plan!),
            ),
          ],
        ),
      ),
    );
  }

  List<Widget> _intro(S s, MasarkColors c, CatchUp cu) {
    if (!cu.behind && cu.overdueItems == 0) {
      return [StateCard(icon: Icons.celebration_rounded, title: s('cu.none'))];
    }
    return [
      Entrance(
        child: GlassCard(
          gradient: c.gradientBrand,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Icon(Icons.route_rounded, color: Colors.white, size: 40),
            const SizedBox(height: Sp.s3),
            Text(s('cu.banner_title'), style: T.h2(context).copyWith(color: Colors.white)),
            const SizedBox(height: Sp.s2),
            Text(s('cu.intro'), style: T.body(context).copyWith(color: Colors.white.withAlpha(235), height: 1.7)),
            const SizedBox(height: Sp.s4),
            Wrap(spacing: 8, runSpacing: 8, children: [
              _whitePill(s('cu.overdue', {'n': '${cu.overdueItems}'})),
              _whitePill(s('cu.work', {'time': fmtMinutes(cu.overdueMinutes, s)})),
              if (cu.oldestDays > 0) _whitePill(s('cu.oldest', {'n': '${cu.oldestDays}'})),
            ]),
          ]),
        ),
      ),
      const SizedBox(height: Sp.s5),
      Entrance(index: 1, child: Text(s('cu.days'), style: T.h3(context))),
      const SizedBox(height: Sp.s3),
      Entrance(
        index: 2,
        child: PillTabs(
          labels: [for (final d in _dayChoices) s('cu.days_n', {'n': '$d'})],
          index: _days,
          onChanged: (i) => setState(() => _days = i),
        ),
      ),
      const SizedBox(height: Sp.s5),
      Entrance(
        index: 3,
        child: BrandButton(label: s('cu.make'), icon: Icons.auto_fix_high_rounded, loading: _busy, onPressed: _make),
      ),
    ];
  }

  Widget _whitePill(String text) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 5),
        decoration: BoxDecoration(color: Colors.white.withAlpha(46), borderRadius: BorderRadius.circular(Rd.pill)),
        child: Text(text, style: T.small(context).copyWith(color: Colors.white, fontWeight: FontWeight.w800)),
      );

  List<Widget> _plan(S s, MasarkColors c, CatchUp cu, CatchUpPlan plan) {
    final todayIso = plan.today.isEmpty ? toIso(DateTime.now()) : plan.today;
    final done = plan.doneItems + _justDone.length;
    final progress = plan.totalItems == 0 ? 0.0 : math.min(1.0, done / plan.totalItems);
    return [
      Entrance(
        child: GlassCard(
          child: Row(children: [
            SizedBox(
              width: 86,
              height: 86,
              child: TweenAnimationBuilder<double>(
                tween: Tween(end: progress),
                duration: const Duration(milliseconds: 900),
                curve: Motion.easeOut,
                builder: (_, v, __) => Stack(alignment: Alignment.center, children: [
                  SizedBox.expand(
                    child: CircularProgressIndicator(
                      value: v,
                      strokeWidth: 9,
                      strokeCap: StrokeCap.round,
                      backgroundColor: c.recessed,
                      color: plan.completed ? c.good : c.accent,
                    ),
                  ),
                  Text('${(v * 100).round()}%', style: T.h2(context)),
                ]),
              ),
            ),
            const SizedBox(width: Sp.s4),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(plan.completed ? s('cu.done_title') : s('cu.title'), style: T.h2(context)),
                const SizedBox(height: 4),
                Text(
                  plan.completed
                      ? s('cu.done_text')
                      : s('cu.progress', {'done': '$done', 'total': '${plan.totalItems}'}),
                  style: T.body(context),
                ),
                if (plan.pointsEarned > 0)
                  Text(s('rev.plus', {'n': '${plan.pointsEarned}'}),
                      style: T.body(context).copyWith(color: c.good, fontWeight: FontWeight.w800)),
              ]),
            ),
          ]),
        ),
      ),
      if (!plan.fits) ...[
        const SizedBox(height: Sp.s3),
        Text(s('cu.longer', {'n': '${plan.daysRequested}'}), style: T.small(context)),
      ],
      const SizedBox(height: Sp.s4),
      for (int d = 0; d < plan.days.length; d++)
        Entrance(
          key: ValueKey('cu-${plan.days[d].date}'),
          index: d + 1,
          child: Padding(
            padding: const EdgeInsets.only(bottom: Sp.s3),
            child: _DayCard(
              day: plan.days[d],
              index: d,
              isToday: plan.days[d].date == todayIso,
              isPast: plan.days[d].date.compareTo(todayIso) < 0,
              s: s,
              justDone: _justDone,
              onTick: _tick,
            ),
          ),
        ),
      const SizedBox(height: Sp.s3),
      Row(children: [
        Expanded(
          child: BrandButton(
              label: s('cu.rebuild'), small: true, kind: BrandButtonKind.ghost, icon: Icons.refresh_rounded,
              onPressed: _busy ? null : _make),
        ),
        const SizedBox(width: Sp.s2),
        Expanded(
          child: BrandButton(label: s('cu.cancel'), small: true, kind: BrandButtonKind.outline, onPressed: _cancel),
        ),
      ]),
    ];
  }
}

class _DayCard extends StatelessWidget {
  final CatchUpDay day;
  final int index;
  final bool isToday, isPast;
  final S s;
  final Set<String> justDone;
  final void Function(CatchUpItem) onTick;
  const _DayCard({
    required this.day,
    required this.index,
    required this.isToday,
    required this.isPast,
    required this.s,
    required this.justDone,
    required this.onTick,
  });

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final d = parseDay(day.date);
    final allDone = day.items.every((i) => i.done || justDone.contains('${i.lectureId}:${i.kind}'));
    return Container(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: isToday ? c.accent : Colors.transparent, width: 2),
      ),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        radius: 22,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
              decoration: BoxDecoration(
                gradient: isToday ? c.gradientBrand : null,
                color: isToday ? null : c.recessed,
                borderRadius: BorderRadius.circular(Rd.pill),
              ),
              child: Text(isToday ? s('cu.today') : s('cu.day', {'n': '${index + 1}'}),
                  style: T.tiny(context).copyWith(color: isToday ? Colors.white : c.ink700, fontWeight: FontWeight.w800)),
            ),
            const SizedBox(width: Sp.s2),
            if (d != null) Text('${s.dayLong(d.weekday - 1)} ${d.day}/${d.month}', style: T.small(context)),
            const Spacer(),
            if (allDone)
              Icon(Icons.check_circle_rounded, color: c.good, size: 20)
            else
              Text(fmtMinutes(day.minutes, s), style: T.tiny(context)),
          ]),
          const SizedBox(height: Sp.s2),
          for (final it in day.items)
            InkWell(
              borderRadius: BorderRadius.circular(12),
              onTap: (it.done || justDone.contains('${it.lectureId}:${it.kind}')) ? null : () => onTick(it),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Row(children: [
                  CheckCircle(done: it.done || justDone.contains('${it.lectureId}:${it.kind}')),
                  const SizedBox(width: Sp.s3),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('${it.subjectName} · ${it.lectureTitle}',
                          style: T.body(context).copyWith(
                            fontWeight: FontWeight.w700,
                            decoration: it.done ? TextDecoration.lineThrough : null,
                            color: it.done ? c.ink500 : c.ink900,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis),
                      Text(s(it.isWatch ? 'home.kind.watch' : 'home.kind.homework'), style: T.tiny(context)),
                    ]),
                  ),
                  Text(fmtMinutes(it.minutes, s), style: T.tiny(context)),
                ]),
              ),
            ),
          if (isPast && !allDone)
            Text(s('rev.overdue', {'n': '${DateTime.now().difference(d ?? DateTime.now()).inDays}'}),
                style: T.tiny(context).copyWith(color: c.bad)),
        ]),
      ),
    );
  }
}
