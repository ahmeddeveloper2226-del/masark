import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/family.dart';
import '../../state/family_providers.dart';
import '../../state/providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../academic/academic_screen.dart' show StatusPill;
import '../classes/reports_screen.dart';
import 'family_screen.dart' show ChildFacts, StatePill, pct;

String _short(String iso) {
  final d = parseDay(iso);
  return d == null ? iso : '${d.day}/${d.month}';
}

/// One child: how it goes now, or a report of any week / month.
class ChildScreen extends ConsumerStatefulWidget {
  final String uid, name, period, on;
  final int tab; // 0 now, 1 reports
  final List<ChildCard> children; // to jump between them
  const ChildScreen({super.key, required this.uid, this.name = '', this.tab = 0, this.period = 'week', this.on = '', this.children = const []});

  @override
  ConsumerState<ChildScreen> createState() => _ChildScreenState();
}

class _ChildScreenState extends ConsumerState<ChildScreen> {
  late String _uid = widget.uid, _name = widget.name;
  late int _tab = widget.tab;
  late String _period = widget.period, _on = widget.on; // '' = the one that runs now

  Future<void> _stop(S s) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('fam.unfollow')),
        content: Text(s('fam.unfollow_q', {'name': _name})),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('fam.unfollow'))),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(familyActionsProvider).unfollow(_uid);
      if (mounted) Navigator.of(context).pop();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(s(e is ApiException && e.network ? 'common.offline' : 'common.error'))));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final now = ref.watch(childProvider(_uid));
    final name = now.valueOrNull?.card.name ?? _name;
    final head = Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      if (widget.children.length > 1) ...[
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final k in widget.children)
            MasarkChip(
                label: k.name,
                selected: k.uid == _uid,
                onTap: () => setState(() {
                      _uid = k.uid;
                      _name = k.name;
                    })),
        ]),
        const SizedBox(height: Sp.s3),
      ],
      Wrap(spacing: 8, runSpacing: 8, children: [
        MasarkChip(label: s('fam.now'), icon: Icons.today_rounded, selected: _tab == 0, onTap: () => setState(() => _tab = 0)),
        MasarkChip(label: s('fam.reports'), icon: Icons.description_outlined, selected: _tab == 1, onTap: () => setState(() => _tab = 1)),
      ]),
      if (_tab == 1) ...[
        const SizedBox(height: Sp.s3),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final p in const ['week', 'month'])
            MasarkChip(
                label: s('fam.$p'),
                selected: _period == p,
                onTap: () => setState(() {
                      _period = p;
                      _on = '';
                    })),
        ]),
      ],
    ]);
    if (_tab == 1) {
      final key = (_uid, _period, _on);
      return AsyncPage<FamilyReport>(
        title: name,
        value: ref.watch(familyReportProvider(key)),
        reload: () => ref.invalidate(familyReportProvider(key)),
        action: head,
        builder: (r) => _report(r, s),
      );
    }
    return AsyncPage<ChildNow>(
      title: name,
      value: now,
      reload: () => ref.invalidate(childProvider(_uid)),
      action: head,
      builder: (n) => _now(n, s),
    );
  }

  Widget _card(List<Widget> children) => GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          for (final (i, w) in children.indexed) ...[if (i > 0) Divider(color: context.c.border, height: Sp.s5), w],
        ]),
      );

  Widget _quiet(String text) => _card([Text(text, style: T.muted(context))]);

  Widget _task(FamilyTask t, S s, {String? note, bool bad = false}) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text([s('fam.t_${t.type}'), if (t.title.isNotEmpty) t.title].join(' · '), style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
        Text([t.subject, if (note != null) note, if (t.fromTeacher) s('fam.from_teacher')].join(' · '),
            style: T.small(context).copyWith(color: bad ? context.c.bad : null)),
      ]);

  Widget _trained(Trained t, S s) {
    final c = context.c;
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
            if (t.testOn != null) s('fam.test_on', {'d': _short(t.testOn!)}),
          ].join(' · '),
          style: T.small(context)),
    ]);
  }

  // ------------------------------------------------------------------ now
  List<Widget> _now(ChildNow n, S s) {
    final progress = n.card.scopes.contains('progress');
    final days = {for (final t in n.upcoming) t.day}.toList();
    return [
      GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          StatePill(state: n.card.state, s: s),
          const SizedBox(height: Sp.s3),
          ChildFacts(child: n.card, s: s),
        ]),
      ),
      SectionTitle(s('fam.late_title')),
      if (!progress)
        _quiet(s('fam.not_shared'))
      else if (n.late.isEmpty)
        _quiet(s('fam.late_none'))
      else
        _card([for (final t in n.late.take(8)) _task(t, s, note: s('fam.was_due', {'d': _short(t.day)}), bad: true)]),
      SectionTitle(s('fam.next')),
      if (!progress)
        _quiet(s('fam.not_shared'))
      else if (days.isEmpty)
        _quiet(s('fam.next_none'))
      else
        _card([
          for (final d in days)
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(relativeDay(d, s), style: T.small(context).copyWith(color: context.c.accentStrong, fontWeight: FontWeight.w800)),
              for (final t in n.upcoming.where((t) => t.day == d)) Padding(padding: const EdgeInsets.only(top: 6), child: _task(t, s)),
            ]),
        ]),
      SectionTitle(s('fam.training')),
      if (n.training == null)
        _quiet(s('fam.not_shared'))
      else if (n.training!.isEmpty)
        _quiet(s('fam.training_none'))
      else ...[
        Padding(
            padding: const EdgeInsets.fromLTRB(4, 0, 4, Sp.s3), child: Text(s('fam.training_note'), style: T.small(context).copyWith(height: 1.6))),
        _card([for (final t in n.training!.take(6)) _trained(t, s)]),
      ],
      if (n.weeks != null && n.weeks!.any((w) => w.average != null)) ...[
        SectionTitle(s('fam.weeks')),
        _card([_Weeks(weeks: n.weeks!)]),
      ],
      const SizedBox(height: Sp.s5),
      TextButton(onPressed: () => _stop(s), child: Text(s('fam.unfollow'), style: TextStyle(color: context.c.bad, fontWeight: FontWeight.w800))),
    ];
  }

  // ------------------------------------------------------------------ a report
  List<Widget> _report(FamilyReport r, S s) {
    void go(String from, int days) {
      final d = parseDay(from);
      if (d != null) setState(() => _on = toIso(DateTime(d.year, d.month, d.day + days)));
    }

    final given = (r.handed ?? 0) + (r.missed?.length ?? 0);
    final fresh = {for (final t in r.newWeak ?? const <ReportTopic>[]) t.name};
    Widget topics(String title, List<ReportTopic> list) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          SectionTitle(title),
          _card([
            for (final t in list)
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(t.name, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
                    Text(t.subject, style: T.small(context)),
                  ]),
                ),
                if (t.status.isNotEmpty) StatusPill(status: t.status, s: s),
              ]),
          ]),
        ]);
    return [
      Row(children: [
        IconButton(tooltip: s('fam.earlier'), icon: const Icon(Icons.chevron_left_rounded), onPressed: () => go(r.start, -1)),
        Expanded(
          child: Column(children: [
            Text('${_short(r.start)} – ${_short(r.end)}', textDirection: TextDirection.ltr, style: T.h3(context)),
            if (r.running) Text(s('fam.running'), style: T.tiny(context)),
          ]),
        ),
        IconButton(tooltip: s('fam.later'), icon: const Icon(Icons.chevron_right_rounded), onPressed: r.running ? null : () => go(r.end, 1)),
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
          SectionTitle(s('fam.advice')),
          GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              for (final (i, a) in r.advice.indexed)
                Padding(
                  padding: EdgeInsets.only(top: i == 0 ? 0 : Sp.s3),
                  child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Icon(Icons.lightbulb_outline_rounded, size: 20, color: context.c.accentStrong),
                    const SizedBox(width: Sp.s3),
                    Expanded(child: Text(a, style: T.body(context).copyWith(height: 1.7))),
                  ]),
                ),
            ]),
          ),
        ],
        if (r.missed?.isNotEmpty ?? false) ...[
          SectionTitle(s('fam.missed')),
          _card([for (final t in r.missed!) _task(t, s)]),
        ],
        if (r.lateHomework?.isNotEmpty ?? false) ...[
          SectionTitle(s('fam.late_homework')),
          _card([for (final t in r.lateHomework!) _task(t, s)]),
        ],
        if (r.newWeak?.isNotEmpty ?? false) topics(s('fam.new_weak'), r.newWeak!),
        if (r.fixed?.isNotEmpty ?? false) topics(s('fam.fixed'), r.fixed!),
        if (r.open?.any((t) => !fresh.contains(t.name)) ?? false)
          topics(s('fam.open'), r.open!.where((t) => !fresh.contains(t.name)).toList()),
        if (r.training?.isNotEmpty ?? false) ...[
          SectionTitle(s('fam.training')),
          _card([for (final t in r.training!) _trained(t, s)]),
        ],
        if (r.subjects.isNotEmpty) ...[
          SectionTitle(s('fam.subjects')),
          _card([
            for (final x in r.subjects)
              Row(children: [
                Expanded(child: Text(x.name, style: T.body(context).copyWith(fontWeight: FontWeight.w700))),
                if (x.old != null) ...[Text(s('cls.rep_first', {'n': pct(x.old)}), style: T.tiny(context)), const SizedBox(width: Sp.s3)],
                Text(pct(x.now), style: T.h3(context)),
              ]),
          ]),
        ],
        if (r.results?.isNotEmpty ?? false) ...[
          SectionTitle(s('fam.results')),
          _card([
            for (final x in r.results!)
              Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(x.title.isEmpty ? x.subject : x.title, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
                    Text([if (x.title.isNotEmpty) x.subject, if (x.at != null) _short(toIso(x.at!))].join(' · '), style: T.small(context)),
                  ]),
                ),
                Text(x.marks != null && x.maxMarks != null ? '${_n(x.marks!)}/${_n(x.maxMarks!)}' : pct(x.score),
                    textDirection: TextDirection.ltr, style: T.h3(context)),
              ]),
          ]),
        ],
      ],
      const SizedBox(height: Sp.s5),
      BrandButton(
        label: s('cls.reports'),
        icon: Icons.assignment_outlined,
        kind: BrandButtonKind.outline,
        onPressed: () => Navigator.of(context)
            .push(MaterialPageRoute<void>(builder: (_) => ReportsScreen(source: childTeacherReportsProvider(_uid), empty: s('fam.no_teacher_reports')))),
      ),
    ];
  }

  String _n(double v) => v % 1 == 0 ? '${v.toInt()}' : v.toStringAsFixed(1);
}

/// One bar per week with its average written on it; a week without results is empty.
class _Weeks extends StatelessWidget {
  final List<WeekAverage> weeks;
  const _Weeks({required this.weeks});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
        for (final w in weeks)
          Expanded(
            child: Semantics(
              label: '${_short(w.week)}: ${pct(w.average)}',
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
                Text(_short(w.week), style: T.tiny(context).copyWith(fontSize: 9.5), maxLines: 1, overflow: TextOverflow.visible, softWrap: false),
              ]),
            ),
          ),
      ]),
    );
  }
}
