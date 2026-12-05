import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import 'glass_card.dart';
import 'pressable.dart';

class DockItem {
  final IconData icon;
  final IconData activeIcon;
  final String label;
  const DockItem(this.icon, this.activeIcon, this.label);
}

/// The website's floating glass tab bar (.tab-bar). One brand-gradient pill slides between the
/// tabs with a spring; the active icon pops. (The pill only MOVES with the spring: animating a
/// shadow with an overshooting curve gives a negative blur and crashes in debug builds.)
class GlassDock extends StatelessWidget {
  final List<DockItem> items;
  final int index;
  final ValueChanged<int> onTap;
  const GlassDock({super.key, required this.items, required this.index, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final rtl = Directionality.of(context) == TextDirection.rtl;
    return SafeArea(
      top: false,
      child: Align(
        heightFactor: 1,
        alignment: Alignment.bottomCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 456),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 12),
            child: GlassCard(
              radius: 30,
              padding: const EdgeInsets.all(6),
              child: LayoutBuilder(builder: (context, box) {
                final w = box.maxWidth / items.length;
                final slot = rtl ? items.length - 1 - index : index;
                return SizedBox(
                  height: 56,
                  child: Stack(children: [
                    AnimatedPositioned(
                      duration: const Duration(milliseconds: 420),
                      curve: Motion.spring,
                      left: slot * w,
                      top: 0,
                      bottom: 0,
                      width: w,
                      child: DecoratedBox(
                        decoration: BoxDecoration(
                          gradient: c.gradientBrand,
                          borderRadius: BorderRadius.circular(24),
                          boxShadow: c.shadowBrand,
                        ),
                      ),
                    ),
                    Row(children: [
                      for (int i = 0; i < items.length; i++)
                        Expanded(
                          child: PressableScale(
                            onTap: () {
                              if (i != index) HapticFeedback.selectionClick();
                              onTap(i);
                            },
                            scale: 0.9,
                            child: _DockButton(item: items[i], active: i == index),
                          ),
                        ),
                    ]),
                  ]),
                );
              }),
            ),
          ),
        ),
      ),
    );
  }
}

class _DockButton extends StatelessWidget {
  final DockItem item;
  final bool active;
  const _DockButton({required this.item, required this.active});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return TweenAnimationBuilder<double>(
      tween: Tween(end: active ? 1 : 0),
      duration: const Duration(milliseconds: 260),
      curve: Motion.easeOut,
      builder: (context, v, _) {
        final color = Color.lerp(c.ink500, Colors.white, v)!;
        return Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            // the active icon pops a little (scale only: safe with an overshooting curve)
            AnimatedScale(
              scale: active ? 1.12 : 1,
              duration: const Duration(milliseconds: 380),
              curve: Motion.spring,
              child: Icon(active ? item.activeIcon : item.icon, size: 22, color: color),
            ),
            const SizedBox(height: 2),
            Text(
              item.label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: T.tiny(context).copyWith(color: color, fontWeight: FontWeight.w800),
            ),
          ],
        );
      },
    );
  }
}
