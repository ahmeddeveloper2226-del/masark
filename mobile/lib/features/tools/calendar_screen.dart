import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../state/providers.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/skeleton_box.dart';

/// Months -> weeks -> lectures per subject (the website's calendar view, GET /home/calendar).
class CalendarScreen extends ConsumerStatefulWidget {
  const CalendarScreen({super.key});

  @override
  ConsumerState<CalendarScreen> createState() => _CalendarScreenState();
}

class _CalendarScreenState extends ConsumerState<CalendarScreen> {
  int? _month;

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final cal = ref.watch(calendarProvider);
    final subjects = ref.watch(subjectsProvider).valueOrNull ?? const <Subject>[];
    final bySlug = {for (final x in subjects) x.slug: x};

    Widget body;
    if (cal.isLoading && !cal.hasValue) {
      body = ListView(padding: const EdgeInsets.all(Sp.s4), children: const [
        SkeletonBox(height: 44, radius: Rd.pill),
        SizedBox(height: Sp.s4),
        SkeletonBox(height: 140, radius: Rd.lg),
        SizedBox(height: Sp.s3),
        SkeletonBox(height: 140, radius: Rd.lg),
      ]);
    } else if (cal.hasError && !cal.hasValue) {
      final network = cal.error is ApiException && (cal.error as ApiException).network;
      body = ListView(padding: const EdgeInsets.all(Sp.s4), children: [
        StateCard(
          icon: Icons.cloud_off_rounded,
          title: s('home.load_error'),
          text: network ? s('common.offline') : s('common.error'),
          actionLabel: s('common.retry'),
          onAction: () => ref.invalidate(calendarProvider),
        ),
      ]);
    } else {
      final months = cal.valueOrNull ?? const <CalendarMonth>[];
      if (months.isEmpty) {
        body = ListView(padding: const EdgeInsets.all(Sp.s4), children: [
          StateCard(icon: Icons.calendar_month_rounded, title: s('cal.empty')),
        ]);
      } else {
        // default: the month containing today, else the latest
        final nowKey = toIso(DateTime.now()).substring(0, 7);
        final int idx = _month ?? months.indexWhere((m) => m.key.startsWith(nowKey));
        final int sel = (idx < 0 || idx >= months.length) ? months.length - 1 : idx;
        final month = months[sel];
        body = ListView(padding: const EdgeInsets.fromLTRB(Sp.s4, 0, Sp.s4, Sp.s7), children: [
          SizedBox(
            height: 48,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: months.length,
              separatorBuilder: (_, __) => const SizedBox(width: 8),
              itemBuilder: (_, i) => Center(
                child: MasarkChip(
                  label: months[i].label(s.lang),
                  selected: i == sel,
                  onTap: () => setState(() => _month = i),
                ),
              ),
            ),
          ),
          const SizedBox(height: Sp.s3),
          Text(s('cal.done_of', {'done': '${month.completed}', 'total': '${month.total}'}), style: T.muted(context)),
          const SizedBox(height: Sp.s3),
          for (final w in month.weeks)
            Padding(
              padding: const EdgeInsets.only(bottom: Sp.s3),
              child: GlassCard(
                padding: const EdgeInsets.all(Sp.s4),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Expanded(child: Text(s('cal.week', {'n': '${w.index}'}), style: T.h3(context))),
                    Text(_range(w.start, w.end), style: T.small(context)),
                  ]),
                  const SizedBox(height: Sp.s2),
                  if (w.lectureCount == 0)
                    Text(s('cal.empty'), style: T.small(context))
                  else
                    for (final entry in w.subjects.entries)
                      if (entry.value.isNotEmpty)
                        Padding(
                          padding: const EdgeInsets.only(top: Sp.s2),
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Row(children: [
                              Container(
                                width: 10,
                                height: 10,
                                decoration: BoxDecoration(
                                  color: Color(hexToArgb(bySlug[entry.key]?.color ?? '#14B8A2')),
                                  shape: BoxShape.circle,
                                ),
                              ),
                              const SizedBox(width: 6),
                              Text(bySlug[entry.key]?.name ?? entry.key, style: T.small(context).copyWith(color: c.ink900)),
                            ]),
                            const SizedBox(height: 4),
                            Wrap(spacing: 6, runSpacing: 6, children: [
                              for (final l in entry.value)
                                TagPill(
                                  text: l.title,
                                  color: l.isCompleted ? c.good : (l.isOverdue ? c.bad : c.accentStrong),
                                  background: l.isCompleted ? c.goodBg : (l.isOverdue ? c.badBg : c.recessed),
                                ),
                            ]),
                          ]),
                        ),
                ]),
              ),
            ),
        ]);
      }
    }

    return Scaffold(
      body: SafeArea(
        child: Column(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s2, Sp.s2, Sp.s4, Sp.s2),
            child: Row(children: [
              IconButton(icon: Icon(Icons.arrow_back_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
              Expanded(child: Text(s('cal.title'), style: T.h1(context))),
            ]),
          ),
          Expanded(
            child: RefreshIndicator(
              color: c.accent,
              onRefresh: () async {
                ref.invalidate(calendarProvider);
                try {
                  await ref.read(calendarProvider.future);
                } catch (_) {}
              },
              child: body,
            ),
          ),
        ]),
      ),
    );
  }

  String _range(String a, String b) {
    final x = parseDay(a), y = parseDay(b);
    if (x == null || y == null) return '';
    return '${x.day}/${x.month} – ${y.day}/${y.month}';
  }
}
