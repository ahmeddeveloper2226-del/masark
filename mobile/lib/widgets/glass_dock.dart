import 'package:flutter/material.dart';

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

/// The website's floating glass tab bar (.tab-bar): rounded 30, blurred, selected = brand gradient.
class GlassDock extends StatelessWidget {
  final List<DockItem> items;
  final int index;
  final ValueChanged<int> onTap;
  const GlassDock({super.key, required this.items, required this.index, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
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
              child: Row(
                children: [
                  for (int i = 0; i < items.length; i++)
                    Expanded(
                      child: PressableScale(
                        onTap: () => onTap(i),
                        scale: 0.92,
                        child: AnimatedContainer(
                          duration: Motion.base,
                          curve: Motion.spring,
                          padding: const EdgeInsets.symmetric(vertical: 8),
                          decoration: BoxDecoration(
                            gradient: i == index ? c.gradientBrand : null,
                            borderRadius: BorderRadius.circular(24),
                            boxShadow: i == index ? c.shadowBrand : null,
                          ),
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(i == index ? items[i].activeIcon : items[i].icon,
                                  size: 22, color: i == index ? Colors.white : c.ink500),
                              const SizedBox(height: 2),
                              Text(
                                items[i].label,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: T.tiny(context).copyWith(
                                  color: i == index ? Colors.white : c.ink500,
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
