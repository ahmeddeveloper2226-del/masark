import 'package:flutter/material.dart';

import '../core/theme/tokens.dart';

/// Round tick used on task rows. The fill/border fade with a non-overshooting curve (a spring
/// on a decoration can produce negative sizes); the pop is a spring on the scale only.
class CheckCircle extends StatelessWidget {
  final bool done;
  final double size;
  const CheckCircle({super.key, required this.done, this.size = 30});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return AnimatedScale(
      scale: done ? 1.0 : 0.94,
      duration: const Duration(milliseconds: 420),
      curve: Motion.spring,
      child: AnimatedContainer(
        duration: Motion.base,
        curve: Motion.easeOut,
        width: size,
        height: size,
        decoration: BoxDecoration(
          gradient: done ? c.gradientBrand : null,
          shape: BoxShape.circle,
          border: Border.all(color: done ? Colors.transparent : c.border, width: 2),
        ),
        child: AnimatedSwitcher(
          duration: Motion.base,
          transitionBuilder: (child, a) => ScaleTransition(scale: a, child: child),
          child: done
              ? Icon(Icons.check_rounded, key: const ValueKey(1), size: size * 0.66, color: Colors.white)
              : const SizedBox.shrink(key: ValueKey(0)),
        ),
      ),
    );
  }
}
