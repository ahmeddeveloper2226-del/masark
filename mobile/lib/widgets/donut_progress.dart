import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';

/// .donut: ring that animates to the percentage; green >= 50%, red below (status colours only).
class DonutProgress extends StatelessWidget {
  final double percent; // 0..100
  final double size;
  final Color? color;
  final String? label;

  const DonutProgress({super.key, required this.percent, this.size = 120, this.color, this.label});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final ring = color ?? (percent >= 50 ? c.good : c.bad);
    final target = (percent.clamp(0, 100)) / 100.0;
    return TweenAnimationBuilder<double>(
      tween: Tween<double>(begin: 0, end: target),
      duration: const Duration(milliseconds: 1300),
      curve: Motion.easeOut,
      builder: (context, v, _) => SizedBox(
        width: size,
        height: size,
        child: CustomPaint(
          painter: _DonutPainter(progress: v, color: ring, track: c.recessed),
          child: Center(
            child: Text(
              label ?? '${(v * 100).round()}%',
              style: T.h2(context).copyWith(fontSize: size * 0.2),
            ),
          ),
        ),
      ),
    );
  }
}

class _DonutPainter extends CustomPainter {
  final double progress;
  final Color color;
  final Color track;
  _DonutPainter({required this.progress, required this.color, required this.track});

  @override
  void paint(Canvas canvas, Size size) {
    final stroke = size.width * 0.15;
    final rect = Rect.fromLTWH(stroke / 2, stroke / 2, size.width - stroke, size.height - stroke);
    final base = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke
      ..color = track;
    canvas.drawArc(rect, 0, math.pi * 2, false, base);
    if (progress > 0) {
      final p = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = stroke
        ..strokeCap = StrokeCap.round
        ..color = color;
      canvas.drawArc(rect, -math.pi / 2, math.pi * 2 * progress, false, p);
    }
  }

  @override
  bool shouldRepaint(covariant _DonutPainter old) =>
      old.progress != progress || old.color != color || old.track != track;
}
