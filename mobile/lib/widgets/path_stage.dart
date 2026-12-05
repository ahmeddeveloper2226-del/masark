import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/physics.dart';
import 'package:flutter/scheduler.dart';

import '../features/auth/auth_style.dart';
import 'brand_logo.dart';

/// The opening page's signature animation, in one place: three paths ("routes") draw themselves
/// towards the logo, orbit rings and nodes appear, a teal glow blooms and the logo springs in.
///
/// [loop] keeps it alive afterwards for loading screens: the routes keep going and coming
/// (erasing from their start, then drawing again, each out of step), a bright point runs along
/// the main route, the dashed ring turns and the nodes breathe. Used instead of a spinner.
///
/// [appClock] makes every loop stage share one clock that starts with the first one, so when the
/// start-up splash is rebuilt (config -> sign-in check -> session) the animation just continues.
class PathStage extends StatefulWidget {
  final bool loop;
  final bool appClock;
  final double width, height;
  const PathStage({super.key, this.loop = false, this.appClock = false, this.width = 300, this.height = 210});

  /// Seconds the intro (paths + glow + logo spring) takes.
  static const double introSeconds = 1.9;

  static final Stopwatch _app = Stopwatch();

  /// Seconds since the first [appClock] stage started (0 before that).
  static double get appSeconds => _app.elapsedMicroseconds / 1e6;

  @override
  State<PathStage> createState() => _PathStageState();
}

class _PathStageState extends State<PathStage> with SingleTickerProviderStateMixin {
  late final Ticker _ticker;
  double _t = 0;
  late final double _offset; // where this stage's clock starts
  static final _spring = SpringSimulation(const SpringDescription(mass: 1, stiffness: 195, damping: 20), 0, 1, 0);

  @override
  void initState() {
    super.initState();
    if (widget.appClock && !PathStage._app.isRunning) PathStage._app.start();
    _offset = widget.appClock ? PathStage.appSeconds : 0;
    _t = _offset;
    _ticker = createTicker((elapsed) {
      final t = _offset + elapsed.inMicroseconds / 1e6;
      setState(() => _t = t);
      if (!widget.loop && t > PathStage.introSeconds + 0.6) _ticker.stop(); // the spring has settled
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      if (MediaQuery.maybeOf(context)?.disableAnimations ?? false) {
        setState(() => _t = PathStage.introSeconds + 1); // reduced motion: the finished picture, still
      } else {
        _ticker.start();
      }
    });
  }

  @override
  void dispose() {
    _ticker.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = _t;
    // glow behind the logo: opacity [0, .8, .58], scale [.55, 1.12, 1] between 0.55s and 1.85s
    final g = kPathEase.transform(((t - 0.55) / 1.3).clamp(0.0, 1.0));
    var glowOpacity = g < 0.5 ? 0.8 * (g / 0.5) : 0.8 - 0.22 * ((g - 0.5) / 0.5);
    final glowScale = g < 0.5 ? 0.55 + 0.57 * (g / 0.5) : 1.12 - 0.12 * ((g - 0.5) / 0.5);
    if (widget.loop && t > PathStage.introSeconds) {
      glowOpacity += 0.12 * math.sin((t - PathStage.introSeconds) * 2.2); // breathes while loading
    }
    // the logo springs in after 0.6s: opacity 0 -> 1, scale .72 -> 1, y 18 -> 0
    final v = t < 0.6 ? 0.0 : (t - 0.6 > 3 ? 1.0 : _spring.x(t - 0.6));

    return SizedBox(
      width: widget.width,
      height: widget.height,
      child: Stack(alignment: Alignment.center, clipBehavior: Clip.none, children: [
        Positioned.fill(child: CustomPaint(painter: _PathsPainter(t: t, loop: widget.loop))),
        Opacity(
          opacity: glowOpacity.clamp(0.0, 1.0),
          child: Transform.scale(
            scale: glowScale,
            child: Container(
              width: 128,
              height: 128,
              decoration: const BoxDecoration(
                shape: BoxShape.circle,
                color: Color.fromRGBO(44, 230, 206, 0.35),
                boxShadow: [BoxShadow(color: Color.fromRGBO(44, 230, 206, 0.35), blurRadius: 40, spreadRadius: 8)],
              ),
            ),
          ),
        ),
        Transform.translate(
          offset: Offset(0, -8 + 18 * (1 - v)),
          child: Transform.scale(
            scale: 0.72 + 0.28 * v,
            child: Opacity(
              opacity: v.clamp(0.0, 1.0),
              child: BrandLogo(size: BrandLogoSize.lg, showSheen: !(MediaQuery.maybeOf(context)?.disableAnimations ?? false)),
            ),
          ),
        ),
      ]),
    );
  }
}

/// The SVG of the stage (viewBox 360 x 250): two side paths and a glowing main path draw
/// themselves, two orbit rings appear around the logo, and four nodes pop in.
/// [t] is the time in seconds since the intro started.
class _PathsPainter extends CustomPainter {
  final double t;
  final bool loop;
  const _PathsPainter({required this.t, required this.loop});

  static final Path _side1 = Path()
    ..moveTo(28, 224)
    ..cubicTo(76, 206, 108, 182, 136, 154)
    ..cubicTo(154, 136, 166, 126, 180, 118);
  static final Path _side2 = Path()
    ..moveTo(332, 214)
    ..cubicTo(286, 194, 250, 172, 224, 148)
    ..cubicTo(208, 134, 194, 125, 180, 118);
  static final Path _main = Path()
    ..moveTo(88, 244)
    ..cubicTo(102, 198, 212, 188, 198, 152)
    ..cubicTo(190, 130, 166, 128, 180, 108);

  static const double _period = 2.8; // seconds for one "go and come" of a route

  /// 0..1 progress of an animation that starts at [delay] and lasts [duration] seconds.
  double _p(double delay, double duration, [Curve curve = kPathEase]) =>
      curve.transform(((t - delay) / duration).clamp(0.0, 1.0));

  /// While looping: the visible stretch (from..to, 0..1) of a route. Each cycle it holds,
  /// erases from its start towards the logo, then draws itself again from the start.
  (double, double) _loopSpan(double phase) {
    final u = t - PathStage.introSeconds;
    if (!loop || u <= 0) return (0, 1);
    final c = ((u / _period) + phase) % 1.0;
    if (c < 0.2) return (0, 1); // hold
    if (c < 0.58) return (kPathEase.transform((c - 0.2) / 0.38), 1); // going
    return (0, kPathEase.transform((c - 0.58) / 0.42)); // coming back
  }

  static Path _segment(Path path, double from, double to) {
    final out = Path();
    if (to <= from) return out;
    for (final m in path.computeMetrics()) {
      out.addPath(m.extractPath(m.length * from, m.length * to), Offset.zero);
    }
    return out;
  }

  static Offset? _pointAt(Path path, double f) {
    for (final m in path.computeMetrics()) {
      return m.getTangentForOffset(m.length * f.clamp(0.0, 1.0))?.position;
    }
    return null;
  }

  @override
  void paint(Canvas canvas, Size size) {
    // preserveAspectRatio="xMidYMid meet"
    final scale = math.min(size.width / 360, size.height / 250);
    canvas.save();
    canvas.translate((size.width - 360 * scale) / 2, (size.height - 250 * scale) / 2);
    canvas.scale(scale);

    final side = const LinearGradient(colors: [
      Color.fromRGBO(56, 189, 248, 0.08), // #38BDF8 @ .08
      Color.fromRGBO(44, 230, 206, 0.70), // #2CE6CE @ .7
    ]).createShader(Rect.fromPoints(const Offset(15, 225), const Offset(180, 120)));
    final main = const LinearGradient(colors: [
      Color.fromRGBO(8, 127, 122, 0.15), // #087F7A @ .15
      Color.fromRGBO(25, 214, 193, 0.88), // #19D6C1 @ .88
      Color.fromRGBO(169, 255, 244, 1), // #A9FFF4
    ], stops: [0, 0.5, 1]).createShader(Rect.fromPoints(const Offset(65, 240), const Offset(235, 75)));

    void stroke(Path path, Shader shader, double width, double intro, double maxOpacity, double phase,
        {bool glow = false}) {
      if (intro <= 0) return;
      final (from, to0) = _loopSpan(phase);
      final to = math.min(to0, intro);
      final part = _segment(path, from, to);
      final paint = Paint()
        ..shader = shader
        ..style = PaintingStyle.stroke
        ..strokeWidth = width
        ..strokeCap = StrokeCap.round;
      canvas.saveLayer(null, Paint()..color = Color.fromRGBO(0, 0, 0, (maxOpacity * intro).clamp(0.0, 1.0)));
      if (glow) {
        // feGaussianBlur stdDeviation 4.5, merged under the sharp line
        canvas.drawPath(part, Paint()
          ..shader = shader
          ..style = PaintingStyle.stroke
          ..strokeWidth = width
          ..strokeCap = StrokeCap.round
          ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 4.5));
      }
      canvas.drawPath(part, paint);
      canvas.restore();
      // while looping, a bright point leads the main route as it draws itself again
      if (glow && loop && to < 0.999 && to > 0.02 && from == 0) {
        final head = _pointAt(path, to);
        if (head != null) {
          canvas.drawCircle(head, 7, Paint()
            ..color = const Color.fromRGBO(169, 255, 244, 0.45)
            ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 5));
          canvas.drawCircle(head, 3, Paint()..color = const Color(0xFFE6FFFB));
        }
      }
    }

    stroke(_side1, side, 2, _p(0.1, 1.0), 0.7, 0.33);
    stroke(_side2, side, 2, _p(0.2, 1.0), 0.7, 0.66);
    stroke(_main, main, 3.2, _p(0.05, 1.1), 1, 0, glow: true);

    final u = loop ? math.max(0.0, t - PathStage.introSeconds) : 0.0;
    // orbit rings around the logo (cx 180, cy 112); the dashed one turns while loading
    final r1 = _p(0.65, 0.95);
    if (r1 > 0) {
      _dashedCircle(
        canvas,
        const Offset(180, 112),
        74 * (0.85 + 0.15 * r1),
        u * 0.35,
        Paint()
          ..color = Color.fromRGBO(44, 230, 206, 0.24 * 0.55 * r1 * (loop ? 1.6 : 1))
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1,
      );
    }
    final r2 = _p(0.78, 1.05);
    if (r2 > 0) {
      canvas.drawCircle(
        const Offset(180, 112),
        98 * (0.9 + 0.1 * r2),
        Paint()
          ..color = Color.fromRGBO(96, 165, 250, 0.16 * 0.4 * r2)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1,
      );
    }

    // nodes along the paths (they breathe while loading)
    const nodes = [(98.0, 220.0, 0.3, 3.5), (198.0, 154.0, 0.6, 4.0), (76.0, 200.0, 0.42, 3.0), (282.0, 190.0, 0.48, 3.0)];
    for (int i = 0; i < nodes.length; i++) {
      final (x, y, delay, r) = nodes[i];
      final p = _p(delay, 0.32);
      if (p <= 0) continue;
      final pulse = loop ? 1 + 0.25 * math.sin(u * 3 + i * 1.3) : 1.0;
      canvas.drawCircle(Offset(x, y), r * p * pulse, Paint()..color = Color.fromRGBO(149, 255, 241, 0.9 * p));
    }
    canvas.restore();
  }

  /// strokeDasharray="4 6", turned by [rotation] radians
  void _dashedCircle(Canvas canvas, Offset c, double r, double rotation, Paint paint) {
    final circumference = 2 * math.pi * r;
    const dash = 4.0, gap = 6.0;
    final count = (circumference / (dash + gap)).floor();
    final step = 2 * math.pi / count;
    final sweep = step * dash / (dash + gap);
    final rect = Rect.fromCircle(center: c, radius: r);
    for (int i = 0; i < count; i++) {
      canvas.drawArc(rect, -math.pi / 2 + rotation + i * step, sweep, false, paint);
    }
  }

  @override
  bool shouldRepaint(covariant _PathsPainter old) => old.t != t || old.loop != loop;
}
