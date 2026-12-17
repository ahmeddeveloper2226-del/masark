import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/classes.dart';
import '../../state/class_providers.dart';
import '../../state/providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/chat.dart' show directionOf;
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../academic/academic_screen.dart' show StatusPill;
import 'classes_screen.dart' show whenText;

/// Reports teachers wrote for the student, or ([source]) the ones they shared with the parents of a child.
class ReportsScreen extends ConsumerWidget {
  final AutoDisposeFutureProvider<List<TeacherReport>>? source;
  final String? empty;
  const ReportsScreen({super.key, this.source, this.empty});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    String pct(double? v) => v == null ? '—' : '${(v * 100).round()}%';
    final from = source ?? teacherReportsProvider;
    return AsyncPage<List<TeacherReport>>(
      title: s('cls.reports'),
      value: ref.watch(from),
      reload: () => ref.invalidate(from),
      builder: (list) => [
        if (list.isEmpty) StateCard(icon: Icons.assignment_outlined, title: s('cls.no_reports'), text: empty ?? s('cls.no_reports_text')),
        for (final r in list)
          Padding(
            padding: const EdgeInsets.only(bottom: Sp.s4),
            child: GlassCard(
              padding: const EdgeInsets.all(Sp.s4),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text(r.subjectName, style: T.h2(context)),
                Text('${r.teacher} · ${r.className}${r.at == null ? '' : ' · ${whenText(r.at!, s)}'}', style: T.small(context)),
                if (r.comment.isNotEmpty) ...[
                  const SizedBox(height: Sp.s3),
                  Container(
                    padding: const EdgeInsets.all(Sp.s3),
                    decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
                    child: Text(r.comment, textDirection: directionOf(r.comment, context), style: T.body(context).copyWith(height: 1.7)),
                  ),
                ],
                const SizedBox(height: Sp.s3),
                Wrap(spacing: Sp.s5, runSpacing: Sp.s2, children: [
                  for (final (label, value) in [
                    (s('cls.rep_level'), pct(r.level)),
                    (s('cls.rep_recent'), pct(r.recent)),
                    if (r.given > 0) (s('cls.rep_work'), s('cls.rep_of', {'a': '${r.given - r.missing}', 'b': '${r.given}'})),
                  ])
                    Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(label, style: T.small(context)),
                      Text(value, style: T.h2(context)),
                    ]),
                ]),
                for (final t in r.topics.take(8)) ...[
                  Divider(color: c.border, height: Sp.s5),
                  Row(children: [
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(t.name, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
                        if (t.first != null && t.now != null && (t.first! - t.now!).abs() >= 0.05)
                          Text(s('cls.rep_first', {'n': pct(t.first)}), style: T.tiny(context)),
                      ]),
                    ),
                    Text(pct(t.now), style: T.h3(context)),
                    const SizedBox(width: Sp.s2),
                    StatusPill(status: t.status, s: s),
                  ]),
                ],
              ]),
            ),
          ),
      ],
    );
  }
}
