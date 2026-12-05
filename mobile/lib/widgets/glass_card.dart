import 'package:flutter/material.dart';

import '../core/theme/tokens.dart';
import 'pressable.dart';

/// The website's frosted-glass card: translucent fill + blur + light border + soft teal shadow.
class GlassCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final double radius;
  final VoidCallback? onTap;
  final Gradient? gradient; // e.g. brand gradient for the "verse card" style
  final bool blur; // kept for callers; cards are never live-blurred any more
  final EdgeInsetsGeometry? margin;

  const GlassCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(Sp.s5),
    this.radius = Rd.lg,
    this.onTap,
    this.gradient,
    this.blur = true,
    this.margin,
  });

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final br = BorderRadius.circular(radius);
    final inner = Container(
      padding: padding,
      decoration: BoxDecoration(
        color: gradient == null ? c.glass : null,
        gradient: gradient,
        borderRadius: br,
        border: Border.all(color: gradient == null ? c.glassBorder : Colors.transparent),
      ),
      child: child,
    );

    Widget card = DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: br,
        boxShadow: gradient == null ? c.shadowMd : c.shadowBrand,
      ),
      // No BackdropFilter: a live blur under every card made each card re-blur the screen behind it
      // on every frame (the background is animated), which was the main cause of slow scrolling.
      // A slightly denser glass fill gives the same look for a fraction of the cost.
      child: ClipRRect(borderRadius: br, child: inner),
    );

    if (margin != null) card = Padding(padding: margin!, child: card);
    return onTap == null ? card : PressableScale(onTap: onTap, child: card);
  }
}
