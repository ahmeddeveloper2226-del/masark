import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';

/// A row of equal pill tabs with a sliding highlight (no colour <-> gradient lerp, so no flash).
class PillTabs extends StatelessWidget {
  final List<String> labels;
  final int index;
  final ValueChanged<int> onChanged;
  final bool dense;
  const PillTabs({super.key, required this.labels, required this.index, required this.onChanged, this.dense = false});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final h = dense ? 38.0 : 46.0;
    return Container(
      height: h,
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(
        color: c.glass,
        borderRadius: BorderRadius.circular(Rd.pill),
        border: Border.all(color: c.glassBorder),
      ),
      child: LayoutBuilder(builder: (context, box) {
        final w = box.maxWidth / labels.length;
        final rtl = Directionality.of(context) == TextDirection.rtl;
        return Stack(children: [
          AnimatedPositioned(
            duration: Motion.base,
            curve: Motion.easeOut,
            left: rtl ? null : w * index,
            right: rtl ? w * index : null,
            top: 0,
            bottom: 0,
            width: w,
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: c.gradientBrand,
                borderRadius: BorderRadius.circular(Rd.pill),
                boxShadow: c.shadowBrand,
              ),
            ),
          ),
          Row(children: [
            for (int i = 0; i < labels.length; i++)
              Expanded(
                child: GestureDetector(
                  behavior: HitTestBehavior.opaque,
                  onTap: () {
                    if (i != index) HapticFeedback.selectionClick();
                    onChanged(i);
                  },
                  child: Center(
                    child: AnimatedDefaultTextStyle(
                      duration: Motion.fast,
                      style: (dense ? T.small(context) : T.body(context)).copyWith(
                        fontWeight: FontWeight.w800,
                        color: i == index ? Colors.white : c.ink700,
                      ),
                      child: Text(labels[i], maxLines: 1, overflow: TextOverflow.ellipsis),
                    ),
                  ),
                ),
              ),
          ]),
        ]);
      }),
    );
  }
}
