import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../core/theme/tokens.dart';

/// The app background from the design's "AuroraPathBackground": a deep teal gradient, a faint
/// coordinate mesh, three drifting aurora plumes (emerald, sapphire, cyan), glowing route curves
/// with a light running along two of them, and a vignette so cards stay readable.
/// Light theme: the same composition, softened onto the light background.
///
/// Built to cost almost nothing per frame:
///  * the plumes are radial gradients (the design's CSS blur is simulated, never computed);
///  * everything sits on its own repaint layer, so the screens above are never repainted by it;
///  * the animation pauses while anything scrolls (all the GPU goes to the scrolling) and
///    resumes when it stops.
class AuroraBackground extends StatefulWidget {
  final Widget child;
  const AuroraBackground({super.key, required this.child});

  @override
  State<AuroraBackground> createState() => _AuroraBackgroundState();
}

class _AuroraBackgroundState extends State<AuroraBackground> with SingleTickerProviderStateMixin {
  // one clock for every movement; each piece loops on its own period (seconds)
  late final AnimationController _clock =
      AnimationController(vsync: this, duration: const Duration(seconds: 1000))..repeat();
  int _scrolling = 0;

  @override
  void dispose() {
    _clock.dispose();
    super.dispose();
  }

  bool _onScroll(ScrollNotification n) {
    if (n is ScrollStartNotification) {
      _scrolling++;
      if (_clock.isAnimating) _clock.stop(canceled: false);
    } else if (n is ScrollEndNotification) {
      _scrolling = math.max(0, _scrolling - 1);
      if (_scrolling == 0 && !_clock.isAnimating && mounted) _clock.repeat();
    }
    return false; // let the screens see it too
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final still = MediaQuery.of(context).disableAnimations;
    return Stack(
      fit: StackFit.expand,
      children: [
        RepaintBoundary(
          child: CustomPaint(
            painter: _AuroraPathPainter(dark: c.isDark, bg: c.bg, clock: still ? null : _clock),
            size: Size.infinite,
          ),
        ),
        NotificationListener<ScrollNotification>(onNotification: _onScroll, child: widget.child),
      ],
    );
  }
}

class _AuroraPathPainter extends CustomPainter {
  final bool dark;
  final Color bg;
  final Animation<double>? clock;
  _AuroraPathPainter({required this.dark, required this.bg, required this.clock}) : super(repaint: clock);

  double get _seconds => (clock?.value ?? 0) * 1000;

  // the design's three SVG curves (viewBox 400 x 820, stretched to the screen)
  static final Path _a = Path()
    ..moveTo(-24, 790)
    ..cubicTo(95, 660, 310, 595, 250, 420)
    ..cubicTo(195, 260, 65, 230, 310, 35);
  static final Path _b = Path()
    ..moveTo(425, 720)
    ..cubicTo(310, 590, 90, 545, 145, 365)
    ..cubicTo(195, 200, 340, 190, 95, 10);
  static final Path _c = Path()
    ..moveTo(60, 820)
    ..cubicTo(155, 680, 260, 640, 210, 475)
    ..cubicTo(165, 325, 290, 250, 385, 110);

  /// keyframes [k] at evenly spaced times over [period] seconds, eased in-out between them
  double _kf(List<double> k, double period, [double offset = 0]) {
    final p = ((_seconds + offset) % period) / period * (k.length - 1);
    final i = p.floor().clamp(0, k.length - 2);
    final f = Curves.easeInOut.transform(p - i);
    return k[i] + (k[i + 1] - k[i]) * f;
  }

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    final rect = Offset.zero & size;

    // base: from-[#032329] via-[#053B45] to-[#04283B]
    canvas.drawRect(
      rect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: dark
              ? const [Color(0xFF032329), Color(0xFF053B45), Color(0xFF04283B)]
              : [bg, const Color(0xFFF1FBF9), const Color(0xFFEAF4FB)],
        ).createShader(rect),
    );

    // coordinate mesh: 36px, rgba(125,249,232,.45) at 4.5% opacity
    final mesh = Paint()
      ..color = dark ? const Color.fromRGBO(125, 249, 232, 0.45 * 0.045) : const Color.fromRGBO(13, 148, 136, 0.05)
      ..strokeWidth = 1;
    for (double x = 0; x <= w; x += 36) {
      canvas.drawLine(Offset(x, 0), Offset(x, h), mesh);
    }
    for (double y = 0; y <= h; y += 36) {
      canvas.drawLine(Offset(0, y), Offset(w, y), mesh);
    }

    // aurora plumes: an ellipse of w x h px with a CSS blur of b px ~ a radial gradient that
    // reaches ~ (size/2 + b) and fades from the colour's alpha to 0
    final light = dark ? 1.0 : 0.45;
    void plume(Color color, double alpha, Offset topLeft, Size s, double blur, double dx, double dy, double scale) {
      final center = topLeft + Offset(s.width / 2 + dx, s.height / 2 + dy);
      final rx = (s.width / 2 + blur) * scale, ry = (s.height / 2 + blur) * scale;
      canvas.save();
      canvas.translate(center.dx, center.dy);
      canvas.scale(1, ry / rx);
      final r = Rect.fromCircle(center: Offset.zero, radius: rx);
      canvas.drawCircle(
        Offset.zero,
        rx,
        Paint()
          ..shader = RadialGradient(
            colors: [
              color.withValues(alpha: alpha * light),
              color.withValues(alpha: alpha * light * 0.45),
              color.withValues(alpha: 0),
            ],
            stops: const [0, 0.45, 1],
          ).createShader(r),
      );
      canvas.restore();
    }

    // 1: emerald #10B981/32, -top-24 -left-20, 340x300, blur 68, 15s
    plume(const Color(0xFF10B981), 0.32, const Offset(-80, -96), const Size(340, 300), 68,
        _kf([0, 68, -14, 0], 15), _kf([0, 46, 18, 0], 15), _kf([1, 1.15, 0.94, 1], 15));
    // 2: sapphire #2563EB/40, top-12 -right-24, 330x320, blur 72, 18s
    plume(const Color(0xFF2563EB), 0.40, Offset(w - 330 + 96, 48), const Size(330, 320), 72,
        _kf([0, -76, 16, 0], 18), _kf([0, 58, -12, 0], 18), _kf([1.04, 0.9, 1.14, 1.04], 18));
    // 3: cyan #06B6D4/26, bottom-16 centred, 360x280, blur 74, 14s
    plume(const Color(0xFF06B6D4), 0.26, Offset(w / 2 - 180, h - 64 - 280), const Size(360, 280), 74,
        _kf([-36, 44, -36], 14), _kf([0, -48, 0], 14), _kf([0.95, 1.1, 0.95], 14));

    // routes: viewBox 400 x 820, preserveAspectRatio="none", group opacity .75
    canvas.save();
    canvas.scale(w / 400, h / 820);
    final o = dark ? 0.75 : 0.5;
    canvas.drawPath(
      _a,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2
        ..strokeCap = StrokeCap.round
        ..shader = LinearGradient(colors: [
          const Color(0xFF10B981).withValues(alpha: 0.08 * o),
          const Color(0xFF2CE6CE).withValues(alpha: 0.45 * o),
          const Color(0xFF60A5FA).withValues(alpha: 0.16 * o),
        ], stops: const [0, 0.45, 1])
            .createShader(Rect.fromPoints(const Offset(20, 780), const Offset(360, 60))),
    );
    canvas.drawPath(
      _b,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.6
        ..strokeCap = StrokeCap.round
        ..shader = LinearGradient(colors: [
          const Color(0xFF2563EB).withValues(alpha: 0.08 * o),
          const Color(0xFF38BDF8).withValues(alpha: 0.38 * o),
          const Color(0xFF34D399).withValues(alpha: 0.12 * o),
        ], stops: const [0, 0.5, 1])
            .createShader(Rect.fromPoints(const Offset(380, 720), const Offset(40, 120))),
    );
    // dashed third route (4 8)
    final dash = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1
      ..color = const Color(0xFF5EEAD4).withValues(alpha: 0.14 * o);
    for (final m in _c.computeMetrics()) {
      for (double d = 0; d < m.length; d += 12) {
        canvas.drawPath(m.extractPath(d, d + 4), dash);
      }
    }
    // the lights running along routes A (7.5s) and B (9.2s, starts 1.8s later)
    void runner(Path p, Color color, double width, double dashLen, double gap, double period, double delay) {
      final t = _seconds - delay;
      if (t < 0) return;
      final m = p.computeMetrics().first;
      final cycle = dashLen + gap; // the SVG dash pattern; offset runs cycle -> 0
      final head = ((t % period) / period) * cycle; // distance of the dash start from the path start
      final start = head - dashLen;
      if (head <= 0 || start >= m.length) return;
      final seg = m.extractPath(math.max(0, start), math.min(m.length, head));
      final paint = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = width
        ..strokeCap = StrokeCap.round
        ..color = color.withValues(alpha: dark ? 1 : 0.7);
      canvas.drawPath(seg, Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = width
        ..strokeCap = StrokeCap.round
        ..color = color.withValues(alpha: dark ? 0.8 : 0.5)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 3.5));
      canvas.drawPath(seg, paint);
    }

    if (clock != null) {
      runner(_a, const Color(0xFF99FFF0), 2.6, 68, 920, 7.5, 0);
      runner(_b, const Color(0xFF7DD3FC), 2.2, 54, 900, 9.2, 1.8);
    }
    canvas.restore();

    // vignette: from-[#031F25]/35 via-transparent to-[#031B24]/65
    canvas.drawRect(
      rect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: dark
              ? const [Color.fromRGBO(3, 31, 37, 0.35), Color.fromRGBO(3, 31, 37, 0), Color.fromRGBO(3, 27, 36, 0.65)]
              : [bg.withValues(alpha: 0.25), bg.withValues(alpha: 0), bg.withValues(alpha: 0.35)],
        ).createShader(rect),
    );
  }

  @override
  bool shouldRepaint(covariant _AuroraPathPainter old) => old.dark != dark || old.bg != bg || old.clock != clock;
}
