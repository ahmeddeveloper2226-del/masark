import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/app_text_field.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/check_circle.dart';
import '../../widgets/entrance.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/subject_group.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';
import '../training/session_screen.dart';
import '../training/training_screen.dart';

/// This week's study plan. The schedule is computed by the backend's planner engine from the
/// student's real lectures; the AI only writes the (fact-checked) summary and day tips.
class PlanScreen extends ConsumerStatefulWidget {
  const PlanScreen({super.key});

  @override
  ConsumerState<PlanScreen> createState() => _PlanScreenState();
}

class _PlanScreenState extends ConsumerState<PlanScreen> {
  final _note = TextEditingController();
  final Map<String, bool> _ticks = {}; // optimistic ticks until the refreshed plan arrives
  String? _day; // selected "YYYY-MM-DD"
  bool _generating = false;

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  void _toast(String text) {
    if (mounted) {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(text)));
    }
  }

  Future<void> _generate({required bool force, String? note}) async {
    final s = ref.read(stringsProvider);
    setState(() => _generating = true);
    try {
      await ref.read(actionsProvider).generatePlan(force: force, note: note);
      _ticks.clear();
      _note.clear();
      if (force) _toast(s('plan.updated'));
    } on ApiException catch (e) {
      if (e.status == 422) {
        _toast(s('plan.nothing'));
      } else if (e.network) {
        _toast(s('common.offline'));
      } else if (e.status == 429) {
        _toast(s('common.too_many'));
      } else {
        _toast(s('common.error'));
      }
    } finally {
      if (mounted) setState(() => _generating = false);
    }
  }

  Future<void> _openRegenerate() async {
    final s = ref.read(stringsProvider);
    final note = TextEditingController();
    final go = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => SheetShell(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
          Text(s('plan.regenerate'), style: T.h2(ctx)),
          const SizedBox(height: Sp.s2),
          Text(s('plan.regenerate_text'), style: T.muted(ctx)),
          const SizedBox(height: Sp.s4),
          AppTextField(
              controller: note, label: s('plan.note_label'), hint: s('plan.note_hint'), maxLines: 3, maxLength: 500),
          BrandButton(
              label: s('plan.regenerate'), icon: Icons.auto_awesome, onPressed: () => Navigator.of(ctx).pop(true)),
        ]),
      ),
    );
    final text = note.text;
    // dispose after the sheet's closing animation, which still shows the field
    Future.delayed(const Duration(milliseconds: 600), note.dispose);
    if (go == true) await _generate(force: true, note: text);
  }

  Future<void> _toggle(PlanTask t) async {
    final s = ref.read(stringsProvider);
    final next = !(_ticks[t.id] ?? t.isDone);
    HapticFeedback.selectionClick();
    setState(() => _ticks[t.id] = next);
    try {
      await ref.read(actionsProvider).setPlanTask(t.id, next);
      if (next) _toast(s('home.done_toast'));
    } on ApiException catch (e) {
      if (mounted) setState(() => _ticks.remove(t.id));
      _toast(e.network ? s('common.offline') : s('common.error'));
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final planAsync = ref.watch(planProvider);
    ref.watch(subjectsProvider); // subject colours for the group cards

    ref.listen<AsyncValue<StudyPlan?>>(planProvider, (prev, next) {
      final p = next.valueOrNull;
      if (p != null && !next.isLoading && mounted) {
        // the server's version wins once it agrees with what we ticked
        setState(() => _ticks.removeWhere((id, v) => p.tasks.any((t) => t.id == id && t.isDone == v)));
      }
    });

    Widget body;
    if (_generating) {
      body = _Generating(s: s);
    } else if (planAsync.isLoading && !planAsync.hasValue) {
      body = const Column(children: [
        SkeletonBox(height: 120, radius: Rd.lg),
        SizedBox(height: Sp.s4),
        SkeletonBox(height: 64, radius: Rd.lg),
        SizedBox(height: Sp.s3),
        SkeletonBox(height: 78, radius: Rd.lg),
        SizedBox(height: Sp.s3),
        SkeletonBox(height: 78, radius: Rd.lg),
      ]);
    } else if (planAsync.hasError && !planAsync.hasValue) {
      final network = planAsync.error is ApiException && (planAsync.error as ApiException).network;
      body = StateCard(
        icon: Icons.cloud_off_rounded,
        title: s('home.load_error'),
        text: network ? s('common.offline') : s('common.error'),
        actionLabel: s('common.retry'),
        onAction: () => ref.invalidate(planProvider),
      );
    } else {
      final plan = planAsync.valueOrNull;
      body = plan == null ? _empty(s) : _planView(s, _applyTicks(plan));
    }

    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        color: context.c.accent,
        onRefresh: () async {
          ref.invalidate(planProvider);
          try {
            await ref.read(planProvider.future);
          } catch (_) {}
        },
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s4, Sp.s4, 120),
          children: [
            _header(s, planAsync.valueOrNull),
            const SizedBox(height: Sp.s4),
            AnimatedSwitcher(duration: Motion.base, child: KeyedSubtree(key: ValueKey(_generating), child: body)),
          ],
        ),
      ),
    );
  }

  StudyPlan _applyTicks(StudyPlan p) {
    var out = p;
    _ticks.forEach((id, v) {
      final match = p.tasks.where((t) => t.id == id);
      if (match.isNotEmpty) out = out.withTask(match.first.copyWith(isDone: v));
    });
    return out;
  }

  Widget _header(S s, StudyPlan? plan) {
    final c = context.c;
    final p = plan == null ? null : _applyTicks(plan);
    return Row(children: [
      Expanded(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(s('plan.title'), style: T.h1(context)),
          if (p != null && p.tasks.isNotEmpty)
            Text(
              s('plan.subtitle',
                  {'done': '${p.doneCount}', 'total': '${p.tasks.length}', 'time': fmtMinutes(p.minutesLeft, s)}),
              style: T.muted(context),
            ),
        ]),
      ),
      if (p != null)
        IconButton.filledTonal(
          tooltip: s('plan.regenerate'),
          style: IconButton.styleFrom(backgroundColor: c.recessed),
          onPressed: _generating ? null : _openRegenerate,
          icon: Icon(Icons.refresh_rounded, color: c.accentStrong),
        ),
    ]);
  }

  // ---------------------------------------------------------------- empty
  Widget _empty(S s) {
    final c = context.c;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      GlassCard(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Center(
            child: Container(
              width: 72,
              height: 72,
              decoration: BoxDecoration(gradient: c.gradientBrand, shape: BoxShape.circle, boxShadow: c.shadowBrand),
              child: const Icon(Icons.event_note_rounded, color: Colors.white, size: 34),
            ),
          ),
          const SizedBox(height: Sp.s4),
          Text(s('plan.empty_title'), style: T.h2(context), textAlign: TextAlign.center),
          const SizedBox(height: Sp.s2),
          Text(s('plan.empty_text'), style: T.muted(context), textAlign: TextAlign.center),
          const SizedBox(height: Sp.s5),
          AppTextField(
              controller: _note,
              label: '${s('plan.note_label')} (${s('common.optional')})',
              hint: s('plan.note_hint'),
              maxLines: 3,
              maxLength: 500),
          BrandButton(
            label: s('plan.generate'),
            icon: Icons.auto_awesome,
            loading: _generating,
            onPressed: _generating ? null : () => _generate(force: false, note: _note.text),
          ),
        ]),
      ),
    ]);
  }

  // ---------------------------------------------------------------- plan
  Widget _planView(S s, StudyPlan plan) {
    final c = context.c;
    final lang = s.lang;
    final week = _weekDays(plan);
    final todayIso = toIso(DateTime.now());
    final selected = _day != null && week.contains(_day)
        ? _day!
        : (week.contains(todayIso) ? todayIso : (plan.days.isNotEmpty ? plan.days.first : week.first));
    final dayTasks = plan.tasksOn(selected);
    final note = plan.dayNotes[selected]?.of(lang) ?? '';

    final changes = ref.watch(planChangesProvider).valueOrNull ?? 0;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      if (changes > 0)
        Padding(
          padding: const EdgeInsets.only(bottom: Sp.s3),
          child: GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            onTap: _openRegenerate,
            child: Row(children: [
              Icon(Icons.trending_down_rounded, color: c.bad),
              const SizedBox(width: Sp.s3),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(s('plan.changes', {'n': '$changes'}), style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
                  Text(s('plan.changes_go'),
                      style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
                ]),
              ),
            ]),
          ),
        ),
      // summary
      GlassCard(
        gradient: c.gradientBrand,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            const Icon(Icons.auto_awesome, color: Colors.white, size: 18),
            const SizedBox(width: 6),
            Expanded(
              child: Text(
                plan.generatedBy.contains('ai') ? s('plan.badge_ai') : s('plan.badge_code'),
                style: T.tiny(context).copyWith(color: Colors.white.withAlpha(220)),
              ),
            ),
          ]),
          const SizedBox(height: Sp.s2),
          Text(plan.summary.of(lang),
              style: T.body(context).copyWith(color: Colors.white, fontWeight: FontWeight.w700)),
          const SizedBox(height: Sp.s3),
          ClipRRect(
            borderRadius: BorderRadius.circular(Rd.pill),
            child: LinearProgressIndicator(
              value: plan.tasks.isEmpty ? 0 : plan.doneCount / plan.tasks.length,
              minHeight: 8,
              backgroundColor: Colors.white.withAlpha(60),
              valueColor: const AlwaysStoppedAnimation(Colors.white),
            ),
          ),
        ]),
      ),
      const SizedBox(height: Sp.s4),
      // week strip
      SizedBox(
        height: 84,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          itemCount: week.length,
          separatorBuilder: (_, __) => const SizedBox(width: 8),
          itemBuilder: (_, i) {
            final iso = week[i];
            final d = parseDay(iso)!;
            final ts = plan.tasksOn(iso);
            final allDone = ts.isNotEmpty && ts.every((t) => t.isDone);
            final isSel = iso == selected;
            final remaining = ts.isEmpty ? '–' : '${ts.where((t) => !t.isDone).length}';
            return GestureDetector(
              onTap: () {
                if (iso != selected) HapticFeedback.selectionClick();
                setState(() => _day = iso);
              },
              // v: 0 = normal day, 1 = selected. The brand gradient fades in OVER the plain card
              // (a colour can't be blended into a gradient smoothly), the text fades to white and
              // the pill gives a small pop.
              child: TweenAnimationBuilder<double>(
                tween: Tween(end: isSel ? 1 : 0),
                duration: Motion.base,
                curve: Motion.easeOut,
                builder: (context, v, _) {
                  final ink = Color.lerp(c.ink900, Colors.white, v)!;
                  final muted = Color.lerp(c.ink500, Colors.white, v)!;
                  return Transform.scale(
                    scale: 1 + 0.04 * v,
                    child: SizedBox(
                      width: 58,
                      child: Stack(fit: StackFit.expand, children: [
                        DecoratedBox(
                          decoration: BoxDecoration(
                            color: c.card,
                            borderRadius: BorderRadius.circular(20),
                            border: Border.all(color: iso == todayIso ? c.accent : c.border, width: 1.5),
                          ),
                        ),
                        Opacity(
                          opacity: v,
                          child: DecoratedBox(
                            decoration: BoxDecoration(
                              gradient: c.gradientBrand,
                              borderRadius: BorderRadius.circular(20),
                              boxShadow: c.shadowBrand,
                            ),
                          ),
                        ),
                        Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                          Text(s.dayShort(d.weekday - 1), style: T.tiny(context).copyWith(color: muted)),
                          Text('${d.day}', style: T.h2(context).copyWith(color: ink, height: 1.2)),
                          const SizedBox(height: 2),
                          allDone
                              ? Icon(Icons.check_circle_rounded, size: 14, color: Color.lerp(c.good, Colors.white, v))
                              : Text(remaining,
                                  style: T.tiny(context).copyWith(color: Color.lerp(c.accentStrong, Colors.white, v))),
                        ]),
                      ]),
                    ),
                  );
                },
              ),
            );
          },
        ),
      ),
      const SizedBox(height: Sp.s4),
      // the chosen day's note + tasks: the old day fades out while the new one fades in, and the
      // height glides, so nothing below jumps
      AnimatedSize(
        duration: Motion.base,
        curve: Motion.easeOut,
        alignment: Alignment.topCenter,
        child: AnimatedSwitcher(
          duration: const Duration(milliseconds: 220),
          switchInCurve: Curves.easeOut,
          switchOutCurve: Curves.easeIn,
          layoutBuilder: (current, previous) => Stack(
            alignment: Alignment.topCenter,
            children: [...previous, if (current != null) current],
          ),
          child: Column(
            key: ValueKey('day-$selected'),
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (note.isNotEmpty && dayTasks.isNotEmpty)
                Container(
                  margin: const EdgeInsets.only(bottom: Sp.s3),
                  padding: const EdgeInsets.all(Sp.s3),
                  decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
                  child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Icon(Icons.lightbulb_outline_rounded, color: c.accentStrong, size: 20),
                    const SizedBox(width: Sp.s2),
                    Expanded(child: Text(note, style: T.small(context).copyWith(color: c.ink700))),
                  ]),
                ),
              if (dayTasks.isEmpty)
                StateCard(icon: Icons.weekend_rounded, title: s('plan.no_tasks_day'))
              else ...[
                if (dayTasks.every((t) => t.isDone))
                  Padding(
                    padding: const EdgeInsets.only(bottom: Sp.s3),
                    child: Text(s('plan.day_done'),
                        style: T.h3(context).copyWith(color: c.good), textAlign: TextAlign.center),
                  ),
                // one card per subject; picking another day cascades that day's subjects in
                ...() {
                  final groups = groupBySubject(dayTasks, (PlanTask t) => t.subjectSlug);
                  return [
                    for (int i = 0; i < groups.length; i++)
                      Entrance(
                        key: ValueKey('$selected-${groups[i].first.subjectSlug}'),
                        index: i,
                        offset: 10,
                        step: const Duration(milliseconds: 40),
                        child: Padding(
                          padding: const EdgeInsets.only(bottom: Sp.s3),
                          child: SubjectGroupCard(
                            name: groups[i].first.subjectName,
                            color: _subjectColor(groups[i].first.subjectSlug),
                            count: s('group.done_of', {
                              'done': '${groups[i].where((t) => t.isDone).length}',
                              'total': '${groups[i].length}',
                            }),
                            children: [
                              for (final t in groups[i]) _PlanTaskTile(task: t, s: s, onToggle: () => _toggle(t)),
                            ],
                          ),
                        ),
                      ),
                  ];
                }(),
              ],
            ],
          ),
        ),
      ),
      if (plan.warnings.isNotEmpty) ...[
        SectionTitle(s('plan.warnings')),
        for (final w in plan.warnings)
          Container(
            margin: const EdgeInsets.only(bottom: Sp.s2),
            padding: const EdgeInsets.all(Sp.s3),
            decoration: BoxDecoration(
              color: w.code == 'exam_risk' || w.code == 'late_homework' ? c.badBg : c.recessed,
              borderRadius: BorderRadius.circular(Rd.md),
            ),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Icon(Icons.info_outline_rounded,
                  size: 20, color: w.code == 'exam_risk' || w.code == 'late_homework' ? c.bad : c.accentStrong),
              const SizedBox(width: Sp.s2),
              Expanded(child: Text(w.text.of(lang), style: T.small(context).copyWith(color: c.ink700))),
            ]),
          ),
      ],
      if (plan.unscheduled.isNotEmpty) ...[
        SectionTitle(s('plan.unscheduled')),
        GlassCard(
          padding: const EdgeInsets.all(Sp.s4),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(s('plan.unscheduled_text'), style: T.small(context)),
            const SizedBox(height: Sp.s2),
            for (final group in groupBySubject(plan.unscheduled.take(12), (UnscheduledItem u) => u.subjectName)) ...[
              Padding(
                padding: const EdgeInsets.only(top: Sp.s2, bottom: 2),
                child: Row(children: [
                  Container(
                    width: 10,
                    height: 10,
                    decoration:
                        BoxDecoration(color: _subjectColorByName(group.first.subjectName), shape: BoxShape.circle),
                  ),
                  const SizedBox(width: 6),
                  Text(group.first.subjectName,
                      style: T.small(context).copyWith(color: c.ink900, fontWeight: FontWeight.w800)),
                ]),
              ),
              for (final u in group)
                Padding(
                  padding: const EdgeInsetsDirectional.only(start: 16, top: 4, bottom: 4),
                  child: Row(children: [
                    Icon(u.kind == 'watch' ? Icons.play_circle_outline_rounded : Icons.edit_note_rounded,
                        size: 18, color: c.ink500),
                    const SizedBox(width: Sp.s2),
                    Expanded(
                      child: Text(u.lectureTitle,
                          style: T.small(context).copyWith(color: c.ink700),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis),
                    ),
                    Text(fmtMinutes(u.minutes, s), style: T.tiny(context)),
                  ]),
                ),
            ],
          ]),
        ),
      ],
      const SizedBox(height: Sp.s4),
      Text(s('plan.stale_hint'), style: T.tiny(context), textAlign: TextAlign.center),
    ]);
  }

  Color _subjectColor(String slug) {
    final list = ref.read(subjectsProvider).valueOrNull ?? const <Subject>[];
    for (final x in list) {
      if (x.slug == slug) return Color(hexToArgb(x.color));
    }
    return context.c.accent;
  }

  Color _subjectColorByName(String name) {
    final list = ref.read(subjectsProvider).valueOrNull ?? const <Subject>[];
    for (final x in list) {
      if (x.name == name) return Color(hexToArgb(x.color));
    }
    return context.c.accent;
  }

  /// Every date of the planned week (week_start..week_end), so empty days show too.
  List<String> _weekDays(StudyPlan plan) {
    final start = parseDay(plan.weekStart), end = parseDay(plan.weekEnd);
    if (start == null || end == null || end.isBefore(start)) {
      return plan.days.isEmpty ? [toIso(DateTime.now())] : plan.days;
    }
    final out = <String>[];
    for (var d = start; !d.isAfter(end); d = DateTime(d.year, d.month, d.day + 1)) {
      out.add(toIso(d));
    }
    return out;
  }
}

class _PlanTaskTile extends StatelessWidget {
  final PlanTask task;
  final S s;
  final VoidCallback onToggle;
  const _PlanTaskTile({required this.task, required this.s, required this.onToggle});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final done = task.isDone;
    final reason = task.reason;
    final bad = reason == 'overdue' || reason == 'late';
    return InkWell(
      // a training session opens (finishing it ticks it here); the circle still ticks by hand
      onTap: task.isPractice && !done
          ? () => Navigator.of(context).push(MaterialPageRoute<void>(
              builder: (_) => task.kind == 'training'
                  ? SessionScreen(topicId: task.topicId!, topicName: task.lectureTitle ?? task.subjectName, kind: 'training')
                  : const TrainingScreen()))
          : onToggle,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s3),
        child: Row(children: [
          task.isPractice ? GestureDetector(onTap: onToggle, child: CheckCircle(done: done)) : CheckCircle(done: done),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Opacity(
              opacity: done ? 0.55 : 1,
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Wrap(spacing: 6, runSpacing: 4, children: [
                  TagPill(text: s(task.isPractice ? 'plan.task_${task.kind}' : (task.isWatch ? 'plan.task_watch' : 'plan.task_homework'))),
                  if (reason != null)
                    TagPill(
                      text: s('plan.reason.$reason'),
                      color: bad ? c.bad : c.accentStrong,
                      background: bad ? c.badBg : c.recessed,
                    ),
                ]),
                const SizedBox(height: 6),
                Text(
                  (task.lectureTitle ?? '').isEmpty ? task.subjectName : task.lectureTitle!,
                  style: T
                      .body(context)
                      .copyWith(fontWeight: FontWeight.w700, decoration: done ? TextDecoration.lineThrough : null),
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                ),
              ]),
            ),
          ),
          const SizedBox(width: Sp.s2),
          Column(children: [
            Icon(Icons.timer_outlined, size: 18, color: c.ink300),
            Text(fmtMinutes(task.minutes, s), style: T.tiny(context)),
          ]),
        ]),
      ),
    );
  }
}

class _Generating extends StatefulWidget {
  final S s;
  const _Generating({required this.s});

  @override
  State<_Generating> createState() => _GeneratingState();
}

class _GeneratingState extends State<_Generating> with SingleTickerProviderStateMixin {
  late final AnimationController _ac = AnimationController(vsync: this, duration: const Duration(seconds: 2))..repeat();

  @override
  void dispose() {
    _ac.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return GlassCard(
      child: Column(children: [
        RotationTransition(
          turns: _ac,
          child: Container(
            width: 64,
            height: 64,
            decoration: BoxDecoration(gradient: c.gradientBrand, shape: BoxShape.circle, boxShadow: c.shadowBrand),
            child: const Icon(Icons.auto_awesome, color: Colors.white, size: 30),
          ),
        ),
        const SizedBox(height: Sp.s4),
        Text(widget.s('plan.generating'), style: T.h3(context)),
        const SizedBox(height: Sp.s3),
        const SkeletonBox(height: 14, radius: Rd.pill),
        const SizedBox(height: Sp.s2),
        const SkeletonBox(height: 14, radius: Rd.pill),
      ]),
    );
  }
}
