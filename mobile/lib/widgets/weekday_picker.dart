import 'package:flutter/material.dart';

import '../core/l10n/strings.dart';
import 'masark_chip.dart';

/// Seven day chips, Saturday first (Egyptian week). Values are API weekdays: 0 = Monday .. 6 = Sunday.
class WeekdayPicker extends StatelessWidget {
  final Set<int> selected;
  final ValueChanged<Set<int>> onChanged;
  final S s;
  final Set<int> disabled;

  const WeekdayPicker({
    super.key,
    required this.selected,
    required this.onChanged,
    required this.s,
    this.disabled = const {},
  });

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final d in kWeekOrder)
          MasarkChip(
            label: s.dayShort(d),
            selected: selected.contains(d),
            onTap: disabled.contains(d)
                ? null
                : () {
                    final next = {...selected};
                    if (!next.remove(d)) next.add(d);
                    onChanged(next);
                  },
          ),
      ],
    );
  }
}
