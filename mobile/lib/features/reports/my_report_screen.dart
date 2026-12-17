import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/tokens.dart';
import '../../data/models/family.dart';
import '../../state/family_providers.dart';
import '../../state/providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/masark_chip.dart';
import 'report_body.dart';

/// The student's own report: any week or month, the same numbers a parent or teacher they share with would read.
class MyReportScreen extends ConsumerStatefulWidget {
  const MyReportScreen({super.key});

  @override
  ConsumerState<MyReportScreen> createState() => _MyReportScreenState();
}

class _MyReportScreenState extends ConsumerState<MyReportScreen> {
  String _period = 'week', _on = '';

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final key = (_period, _on);
    return AsyncPage<FamilyReport>(
      title: s('rep.title'),
      value: ref.watch(myReportProvider(key)),
      reload: () => ref.invalidate(myReportProvider(key)),
      action: Wrap(spacing: 8, runSpacing: 8, children: [
        for (final p in const ['week', 'month'])
          MasarkChip(
              label: s('fam.$p'),
              selected: _period == p,
              onTap: () => setState(() {
                    _period = p;
                    _on = '';
                  })),
      ]),
      builder: (r) => [ReportBody(r, s: s, go: (day) => setState(() => _on = day)), const SizedBox(height: Sp.s4)],
    );
  }
}
