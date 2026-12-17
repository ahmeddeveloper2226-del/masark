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
import '../../widgets/brand_button.dart';
import '../../widgets/check_circle.dart';
import '../../widgets/entrance.dart';
import '../../widgets/common.dart';
import '../../widgets/donut_progress.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/skeleton_box.dart';
import '../../widgets/subject_group.dart';
import '../inbox/inbox_screen.dart';
import '../lecture_tools/lecture_tools.dart';
import '../subjects/add_subject_screen.dart';
import '../tools/calculator_screen.dart';
import '../tools/calendar_screen.dart';
import '../tools/motivate_screen.dart';
import '../tools/quotes.dart';
import '../tools/web_tool_screen.dart';
import 'add_lecture_sheet.dart';
import 'insights.dart';
import 'learning_cards.dart';
import '../weak_spots/weak_spots_screen.dart';

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  /// Tasks the student just ticked: shown as done until the refreshed list arrives.
  final Set<String> _justDone = {};

  Future<void> _refresh() async {
    ref.read(actionsProvider).refreshHome();
    try {
      await ref.read(todayProvider.future);
    } catch (_) {}
  }

  Future<void> _complete(TodayTask t) async {
    final s = ref.read(stringsProvider);
    HapticFeedback.mediumImpact();
    setState(() => _justDone.add(t.key));
    try {
      await ref.read(actionsProvider).completeTask(t);
      if (mounted) {
        ScaffoldMessenger.of(context)
          ..hideCurrentSnackBar()
          ..showSnackBar(SnackBar(content: Text(s('home.done_toast')), duration: const Duration(seconds: 2)));
      }
    } on ApiException catch (e) {
      if (mounted) {
        setState(() => _justDone.remove(t.key));
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.network ? s('common.offline') : s('common.error'))));
      }
    }
  }

  Future<void> _addFromSlot(PendingSlot slot) async {
    await showAddLectureSheet(
      context,
      enrollmentId: slot.enrollmentId,
      subjectName: slot.subjectName,
      initialDate: parseDay(slot.date),
      offline: slot.offline,
    );
  }

  Future<void> _dismiss(PendingSlot slot) async {
    final s = ref.read(stringsProvider);
    try {
      await ref.read(actionsProvider).dismissSlot(slot);
    } catch (_) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('common.error'))));
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final profile = ref.watch(profileProvider).valueOrNull;
    final today = ref.watch(todayProvider);
    final progress = ref.watch(progressProvider).valueOrNull;
    final slots = ref.watch(pendingSlotsProvider).valueOrNull ?? const <PendingSlot>[];
    final subjects = ref.watch(subjectsProvider);

    // the refreshed list has arrived: forget the optimistic ticks
    ref.listen<AsyncValue<TodayData>>(todayProvider, (prev, next) {
      if (next is AsyncData<TodayData> && !next.isLoading && _justDone.isNotEmpty && mounted) {
        setState(() => _justDone.clear());
      }
    });

    final name = (profile?.firstName ?? '').isEmpty ? '' : profile!.firstName;
    final left = today.valueOrNull?.left;

    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        color: context.c.accent,
        onRefresh: _refresh,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s4, Sp.s4, 120),
          children: [
            _Header(
              greeting: name.isEmpty ? s('app.name') : s('home.greeting', {'name': name}),
              subtitle:
                  left == null ? '' : (left == 0 ? s('home.subtitle_done') : s('home.subtitle_left', {'n': '$left'})),
            ),
            const SizedBox(height: Sp.s4),
            // cards cascade in once the data arrives (and again only if it had to reload from scratch)
            ...() {
              final items = _body(s, today, progress, slots, subjects);
              final phase = today.hasValue ? 'data' : 'wait';
              return [
                for (int i = 0; i < items.length; i++) Entrance(key: ValueKey('$phase-$i'), index: i, child: items[i]),
              ];
            }(),
          ],
        ),
      ),
    );
  }

  List<Widget> _body(
    S s,
    AsyncValue<TodayData> today,
    Progress? progress,
    List<PendingSlot> slots,
    AsyncValue<List<Subject>> subjects,
  ) {
    // first load: skeletons
    if (today.isLoading && !today.hasValue) {
      return const [
        SkeletonBox(height: 150, radius: Rd.lg),
        SizedBox(height: Sp.s4),
        SkeletonBox(height: 78, radius: Rd.lg),
        SizedBox(height: Sp.s3),
        SkeletonBox(height: 78, radius: Rd.lg),
      ];
    }
    if (today.hasError && !today.hasValue) {
      final network = today.error is ApiException && (today.error as ApiException).network;
      return [
        StateCard(
          icon: Icons.cloud_off_rounded,
          title: s('home.load_error'),
          text: network ? s('common.offline') : s('common.error'),
          actionLabel: s('common.retry'),
          onAction: _refresh,
        ),
      ];
    }

    final data = today.valueOrNull ?? const TodayData();
    final subjectList = subjects.valueOrNull;
    if (subjectList != null && subjectList.isEmpty) {
      return [
        StateCard(
          icon: Icons.menu_book_rounded,
          title: s('home.no_subjects_title'),
          text: s('home.no_subjects_text'),
          actionLabel: s('home.add_subject'),
          onAction: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const AddSubjectScreen())),
        ),
      ];
    }

    final tasks = data.tasks;
    final plan = ref.watch(planProvider);
    return [
      if (progress != null) _ProgressCard(progress: progress, data: data, s: s),
      const SizedBox(height: Sp.s3),
      // today's motivating phrase (opens "حفّزني"): near the top, visible without scrolling
      _QuoteCard(s: s),
      const SizedBox(height: Sp.s3),
      const LearningCards(), // catch-up plan, today's spaced reviews, points & rank
      if (!plan.isLoading || plan.hasValue) _PlanTodayCard(plan: plan.valueOrNull, s: s),
      const InsightsSection(),
      SectionTitle(s('home.tools')),
      _ToolsGrid(s: s),
      if (slots.isNotEmpty) ...[
        SectionTitle(s('home.slots_title')),
        Padding(
          padding: const EdgeInsets.only(bottom: Sp.s3, left: 4, right: 4),
          child: Text(s('home.slots_sub'), style: T.muted(context)),
        ),
        for (final group in groupBySubject(slots.take(8), (PendingSlot x) => x.enrollmentId))
          Padding(
            padding: const EdgeInsets.only(bottom: Sp.s3),
            child: SubjectGroupCard(
              key: ValueKey('slots-${group.first.enrollmentId}'),
              name: group.first.subjectName,
              color: Color(hexToArgb(group.first.color)),
              count: group.length > 1 ? '${group.length}' : null,
              children: [
                for (final slot in group)
                  _SlotRow(slot: slot, s: s, onAdd: () => _addFromSlot(slot), onDismiss: () => _dismiss(slot)),
              ],
            ),
          ),
      ],
      SectionTitle(s('home.today_title')),
      if (tasks.isEmpty)
        StateCard(icon: Icons.celebration_rounded, title: s('home.all_done_title'), text: s('home.all_done_text'))
      else
        // one card per subject, its lectures inside
        for (final group in groupBySubject(tasks, (TodayTask x) => x.enrollmentId))
          Padding(
            padding: const EdgeInsets.only(bottom: Sp.s3),
            child: SubjectGroupCard(
              key: ValueKey('tasks-${group.first.enrollmentId}'),
              name: group.first.subjectName,
              color: Color(hexToArgb(group.first.color)),
              count: s('group.left', {'n': '${group.where((t) => !_justDone.contains(t.key)).length}'}),
              children: [
                // one block per lecture: its watch / homework ticks + notes and the understanding test
                for (final lecTasks in groupBySubject(group, (TodayTask x) => x.lectureId))
                  _LectureBlock(
                    tasks: lecTasks,
                    s: s,
                    isDone: (t) => _justDone.contains(t.key),
                    onComplete: _complete,
                  ),
              ],
            ),
          ),
      if (progress != null && progress.subjects.length > 1) ...[
        SectionTitle(s('home.by_subject')),
        _SubjectBars(subjects: progress.subjects),
      ],
    ];
  }
}

/// Today's slice of the weekly plan, or a call to build one. Tapping opens the Plan tab.
class _PlanTodayCard extends ConsumerWidget {
  final StudyPlan? plan;
  final S s;
  const _PlanTodayCard({required this.plan, required this.s});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    final today = toIso(DateTime.now());
    final todays = plan?.tasksOn(today) ?? const <PlanTask>[];
    final left = todays.where((t) => !t.isDone).toList();
    final mins = left.fold<int>(0, (a, t) => a + t.minutes);

    String sub;
    if (plan == null) {
      sub = s('home.plan_none');
    } else if (todays.isEmpty) {
      sub = s('home.plan_free');
    } else if (left.isEmpty) {
      sub = s('home.plan_done');
    } else {
      sub = s('home.plan_left', {'n': '${left.length}', 'time': fmtMinutes(mins, s)});
    }

    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      onTap: () => ref.read(tabRequestProvider.notifier).state = 2,
      child: Row(children: [
        Container(
          width: 48,
          height: 48,
          decoration: BoxDecoration(
              gradient: c.gradientBrand, borderRadius: BorderRadius.circular(16), boxShadow: c.shadowBrand),
          child: Icon(plan == null ? Icons.auto_awesome : Icons.event_note_rounded, color: Colors.white),
        ),
        const SizedBox(width: Sp.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(plan == null ? s('plan.generate') : s('home.plan_card'), style: T.h3(context)),
            Text(sub, style: T.small(context)),
            if (left.isNotEmpty) ...[
              const SizedBox(height: 4),
              Text(
                left
                    .take(2)
                    .map((t) => '${t.subjectName} · ${s(t.isWatch ? 'plan.task_watch' : 'plan.task_homework')}')
                    .join('  •  '),
                style: T.tiny(context).copyWith(color: c.accentStrong),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
            ],
          ]),
        ),
        Icon(Directionality.of(context) == TextDirection.rtl ? Icons.chevron_left_rounded : Icons.chevron_right_rounded,
            color: c.ink300),
      ]),
    );
  }
}

class _ToolsGrid extends ConsumerWidget {
  final S s;
  const _ToolsGrid({required this.s});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    void push(Widget w) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => w));
    final List<(IconData, String, VoidCallback)> items = [
      (Icons.calendar_month_rounded, s('tools.calendar'), () => push(const CalendarScreen())),
      (Icons.local_fire_department_rounded, s('motivate.title'), () => push(const MotivateScreen())),
      (Icons.calculate_rounded, s('tools.calculator'), () => push(const CalculatorScreen())),
      (Icons.accessibility_new_rounded, s('tools.skeleton'), () => push(const WebToolScreen(tool: WebTool.skeleton))),
      (Icons.public_rounded, s('tools.map'), () => push(const WebToolScreen(tool: WebTool.geomap))),
      (Icons.track_changes_rounded, s('weak.tool'), () => push(const WeakSpotsScreen())),
      (
        Icons.auto_awesome,
        s('tools.ask'),
        () {
          ref.read(tabRequestProvider.notifier).state = 3;
        }
      ),
    ];
    const perRow = 3;
    return Column(children: [
      for (int r = 0; r * perRow < items.length; r++) ...[
        if (r > 0) const SizedBox(height: Sp.s2),
        Row(children: [
          for (int i = r * perRow; i < (r + 1) * perRow; i++) ...[
            if (i > r * perRow) const SizedBox(width: Sp.s2),
            Expanded(
              child: i < items.length
                  ? _ToolTile(icon: items[i].$1, label: items[i].$2, onTap: items[i].$3)
                  : const SizedBox.shrink(),
            ),
          ],
        ]),
      ],
    ]);
  }
}

class _ToolTile extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  const _ToolTile({required this.icon, required this.label, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return GlassCard(
      padding: const EdgeInsets.symmetric(vertical: Sp.s3, horizontal: Sp.s1),
      radius: 22,
      onTap: onTap,
      child: Column(children: [
        Container(
          width: 40,
          height: 40,
          decoration: BoxDecoration(color: c.recessed, shape: BoxShape.circle),
          child: Icon(icon, color: c.accentStrong, size: 22),
        ),
        const SizedBox(height: 6),
        Text(label, style: T.tiny(context).copyWith(color: c.ink700), maxLines: 1, overflow: TextOverflow.ellipsis),
      ]),
    );
  }
}

class _SubjectBars extends StatelessWidget {
  final List<SubjectProgress> subjects;
  const _SubjectBars({required this.subjects});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      child: Column(children: [
        for (final p in subjects)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 6),
            child: Row(children: [
              SizedBox(
                width: 96,
                child: Text(p.name,
                    style: T.small(context).copyWith(color: c.ink900), maxLines: 1, overflow: TextOverflow.ellipsis),
              ),
              const SizedBox(width: Sp.s2),
              Expanded(
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(Rd.pill),
                  child: TweenAnimationBuilder<double>(
                    tween: Tween(begin: 0, end: (p.percent / 100).clamp(0.0, 1.0)),
                    duration: Motion.slow,
                    curve: Motion.easeOut,
                    // meter: the track is a lighter step of the subject's own colour
                    builder: (_, v, __) => LinearProgressIndicator(
                      value: v,
                      minHeight: 10,
                      backgroundColor: Color(hexToArgb(p.color)).withValues(alpha: 0.16),
                      valueColor: AlwaysStoppedAnimation(Color(hexToArgb(p.color))),
                    ),
                  ),
                ),
              ),
              const SizedBox(width: Sp.s2),
              SizedBox(
                  width: 40, child: Text('${p.percent.round()}%', style: T.tiny(context), textAlign: TextAlign.end)),
            ]),
          ),
      ]),
    );
  }
}

class _QuoteCard extends StatelessWidget {
  final S s;
  const _QuoteCard({required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final q = kQuotes[quoteOfTheDay(DateTime.now())];
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MotivateScreen())),
      child: Column(children: [
        Icon(q.verse ? Icons.menu_book_rounded : Icons.format_quote_rounded, color: c.accent),
        const SizedBox(height: Sp.s2),
        Text(q.text,
            style: T.body(context).copyWith(fontWeight: FontWeight.w700, height: 1.8),
            textAlign: TextAlign.center,
            textDirection: TextDirection.rtl),
        if (q.source != null) Text(q.source!, style: T.tiny(context)),
      ]),
    );
  }
}

class _Header extends StatelessWidget {
  final String greeting, subtitle;
  const _Header({required this.greeting, required this.subtitle});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(greeting, style: T.h1(context)),
              if (subtitle.isNotEmpty) Text(subtitle, style: T.muted(context)),
            ],
          ),
        ),
        const InboxBell(),
        const AccountButton(),
      ],
    );
  }
}

class _ProgressCard extends StatelessWidget {
  final Progress progress;
  final TodayData data;
  final S s;
  const _ProgressCard({required this.progress, required this.data, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return GlassCard(
      child: Row(
        children: [
          DonutProgress(percent: progress.percent, size: 112),
          const SizedBox(width: Sp.s5),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(s('home.progress'), style: T.h3(context)),
                const SizedBox(height: 2),
                Text(s('home.lectures_done', {'done': '${progress.completed}', 'total': '${progress.total}'}),
                    style: T.muted(context)),
                const SizedBox(height: Sp.s3),
                Wrap(spacing: 8, runSpacing: 8, children: [
                  _Stat(value: data.watchLeft, label: s('home.watch_left'), color: c.accentStrong, bg: c.recessed),
                  _Stat(
                      value: data.homeworkLeft, label: s('home.homework_left'), color: c.accentStrong, bg: c.recessed),
                  if (data.overdue > 0) _Stat(value: data.overdue, label: s('home.overdue'), color: c.bad, bg: c.badBg),
                ]),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Stat extends StatelessWidget {
  final int value;
  final String label;
  final Color color, bg;
  const _Stat({required this.value, required this.label, required this.color, required this.bg});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(Rd.md)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Text('$value', style: T.h3(context).copyWith(color: color)),
        const SizedBox(width: 6),
        Text(label, style: T.tiny(context).copyWith(color: color)),
      ]),
    );
  }
}

class _SlotRow extends StatelessWidget {
  final PendingSlot slot;
  final S s;
  final VoidCallback onAdd, onDismiss;
  const _SlotRow({required this.slot, required this.s, required this.onAdd, required this.onDismiss});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Padding(
      padding: const EdgeInsets.all(Sp.s4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(children: [
            Icon(slot.offline ? Icons.school_outlined : Icons.play_circle_outline_rounded, color: c.ink500, size: 20),
            const SizedBox(width: Sp.s2),
            Expanded(
              child: Text(
                '${relativeDay(slot.date, s)} · ${slot.offline ? s('home.slot_offline') : s('home.slot_online')}',
                style: T.body(context).copyWith(fontWeight: FontWeight.w700),
              ),
            ),
          ]),
          const SizedBox(height: Sp.s3),
          Row(children: [
            Expanded(
                flex: 3,
                child:
                    BrandButton(label: s('home.add_lecture'), small: true, icon: Icons.add_rounded, onPressed: onAdd)),
            const SizedBox(width: Sp.s2),
            Expanded(
              flex: 2,
              child: BrandButton(
                  label: s('home.no_lecture'), small: true, kind: BrandButtonKind.ghost, onPressed: onDismiss),
            ),
          ]),
        ],
      ),
    );
  }
}

/// One lecture on Home: title + due date, a tick row per thing left (watch / homework), and the
/// same Notes / "Test your understanding" buttons as the subject page.
class _LectureBlock extends ConsumerWidget {
  final List<TodayTask> tasks; // same lecture
  final S s;
  final bool Function(TodayTask) isDone;
  final void Function(TodayTask) onComplete;
  const _LectureBlock({required this.tasks, required this.s, required this.isDone, required this.onComplete});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    final first = tasks.first;
    final color = Color(hexToArgb(first.color));
    final overdue = tasks.any((t) => t.overdue);
    final due = dueText(first.due, overdue, s);
    // the full lecture (for the saved-notes / saved-chat dots); a minimal one until it loads
    final lectures = ref.watch(subjectLecturesProvider(first.enrollmentId)).valueOrNull;
    final lecture = lectures?.where((l) => l.id == first.lectureId).firstOrNull ??
        Lecture(id: first.lectureId, enrollmentId: first.enrollmentId, subjectSlug: first.subjectSlug, title: first.lectureTitle);

    return Padding(
      padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s3, Sp.s4, Sp.s3),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Expanded(
            child: Text(first.lectureTitle,
                style: T.body(context).copyWith(fontWeight: FontWeight.w800), maxLines: 2, overflow: TextOverflow.ellipsis),
          ),
          if (due.isNotEmpty) ...[
            const SizedBox(width: Sp.s2),
            Text(due, style: T.tiny(context).copyWith(color: overdue ? c.bad : c.ink500, fontWeight: FontWeight.w700)),
          ],
        ]),
        const SizedBox(height: Sp.s2),
        for (final t in tasks) _TaskTick(task: t, s: s, color: color, done: isDone(t), onComplete: () => onComplete(t)),
        const SizedBox(height: Sp.s2),
        LectureToolButtons(
          enrollmentId: first.enrollmentId,
          lecture: lecture,
          notesLabel: s('lt.notes_btn'),
          explainLabel: s('lt.explain_btn'),
        ),
      ]),
    );
  }
}

class _TaskTick extends StatelessWidget {
  final TodayTask task;
  final S s;
  final Color color;
  final bool done;
  final VoidCallback onComplete;
  const _TaskTick({required this.task, required this.s, required this.color, required this.done, required this.onComplete});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return InkWell(
      borderRadius: BorderRadius.circular(12),
      onTap: done ? null : onComplete,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Row(children: [
          CheckCircle(done: done),
          const SizedBox(width: Sp.s3),
          Icon(task.isWatch ? Icons.play_circle_outline_rounded : Icons.edit_note_rounded, size: 20, color: color),
          const SizedBox(width: 6),
          Expanded(
            child: Text(
              s(task.isWatch ? 'home.kind.watch' : 'home.kind.homework'),
              style: T.body(context).copyWith(
                color: done ? c.ink500 : c.ink900,
                decoration: done ? TextDecoration.lineThrough : null,
              ),
            ),
          ),
        ]),
      ),
    );
  }
}
