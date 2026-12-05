import 'dart:ui';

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
  final bool blur;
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
      child: ClipRRect(
        borderRadius: br,
        child: (blur && gradient == null)
            ? BackdropFilter(filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18), child: inner)
            : inner,
      ),
    );

    if (margin != null) card = Padding(padding: margin!, child: card);
    return onTap == null ? card : PressableScale(onTap: onTap, child: card);
  }
}
