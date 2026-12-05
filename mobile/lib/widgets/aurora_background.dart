import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../core/theme/tokens.dart';

/// The website's drifting turquoise / violet / pink "aurora" behind every screen.
class AuroraBackground extends StatefulWidget {
  final Widget child;
  const AuroraBackground({super.key, required this.child});

  @override
  State<AuroraBackground> createState() => _AuroraBackgroundState();
}

class _AuroraBackgroundState extends State<AuroraBackground> with SingleTickerProviderStateMixin {
  late final AnimationController _ctl =
      AnimationController(vsync: this, duration: const Duration(seconds: 22))..repeat(reverse: true);

  @override
  void dispose() {
    _ctl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final still = MediaQuery.of(context).disableAnimations;
    return Stack(
      fit: StackFit.expand,
      children: [
        ColoredBox(color: c.bg),
        RepaintBoundary(
          child: AnimatedBuilder(
            animation: _ctl,
            builder: (context, _) => CustomPaint(
              painter: _AuroraPainter(c, still ? 0.5 : Curves.easeInOut.transform(_ctl.value)),
              size: Size.infinite,
            ),
          ),
        ),
        widget.child,
      ],
    );
  }
}

class _AuroraPainter extends CustomPainter {
  final MasarkColors c;
  final double t;
  _AuroraPainter(this.c, this.t);

  @override
  void paint(Canvas canvas, Size size) {
    final radius = math.max(size.width, size.height) * 0.55;
    final alpha = (255 * (c.isDark ? 0.75 : 0.55)).round();
    void blob(Color color, double x, double y, double dx, double dy) {
      final center = Offset(size.width * (x + dx * t), size.height * (y + dy * t));
      final shader = RadialGradient(
        colors: [color.withAlpha(alpha), color.withAlpha(0)],
      ).createShader(Rect.fromCircle(center: center, radius: radius));
      canvas.drawCircle(center, radius, Paint()..shader = shader);
    }

    blob(c.aurora1, 0.18, 0.22, 0.12, 0.06);
    blob(c.aurora2, 0.82, 0.28, -0.10, 0.10);
    blob(c.aurora3, 0.62, 0.88, -0.14, -0.08);
  }

  @override
  bool shouldRepaint(covariant _AuroraPainter old) => old.t != t || old.c.isDark != c.isDark;
}
