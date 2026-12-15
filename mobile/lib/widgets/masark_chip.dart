import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import 'pressable.dart';

/// .chip / .chip.selected: pill, selected = brand gradient with glow.
class MasarkChip extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback? onTap;
  final IconData? icon;
  final Color? dot; // small colour dot (subject colour)

  const MasarkChip({super.key, required this.label, this.selected = false, this.onTap, this.icon, this.dot});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final fg = selected ? Colors.white : c.ink700;
    return PressableScale(
      onTap: onTap,
      scale: 0.94,
      child: AnimatedContainer(
        duration: Motion.fast,
        curve: Motion.easeOut,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        decoration: BoxDecoration(
          gradient: selected ? c.gradientBrand : null,
          color: selected ? null : c.card,
          borderRadius: BorderRadius.circular(Rd.pill),
          border: Border.all(color: selected ? Colors.transparent : c.border, width: 1.5),
          boxShadow: selected ? c.shadowBrand : null,
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (dot != null) ...[
              Container(width: 9, height: 9, decoration: BoxDecoration(color: dot, shape: BoxShape.circle)),
              const SizedBox(width: 8),
            ],
            if (icon != null) ...[Icon(icon, size: 16, color: fg), const SizedBox(width: 6)],
            // shortened instead of running off a narrow screen
            Flexible(
                child: Text(label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: T.small(context).copyWith(color: fg, fontWeight: FontWeight.w700))),
          ],
        ),
      ),
    );
  }
}

/// Small coloured pill used for subject names and task kinds (.lec-subject).
class TagPill extends StatelessWidget {
  final String text;
  final Color? color;
  final Color? background;
  const TagPill({super.key, required this.text, this.color, this.background});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final fg = color ?? c.accentStrong;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
      decoration: BoxDecoration(
        color: background ?? c.recessed,
        borderRadius: BorderRadius.circular(Rd.pill),
      ),
      child: Text(text, style: T.tiny(context).copyWith(color: fg, fontWeight: FontWeight.w800)),
    );
  }
}
