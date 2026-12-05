import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../state/providers.dart';
import '../../widgets/common.dart';
import '../../widgets/entrance.dart';
import '../../widgets/glass_card.dart';

/// Numbers behind the Home "study insights" section, computed from the student's real lectures.
class StudyInsights {
  final List<int> daily; // lectures finished per day, oldest first, the last one is today
  final List<DateTime> days;
  final int streak; // consecutive days with at least one finished lecture (today or ending yesterday)
  final int thisWeek, lastWeek; // weeks start on Saturday (Egypt)
  final double? onTimeRate; // finished on/before the homework deadline, 0..1 (null: nothing to judge yet)

  const StudyInsights({
    required this.daily,
    required this.days,
    required this.streak,
    required this.thisWeek,
    required this.lastWeek,
    required this.onTimeRate,
  });

  static const int window = 14;

  static StudyInsights compute(Iterable<Lecture> lectures, DateTime now) {
    final today = dateOnly(now);
    final done = <DateTime, int>{};
    int judged = 0, onTime = 0;
    for (final l in lectures) {
      final at = l.completedAt;
      if (at == null || !l.isCompleted) continue;
      final d = dateOnly(at);
      done[d] = (done[d] ?? 0) + 1;
      final due = parseDay(l.homeworkDue);
      if (due != null) {
        judged++;
        if (!d.isAfter(due)) onTime++;
      }
    }
    int count(DateTime d) => done[d] ?? 0;
    DateTime back(int n) => DateTime(today.year, today.month, today.day - n);

    final days = [for (int i = window - 1; i >= 0; i--) back(i)];
    // streak: a day without study yet today doesn't break it; it counts back from yesterday
    var streak = 0;
    for (var i = count(today) > 0 ? 0 : 1; count(back(i)) > 0; i++) {
      streak++;
    }
    // Saturday-first weeks: DateTime.saturday == 6
    final sinceSat = (today.weekday - DateTime.saturday) % 7;
    final weekStart = back(sinceSat);
    int sum(DateTime from, int n) => [for (int i = 0; i < n; i++) count(DateTime(from.year, from.month, from.day + i))]
        .fold(0, (a, b) => a + b);
    return StudyInsights(
      daily: [for (final d in days) count(d)],
      days: days,
      streak: streak,
      thisWeek: sum(weekStart, sinceSat + 1),
      lastWeek: sum(DateTime(weekStart.year, weekStart.month, weekStart.day - 7), 7),
      onTimeRate: judged == 0 ? null : onTime / judged,
    );
  }

  int get total => daily.fold(0, (a, b) => a + b);
}

/// Every lecture of the student, from the calendar data (months -> weeks -> subjects -> lectures).
final allLecturesProvider = Provider<AsyncValue<List<Lecture>>>((ref) {
  return ref.watch(calendarProvider).whenData((months) => [
        for (final m in months)
          for (final w in m.weeks)
            for (final list in w.subjects.values) ...list,
      ]);
});

/// One chart colour that passes contrast + lightness checks on the card in each theme.
Color chartColor(BuildContext context) => context.c.isDark ? const Color(0xFF13AD99) : const Color(0xFF0D9488);

class InsightsSection extends ConsumerWidget {
  const InsightsSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final lectures = ref.watch(allLecturesProvider).valueOrNull;
    if (lectures == null || lectures.isEmpty) return const SizedBox.shrink();
    final ins = StudyInsights.compute(lectures, DateTime.now());

    final weekDelta = ins.thisWeek - ins.lastWeek;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      SectionTitle(s('ins.title')),
      Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Expanded(
          child: Entrance(
            index: 0,
            child: _StatTile(
              icon: Icons.local_fire_department_rounded,
              value: ins.streak.toDouble(),
              label: s('ins.streak'),
              foot: ins.streak == 0 ? s('ins.streak_start') : s('ins.days'),
            ),
          ),
        ),
        const SizedBox(width: Sp.s2),
        Expanded(
          child: Entrance(
            index: 1,
            child: _StatTile(
              icon: Icons.task_alt_rounded,
              value: ins.thisWeek.toDouble(),
              label: s('ins.this_week'),
              delta: weekDelta,
              foot: s('ins.vs_last_week', {'n': '${ins.lastWeek}'}),
            ),
          ),
        ),
        const SizedBox(width: Sp.s2),
        Expanded(
          child: Entrance(
            index: 2,
            child: _StatTile(
              icon: Icons.schedule_rounded,
              value: ins.onTimeRate == null ? null : ins.onTimeRate! * 100,
              suffix: '%',
              label: s('ins.on_time'),
              foot: s('ins.on_time_hint'),
            ),
          ),
        ),
      ]),
      const SizedBox(height: Sp.s3),
      Entrance(index: 3, child: _DailyChart(ins: ins, s: s)),
    ]);
  }
}

/// label · value · (delta) · foot — the value counts up.
class _StatTile extends StatelessWidget {
  final IconData icon;
  final double? value; // null = not enough data yet ("—")
  final String suffix;
  final String label;
  final String foot;
  final int? delta;
  const _StatTile({
    required this.icon,
    required this.value,
    required this.label,
    required this.foot,
    this.suffix = '',
    this.delta,
  });

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final d = delta;
    return GlassCard(
      padding: const EdgeInsets.fromLTRB(Sp.s3, Sp.s3, Sp.s3, Sp.s3),
      radius: 22,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Container(
          width: 30,
          height: 30,
          decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(10)),
          child: Icon(icon, size: 18, color: c.accentStrong),
        ),
        const SizedBox(height: Sp.s2),
        Text(label, style: T.tiny(context), maxLines: 2, overflow: TextOverflow.ellipsis),
        const SizedBox(height: 2),
        Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
          if (value == null)
            Text('—', style: T.h1(context))
          else
            CountUp(value: value!, style: T.h1(context), format: (v) => '${v.round()}$suffix'),
          if (d != null && d != 0) ...[
            const SizedBox(width: 4),
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Row(mainAxisSize: MainAxisSize.min, children: [
                Icon(d > 0 ? Icons.arrow_upward_rounded : Icons.arrow_downward_rounded,
                    size: 13, color: d > 0 ? c.good : c.bad),
                Text('${d.abs()}', style: T.tiny(context).copyWith(color: d > 0 ? c.good : c.bad)),
              ]),
            ),
          ],
        ]),
        Text(foot, style: T.tiny(context).copyWith(fontWeight: FontWeight.w600), maxLines: 2, overflow: TextOverflow.ellipsis),
      ]),
    );
  }
}

/// Lectures finished per day, last 14 days: one series (no legend; the title names it),
/// thin rounded columns from one baseline that grow in, tap a column for its day and value.
class _DailyChart extends StatefulWidget {
  final StudyInsights ins;
  final S s;
  const _DailyChart({required this.ins, required this.s});

  @override
  State<_DailyChart> createState() => _DailyChartState();
}

class _DailyChartState extends State<_DailyChart> {
  int? _picked; // tapped column

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final s = widget.s;
    final ins = widget.ins;
    final maxV = ins.daily.fold(0, (a, b) => b > a ? b : a);
    final picked = _picked ?? ins.daily.length - 1; // today by default
    final pickedDay = ins.days[picked];
    final summary = s('ins.chart_a11y', {'total': '${ins.total}', 'days': '${StudyInsights.window}'});

    return GlassCard(
      padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s4, Sp.s4, Sp.s3),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s('ins.chart_title'), style: T.h3(context)),
              Text(s('ins.chart_sub', {'n': '${ins.total}'}), style: T.small(context)),
            ]),
          ),
          // the readout for the tapped (or today's) column
          AnimatedSwitcher(
            duration: Motion.fast,
            child: Column(
              key: ValueKey(picked),
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text('${ins.daily[picked]}', style: T.h2(context).copyWith(color: c.ink900)),
                Text(
                  picked == ins.daily.length - 1
                      ? s('home.today')
                      : '${s.dayShort(pickedDay.weekday - 1)} ${pickedDay.day}/${pickedDay.month}',
                  style: T.tiny(context),
                ),
              ],
            ),
          ),
        ]),
        const SizedBox(height: Sp.s3),
        Semantics(
          label: summary,
          child: LayoutBuilder(builder: (context, box) {
            final n = ins.daily.length;
            final slot = box.maxWidth / n;
            int indexAt(double dx) {
              final x = Directionality.of(context) == TextDirection.rtl ? box.maxWidth - dx : dx;
              return (x / slot).floor().clamp(0, n - 1);
            }

            void pick(double dx) {
              final i = indexAt(dx);
              if (i != _picked) {
                HapticFeedback.selectionClick();
                setState(() => _picked = i);
              }
            }

            return GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTapDown: (d) => pick(d.localPosition.dx),
              onHorizontalDragUpdate: (d) => pick(d.localPosition.dx),
              child: TweenAnimationBuilder<double>(
                tween: Tween(begin: 0, end: 1),
                duration: const Duration(milliseconds: 900),
                curve: Motion.easeOut,
                builder: (_, grow, __) => CustomPaint(
                  size: Size(box.maxWidth, 132),
                  painter: _ColumnsPainter(
                    values: ins.daily,
                    maxV: maxV,
                    grow: grow,
                    picked: picked,
                    bar: chartColor(context),
                    dim: chartColor(context).withValues(alpha: 0.38),
                    grid: c.border,
                    rtl: Directionality.of(context) == TextDirection.rtl,
                  ),
                ),
              ),
            );
          }),
        ),
        const SizedBox(height: 6),
        // day-of-month under every other column, oldest -> today (reads in the layout direction)
        Row(children: [
          for (int i = 0; i < ins.days.length; i++)
            Expanded(
              child: Text(
                i == ins.days.length - 1 ? '•' : (i.isEven ? '${ins.days[i].day}' : ''),
                textAlign: TextAlign.center,
                style: T.tiny(context).copyWith(
                    color: i == picked ? c.ink900 : c.ink500, fontFeatures: const [FontFeature.tabularFigures()]),
              ),
            ),
        ]),
      ]),
    );
  }
}

class _ColumnsPainter extends CustomPainter {
  final List<int> values;
  final int maxV;
  final double grow;
  final int picked;
  final Color bar, dim, grid;
  final bool rtl;
  _ColumnsPainter({
    required this.values,
    required this.maxV,
    required this.grow,
    required this.picked,
    required this.bar,
    required this.dim,
    required this.grid,
    required this.rtl,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final n = values.length;
    final slot = size.width / n;
    final w = (slot * 0.56).clamp(4.0, 24.0); // thin columns, never filling the slot
    final base = size.height - 1;
    // one recessive hairline baseline
    canvas.drawLine(Offset(0, base + 0.5), Offset(size.width, base + 0.5), Paint()
      ..color = grid
      ..strokeWidth = 1);
    final top = maxV == 0 ? 1 : maxV;
    for (int i = 0; i < n; i++) {
      // stagger: each column starts growing a little after the previous one
      final local = ((grow * 1.4) - i * 0.4 / n).clamp(0.0, 1.0);
      final v = values[i];
      final slotIndex = rtl ? n - 1 - i : i;
      final cx = slot * slotIndex + slot / 2;
      final h = v == 0 ? 2.0 : (base - 6) * (v / top) * Curves.easeOutCubic.transform(local);
      final rect = Rect.fromLTRB(cx - w / 2, base - h, cx + w / 2, base);
      final r = v == 0 ? const Radius.circular(1) : const Radius.circular(4);
      // 4px rounded data-end, square at the baseline
      canvas.drawRRect(
        RRect.fromRectAndCorners(rect, topLeft: r, topRight: r),
        Paint()..color = i == picked ? bar : (v == 0 ? grid : dim),
      );
    }
  }

  @override
  bool shouldRepaint(covariant _ColumnsPainter o) =>
      o.grow != grow || o.picked != picked || o.values != values || o.bar != bar || o.rtl != rtl;
}
