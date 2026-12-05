import 'package:flutter/material.dart';

import '../core/theme/tokens.dart';

/// Fades + slides its child up into place once, after a small delay based on [index]:
/// lists and cards cascade in instead of popping. Only the first appearance animates.
class Entrance extends StatefulWidget {
  final Widget child;
  final int index;
  final double offset; // px it rises from
  final Duration step; // delay between items
  const Entrance({
    super.key,
    required this.child,
    this.index = 0,
    this.offset = 18,
    this.step = const Duration(milliseconds: 55),
  });

  @override
  State<Entrance> createState() => _EntranceState();
}

class _EntranceState extends State<Entrance> with SingleTickerProviderStateMixin {
  late final AnimationController _a = AnimationController(vsync: this, duration: const Duration(milliseconds: 520));
  late final Animation<double> _t = CurvedAnimation(parent: _a, curve: Motion.easeOut);

  @override
  void initState() {
    super.initState();
    // cap the cascade so long lists don't make the student wait
    final delay = widget.step * widget.index.clamp(0, 8);
    Future.delayed(delay, () {
      if (mounted) _a.forward();
    });
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.maybeOf(context)?.disableAnimations ?? false) _a.value = 1;
  }

  @override
  void dispose() {
    _a.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _t,
      child: widget.child,
      builder: (_, child) => Opacity(
        opacity: _t.value,
        child: Transform.translate(offset: Offset(0, widget.offset * (1 - _t.value)), child: child),
      ),
    );
  }
}

/// A number that counts up to [value] (and animates when it changes).
class CountUp extends StatelessWidget {
  final double value;
  final TextStyle? style;
  final String Function(double v)? format;
  final Duration duration;
  const CountUp({
    super.key,
    required this.value,
    this.style,
    this.format,
    this.duration = const Duration(milliseconds: 900),
  });

  @override
  Widget build(BuildContext context) {
    return TweenAnimationBuilder<double>(
      tween: Tween(end: value),
      duration: duration,
      curve: Motion.easeOut,
      builder: (_, v, __) => Text(
        format != null ? format!(v) : v.round().toString(),
        style: (style ?? const TextStyle()).copyWith(fontFeatures: const [FontFeature.tabularFigures()]),
      ),
    );
  }
}
