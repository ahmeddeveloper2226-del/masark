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
import '../classes/reports_screen.dart';
import '../reports/report_body.dart';
import 'family_screen.dart' show ChildFacts, StatePill;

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
        builder: (r) => [
          ReportBody(r, s: s, go: (day) => setState(() => _on = day)),
          const SizedBox(height: Sp.s5),
          BrandButton(
            label: s('cls.reports'),
            icon: Icons.assignment_outlined,
            kind: BrandButtonKind.outline,
            onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(
                builder: (_) => ReportsScreen(source: childTeacherReportsProvider(_uid), empty: s('fam.no_teacher_reports')))),
          ),
        ],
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

  List<Widget> _now(ChildNow n, S s) {
    Widget quiet(String text) => LinesCard([Text(text, style: T.muted(context))]);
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
        quiet(s('fam.not_shared'))
      else if (n.late.isEmpty)
        quiet(s('fam.late_none'))
      else
        LinesCard([for (final t in n.late.take(8)) TaskLine(t, s: s, note: s('fam.was_due', {'d': shortDay(t.day)}), bad: true)]),
      SectionTitle(s('fam.next')),
      if (!progress)
        quiet(s('fam.not_shared'))
      else if (days.isEmpty)
        quiet(s('fam.next_none'))
      else
        LinesCard([
          for (final d in days)
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(relativeDay(d, s), style: T.small(context).copyWith(color: context.c.accentStrong, fontWeight: FontWeight.w800)),
              for (final t in n.upcoming.where((t) => t.day == d)) Padding(padding: const EdgeInsets.only(top: 6), child: TaskLine(t, s: s)),
            ]),
        ]),
      SectionTitle(s('fam.training')),
      if (n.training == null)
        quiet(s('fam.not_shared'))
      else if (n.training!.isEmpty)
        quiet(s('fam.training_none'))
      else ...[
        Padding(
            padding: const EdgeInsets.fromLTRB(4, 0, 4, Sp.s3), child: Text(s('fam.training_note'), style: T.small(context).copyWith(height: 1.6))),
        LinesCard([for (final t in n.training!.take(6)) TrainedLine(t, s: s)]),
      ],
      if (n.weeks != null && n.weeks!.any((w) => w.average != null)) ...[
        SectionTitle(s('fam.weeks')),
        LinesCard([AverageBars(n.weeks!)]),
      ],
      const SizedBox(height: Sp.s5),
      TextButton(onPressed: () => _stop(s), child: Text(s('fam.unfollow'), style: TextStyle(color: context.c.bad, fontWeight: FontWeight.w800))),
    ];
  }
}
