import 'package:flutter/material.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/family.dart';
import '../../widgets/chat.dart' show directionOf;
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/math_text.dart';
import '../academic/academic_screen.dart' show StatusPill;

String pct(double? v) => v == null ? '—' : '${(v * 100).round()}%';
String shortDay(String iso) {
  final d = parseDay(iso);
  return d == null ? iso : '${d.day}/${d.month}';
}

String _n(double v) => v % 1 == 0 ? '${v.toInt()}' : v.toStringAsFixed(1);

/// A card whose rows are parted by lines.
class LinesCard extends StatelessWidget {
  final List<Widget> children;
  const LinesCard(this.children, {super.key});

  @override
  Widget build(BuildContext context) => GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          for (final (i, w) in children.indexed) ...[if (i > 0) Divider(color: context.c.border, height: Sp.s5), w],
        ]),
      );
}

class TaskLine extends StatelessWidget {
  final FamilyTask task;
  final S s;
  final String? note;
  final bool bad;
  const TaskLine(this.task, {super.key, required this.s, this.note, this.bad = false});

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text([s('fam.t_${task.type}'), if (task.title.isNotEmpty) task.title].join(' · '),
            style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
        Text([task.subject, if (note != null) note!, if (task.fromTeacher) s('fam.from_teacher')].join(' · '),
            style: T.small(context).copyWith(color: bad ? context.c.bad : null)),
      ]);
}

class TrainedLine extends StatelessWidget {
  final Trained trained;
  final S s;
  const TrainedLine(this.trained, {super.key, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c, t = trained;
    final (fg, bg) = switch (t.outcome) {
      'fixed' || 'better' => (c.good, c.goodBg),
      'same' => (c.bad, c.badBg),
      _ => (c.accentStrong, c.recessed),
    };
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(t.name, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
      const SizedBox(height: 4),
      TagPill(text: s('fam.o_${t.outcome}'), color: fg, background: bg),
      const SizedBox(height: 4),
      Text(
          [
            t.subject,
            if (t.before != null) s('fam.before', {'n': pct(t.before)}),
            if (t.now != null) s('fam.after', {'n': pct(t.now)}),
            if (t.testOn != null) s('fam.test_on', {'d': shortDay(t.testOn!)}),
          ].join(' · '),
          style: T.small(context)),
    ]);
  }
}

/// One bar per week or month with its average written on it; one without results is empty, never a zero.
class AverageBars extends StatelessWidget {
  final List<WeekAverage> bars;
  const AverageBars(this.bars, {super.key});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
        for (final w in bars)
          Expanded(
            child: Semantics(
              label: '${shortDay(w.week)}: ${pct(w.average)}',
              excludeSemantics: true,
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                Text(w.average == null ? '' : '${(w.average! * 100).round()}', style: T.tiny(context).copyWith(color: c.ink700)),
                const SizedBox(height: 2),
                Container(
                  height: w.average == null ? 0 : 4 + 90 * w.average!,
                  margin: const EdgeInsets.symmetric(horizontal: 5),
                  decoration: BoxDecoration(color: c.accent, borderRadius: const BorderRadius.vertical(top: Radius.circular(4))),
                ),
                Container(height: 1.5, color: c.ink300),
                const SizedBox(height: 4),
                Text(shortDay(w.week),
                    style: T.tiny(context).copyWith(fontSize: 9.5), maxLines: 1, overflow: TextOverflow.visible, softWrap: false),
              ]),
            ),
          ),
      ]),
    );
  }
}

/// A report of one week or month: the numbers, what to do next, what is open, what got fixed, question by question.
/// [go] opens the period that holds this day. The student and the parents read the same report.
class ReportBody extends StatelessWidget {
  final FamilyReport r;
  final S s;
  final ValueChanged<String> go;
  const ReportBody(this.r, {super.key, required this.s, required this.go});

  void _move(String from, int days) {
    final d = parseDay(from);
    if (d != null) go(toIso(DateTime(d.year, d.month, d.day + days)));
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final given = (r.handed ?? 0) + (r.missed?.length ?? 0);
    final fresh = {for (final t in r.newWeak ?? const <ReportTopic>[]) t.name};
    Widget bold(String text) => Text(text, style: T.body(context).copyWith(fontWeight: FontWeight.w700));
    List<Widget> topics(String title, List<ReportTopic>? list) => [
          if (list != null && list.isNotEmpty) ...[
            SectionTitle(s(title)),
            LinesCard([
              for (final t in list)
                Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Expanded(
                    child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start, children: [bold(t.name), Text(t.subject, style: T.small(context))]),
                  ),
                  if (t.status.isNotEmpty) StatusPill(status: t.status, s: s),
                ]),
            ]),
          ],
        ];
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Row(children: [
        IconButton(tooltip: s('fam.earlier'), icon: const Icon(Icons.chevron_left_rounded), onPressed: () => _move(r.start, -1)),
        Expanded(
          child: Column(children: [
            Text('${shortDay(r.start)} – ${shortDay(r.end)}', textDirection: TextDirection.ltr, style: T.h3(context)),
            if (r.running) Text(s('fam.running'), style: T.tiny(context)),
          ]),
        ),
        IconButton(
            tooltip: s('fam.later'), icon: const Icon(Icons.chevron_right_rounded), onPressed: r.running ? null : () => _move(r.end, 1)),
      ]),
      const SizedBox(height: Sp.s3),
      if (r.empty)
        StateCard(icon: Icons.inbox_outlined, title: s('fam.report_empty'))
      else ...[
        GlassCard(
          padding: const EdgeInsets.all(Sp.s4),
          child: Wrap(spacing: Sp.s5, runSpacing: Sp.s3, children: [
            for (final (label, value, note) in [
              if (r.average != null) ('fam.average_r', pct(r.average), r.before == null ? null : s('cls.rep_first', {'n': pct(r.before)})),
              if (r.lectures != null) ('fam.lectures', '${r.lectures}', null),
              if (given > 0) ('fam.handed', s('cls.rep_of', {'a': '${r.handed}', 'b': '$given'}), null),
              if (r.sessions != null) ('fam.sessions', '${r.sessions}', null),
              ('fam.days', '${r.days}', null),
            ])
              Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(s(label), style: T.small(context)),
                Text(value, style: T.h2(context)),
                if (note != null) Text(note, style: T.tiny(context)),
              ]),
          ]),
        ),
        if (r.advice.isNotEmpty) ...[
          SectionTitle(s('rep.next')),
          GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              for (final (i, a) in r.advice.indexed)
                Padding(
                  padding: EdgeInsets.only(top: i == 0 ? 0 : Sp.s3),
                  child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Icon(Icons.lightbulb_outline_rounded, size: 20, color: c.accentStrong),
                    const SizedBox(width: Sp.s3),
                    Expanded(child: Text(a, style: T.body(context).copyWith(height: 1.7))),
                  ]),
                ),
            ]),
          ),
        ],
        if (r.history.where((h) => h.average != null).length > 1) ...[
          SectionTitle(s('rep.history')),
          LinesCard([AverageBars(r.history)]),
        ],
        if (r.missed?.isNotEmpty ?? false) ...[
          SectionTitle(s('fam.missed')),
          LinesCard([for (final t in r.missed!) TaskLine(t, s: s)]),
        ],
        if (r.lateHomework?.isNotEmpty ?? false) ...[
          SectionTitle(s('fam.late_homework')),
          LinesCard([for (final t in r.lateHomework!) TaskLine(t, s: s)]),
        ],
        ...topics('fam.new_weak', r.newWeak),
        ...topics('fam.fixed', r.fixed),
        ...topics('fam.open', r.open?.where((t) => !fresh.contains(t.name)).toList()),
        if (r.training?.isNotEmpty ?? false) ...[
          SectionTitle(s('fam.training')),
          LinesCard([for (final t in r.training!) TrainedLine(t, s: s)]),
        ],
        if (r.hardest.isNotEmpty) ...[
          SectionTitle(s('rep.questions')),
          if (r.mistakes.isNotEmpty)
            Padding(
              padding: const EdgeInsets.fromLTRB(4, 0, 4, Sp.s3),
              child: Wrap(spacing: 6, runSpacing: 6, children: [
                for (final m in r.mistakes) TagPill(text: '${s('mis.${m.$1}')} · ${m.$2}', color: c.bad, background: c.badBg),
              ]),
            ),
          LinesCard([
            for (final q in r.hardest)
              Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Directionality(
                    textDirection: directionOf(q.question, context), child: MathText(q.question, style: T.body(context))),
                const SizedBox(height: 4),
                Text(
                    [
                      q.subject,
                      if (q.topic != null) q.topic!,
                      if (q.outOf != null) s('rep.lost', {'a': _n(q.lost), 'b': _n(q.outOf!)}),
                    ].join(' · '),
                    style: T.small(context)),
              ]),
          ]),
        ],
        if (r.subjects.isNotEmpty) ...[
          SectionTitle(s('fam.subjects')),
          LinesCard([
            for (final x in r.subjects)
              Row(children: [
                Expanded(child: bold(x.name)),
                if (x.old != null) ...[Text(s('cls.rep_first', {'n': pct(x.old)}), style: T.tiny(context)), const SizedBox(width: Sp.s3)],
                Text(pct(x.now), style: T.h3(context)),
              ]),
          ]),
        ],
        if (r.results?.isNotEmpty ?? false) ...[
          SectionTitle(s('fam.results')),
          LinesCard([
            for (final x in r.results!)
              Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    bold(x.title.isEmpty ? x.subject : x.title),
                    Text([if (x.title.isNotEmpty) x.subject, if (x.at != null) shortDay(toIso(x.at!))].join(' · '), style: T.small(context)),
                  ]),
                ),
                Text(x.marks != null && x.maxMarks != null ? '${_n(x.marks!)}/${_n(x.maxMarks!)}' : pct(x.score),
                    textDirection: TextDirection.ltr, style: T.h3(context)),
              ]),
          ]),
        ],
      ],
    ]);
  }
}
