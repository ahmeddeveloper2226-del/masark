import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/physics.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../state/providers.dart';
import '../../widgets/brand_logo.dart';
import 'auth_style.dart';

/// The opening page (port of the design's OpeningPage.tsx): paths draw themselves towards the
/// logo, the logo springs in with a light sheen, then the headline, the three pillars and the
/// "Continue to Sign In" button fade up.
class OpeningScreen extends ConsumerStatefulWidget {
  final VoidCallback onContinue;
  const OpeningScreen({super.key, required this.onContinue});

  @override
  ConsumerState<OpeningScreen> createState() => _OpeningScreenState();
}

class _OpeningScreenState extends ConsumerState<OpeningScreen> with TickerProviderStateMixin {
  static const double _total = 1.9; // seconds: the last entrance (glow) ends at 1.85s
  late final AnimationController _intro =
      AnimationController(vsync: this, duration: Duration(milliseconds: (_total * 1000).round()));
  // the logo: type 'spring', stiffness 195, damping 20, delay 0.6s
  late final AnimationController _logo = AnimationController.unbounded(vsync: this);
  Timer? _logoDelay;
  int _replay = 0; // restarts the logo's sheen

  bool get _reduceMotion => MediaQuery.maybeOf(context)?.disableAnimations ?? false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _play());
  }

  void _play() {
    if (!mounted) return;
    _logoDelay?.cancel();
    if (_reduceMotion) {
      _intro.value = 1;
      _logo.value = 1;
      return;
    }
    _intro.forward(from: 0);
    _logo.value = 0;
    _logoDelay = Timer(const Duration(milliseconds: 600), () {
      if (!mounted) return;
      _logo.animateWith(SpringSimulation(const SpringDescription(mass: 1, stiffness: 195, damping: 20), 0, 1, 0));
    });
  }

  void _replayIntro() {
    setState(() => _replay++);
    _play();
  }

  @override
  void dispose() {
    _logoDelay?.cancel();
    _intro.dispose();
    _logo.dispose();
    super.dispose();
  }

  /// Fade + slide up between [start] and [start + duration] seconds.
  Widget _enter(double start, double duration, double dy, Widget child) {
    final a = timeline(_intro, start, start + duration, _total);
    return AnimatedBuilder(
      animation: a,
      builder: (_, c) => Opacity(
        opacity: a.value,
        child: Transform.translate(offset: Offset(0, dy * (1 - a.value)), child: c),
      ),
      child: child,
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final rtl = s.isAr;

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light.copyWith(statusBarColor: Colors.transparent),
      child: Scaffold(
        backgroundColor: const Color(0xFF073E47),
        body: Stack(children: [
          // bg-gradient-to-b from-[#04242A] via-[#073E47] to-[#08384A]
          const Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [Color(0xFF04242A), Color(0xFF073E47), Color(0xFF08384A)],
                ),
              ),
            ),
          ),
          // subtle coordinate grid: 34px lines at 6% opacity
          const Positioned.fill(child: Opacity(opacity: 0.06, child: CustomPaint(painter: _GridPainter()))),
          // teal + soft blue haze
          const Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  center: Alignment(0, -0.48),
                  radius: 1.0,
                  colors: [Color.fromRGBO(44, 230, 206, 0.20), Color.fromRGBO(44, 230, 206, 0)],
                  stops: [0, 0.58],
                ),
              ),
            ),
          ),
          const Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  center: Alignment(0.6, 0.56),
                  radius: 1.0,
                  colors: [Color.fromRGBO(56, 139, 255, 0.22), Color.fromRGBO(56, 139, 255, 0)],
                  stops: [0, 0.55],
                ),
              ),
            ),
          ),
          SafeArea(
            child: Column(children: [
              _header(s),
              Expanded(
                child: LayoutBuilder(
                  builder: (context, box) => SingleChildScrollView(
                    child: ConstrainedBox(
                      constraints: BoxConstraints(minHeight: box.maxHeight),
                      child: IntrinsicHeight(
                        child: Padding(
                          padding: const EdgeInsets.fromLTRB(20, 4, 20, 28),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              _stage(s),
                              const SizedBox(height: 12),
                              _copy(s),
                              const SizedBox(height: 12),
                              _enter(
                                1.28,
                                0.45,
                                10,
                                Padding(
                                  padding: const EdgeInsets.only(top: 4),
                                  child: _ContinueButton(
                                    label: s('op.continue'),
                                    s: s,
                                    rtl: rtl,
                                    onTap: widget.onContinue,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ]),
          ),
        ]),
      ),
    );
  }

  Widget _header(S s) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
      child: Row(children: [
        const BrandLogo(size: BrandLogoSize.sm),
        const SizedBox(width: 8),
        Expanded(
          child: Text(s('app.name'),
              style: authFont(s, size: 14, weight: FontWeight.w700, letterSpacing: -0.2),
              maxLines: 1,
              overflow: TextOverflow.ellipsis),
        ),
        Tooltip(
          message: s('op.replay'),
          child: InkWell(
            borderRadius: BorderRadius.circular(12),
            onTap: _replayIntro,
            child: const SizedBox(
              width: 40,
              height: 40,
              child: Icon(Icons.replay_rounded, size: 16, color: Color(0xFFB8E8E2)),
            ),
          ),
        ),
        const SizedBox(width: 6),
        LangPill(s: s, onTap: () => ref.read(localeProvider.notifier).set(s.isAr ? 'en' : 'ar')),
      ]),
    );
  }

  /// The path-reveal stage with the glowing logo (300 x 210, the SVG's viewBox is 360 x 250).
  Widget _stage(S s) {
    final glow = timeline(_intro, 0.55, 1.85, _total, curve: Curves.linear);
    return Column(children: [
      Center(
        child: SizedBox(
          width: 300,
          height: 210,
          child: Stack(alignment: Alignment.center, clipBehavior: Clip.none, children: [
            Positioned.fill(
              child: AnimatedBuilder(
                animation: _intro,
                builder: (_, __) => CustomPaint(painter: _PathsPainter(t: _intro.value * _total)),
              ),
            ),
            // the soft teal glow behind the logo: opacity [0, .8, .58], scale [.55, 1.12, 1]
            AnimatedBuilder(
              animation: glow,
              builder: (_, __) {
                final v = kPathEase.transform(glow.value);
                final opacity = v < 0.5 ? 0.8 * (v / 0.5) : 0.8 - 0.22 * ((v - 0.5) / 0.5);
                final scale = v < 0.5 ? 0.55 + 0.57 * (v / 0.5) : 1.12 - 0.12 * ((v - 0.5) / 0.5);
                return Opacity(
                  opacity: opacity.clamp(0.0, 1.0),
                  child: Transform.scale(
                    scale: scale,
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
                );
              },
            ),
            // the logo springs in: opacity 0 -> 1, scale .72 -> 1, y 18 -> 0
            AnimatedBuilder(
              animation: _logo,
              builder: (_, child) {
                final v = _logo.value;
                return Transform.translate(
                  offset: Offset(0, -8 + 18 * (1 - v)), // -mt-2
                  child: Transform.scale(
                    scale: 0.72 + 0.28 * v,
                    child: Opacity(opacity: v.clamp(0.0, 1.0), child: child),
                  ),
                );
              },
              child: BrandLogo(key: ValueKey(_replay), size: BrandLogoSize.lg, showSheen: !_reduceMotion),
            ),
          ]),
        ),
      ),
      _enter(
        1.0,
        0.45,
        6,
        Text(s('op.caption'),
            textAlign: TextAlign.center, style: authFont(s, size: 11, color: const Color(0xFF9CE0D8))),
      ),
    ]);
  }

  Widget _copy(S s) {
    final pillars = [
      (s('op.p1_title'), s('op.p1_detail')),
      (s('op.p2_title'), s('op.p2_detail')),
      (s('op.p3_title'), s('op.p3_detail')),
    ];
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      _enter(
        0.95,
        0.55,
        12,
        Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Wrap(crossAxisAlignment: WrapCrossAlignment.center, spacing: 8, children: [
            Text(s('app.name'), style: authFont(s, size: 12, weight: FontWeight.w600, color: const Color(0xFF5DF2DF))),
            Text('·', style: authFont(s, size: 12, color: Colors.white.withValues(alpha: 0.30))),
            Text(s('op.brand_subtitle'), style: authFont(s, size: 12, color: const Color(0xFFA8DAD4))),
          ]),
          const SizedBox(height: 4),
          Text(s('op.headline'),
              style: authFont(s, size: 23.2, weight: FontWeight.w700, height: 1.2, letterSpacing: -0.4)),
          const SizedBox(height: 8),
          Text(s('op.subheadline'), style: authFont(s, size: 13, height: 1.62, color: const Color(0xFFC2E6E2))),
        ]),
      ),
      const SizedBox(height: 14),
      _enter(
        1.15,
        0.5,
        10,
        Container(
          padding: const EdgeInsets.only(top: 14),
          decoration: BoxDecoration(border: Border(top: BorderSide(color: Colors.white.withValues(alpha: 0.15)))),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            for (int i = 0; i < pillars.length; i++) ...[
              if (i > 0) const SizedBox(width: 10),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Text('0${i + 1}.',
                        style: authFont(s, size: 11, weight: FontWeight.w600, color: const Color(0xFF5DF2DF))
                            .copyWith(fontFeatures: const [FontFeature.tabularFigures()])),
                    const SizedBox(width: 4),
                    Flexible(
                      child: Text(pillars[i].$1,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: authFont(s, size: 12, weight: FontWeight.w600)),
                    ),
                  ]),
                  const SizedBox(height: 2),
                  Text(pillars[i].$2,
                      maxLines: 3,
                      overflow: TextOverflow.ellipsis,
                      style: authFont(s, size: 11, height: 1.375, color: const Color(0xFFA2D5CF))),
                ]),
              ),
            ],
          ]),
        ),
      ),
    ]);
  }
}

class _ContinueButton extends StatefulWidget {
  final String label;
  final S s;
  final bool rtl;
  final VoidCallback onTap;
  const _ContinueButton({required this.label, required this.s, required this.rtl, required this.onTap});

  @override
  State<_ContinueButton> createState() => _ContinueButtonState();
}

class _ContinueButtonState extends State<_ContinueButton> {
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTapDown: (_) => setState(() => _down = true),
      onTapCancel: () => setState(() => _down = false),
      onTapUp: (_) => setState(() => _down = false),
      onTap: () {
        HapticFeedback.selectionClick();
        widget.onTap();
      },
      child: AnimatedScale(
        scale: _down ? 0.98 : 1,
        duration: const Duration(milliseconds: 120),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          constraints: const BoxConstraints(minHeight: 48),
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
          decoration: BoxDecoration(
            color: _down ? const Color(0xFF49F2DC) : const Color(0xFF2CE6CE),
            borderRadius: BorderRadius.circular(16),
            boxShadow: const [
              BoxShadow(color: Color.fromRGBO(44, 230, 206, 0.55), blurRadius: 34, spreadRadius: -10, offset: Offset(0, 14)),
            ],
          ),
          child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            Flexible(
              child: Text(widget.label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: authFont(widget.s, size: 14, weight: FontWeight.w600, color: const Color(0xFF042328))),
            ),
            const SizedBox(width: 8),
            Icon(widget.rtl ? Icons.arrow_back_rounded : Icons.arrow_forward_rounded,
                size: 16, color: const Color(0xFF042328)),
          ]),
        ),
      ),
    );
  }
}

class _GridPainter extends CustomPainter {
  const _GridPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final p = Paint()
      ..color = const Color.fromRGBO(93, 242, 223, 0.45)
      ..strokeWidth = 1;
    for (double x = 0; x <= size.width; x += 34) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), p);
    }
    for (double y = 0; y <= size.height; y += 34) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), p);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// The SVG of the stage (viewBox 360 x 250): two side paths and a glowing main path draw
/// themselves, two orbit rings appear around the logo, and four nodes pop in.
/// [t] is the time in seconds since the intro started.
class _PathsPainter extends CustomPainter {
  final double t;
  const _PathsPainter({required this.t});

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

  /// 0..1 progress of an animation that starts at [delay] and lasts [duration] seconds.
  double _p(double delay, double duration, [Curve curve = kPathEase]) =>
      curve.transform(((t - delay) / duration).clamp(0.0, 1.0));

  static Path _partial(Path path, double fraction) {
    final out = Path();
    if (fraction <= 0) return out;
    for (final m in path.computeMetrics()) {
      out.addPath(m.extractPath(0, m.length * fraction), Offset.zero);
    }
    return out;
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

    void stroke(Path path, Shader shader, double width, double p, double maxOpacity, {bool glow = false}) {
      if (p <= 0) return;
      final part = _partial(path, p);
      final paint = Paint()
        ..shader = shader
        ..style = PaintingStyle.stroke
        ..strokeWidth = width
        ..strokeCap = StrokeCap.round;
      canvas.saveLayer(null, Paint()..color = Color.fromRGBO(0, 0, 0, (maxOpacity * p).clamp(0.0, 1.0)));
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
    }

    stroke(_side1, side, 2, _p(0.1, 1.0), 0.7);
    stroke(_side2, side, 2, _p(0.2, 1.0), 0.7);
    stroke(_main, main, 3.2, _p(0.05, 1.1), 1, glow: true);

    // orbit rings around the logo (cx 180, cy 112)
    final r1 = _p(0.65, 0.95);
    if (r1 > 0) {
      _dashedCircle(
        canvas,
        const Offset(180, 112),
        74 * (0.85 + 0.15 * r1),
        Paint()
          ..color = Color.fromRGBO(44, 230, 206, 0.24 * 0.55 * r1)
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

    // nodes along the paths
    const nodes = [(98.0, 220.0, 0.3, 3.5), (198.0, 154.0, 0.6, 4.0), (76.0, 200.0, 0.42, 3.0), (282.0, 190.0, 0.48, 3.0)];
    for (final (x, y, delay, r) in nodes) {
      final p = _p(delay, 0.32);
      if (p <= 0) continue;
      canvas.drawCircle(Offset(x, y), r * p, Paint()..color = Color.fromRGBO(149, 255, 241, 0.9 * p));
    }
    canvas.restore();
  }

  /// strokeDasharray="4 6"
  void _dashedCircle(Canvas canvas, Offset c, double r, Paint paint) {
    final circumference = 2 * math.pi * r;
    const dash = 4.0, gap = 6.0;
    final count = (circumference / (dash + gap)).floor();
    final step = 2 * math.pi / count;
    final sweep = step * dash / (dash + gap);
    final rect = Rect.fromCircle(center: c, radius: r);
    for (int i = 0; i < count; i++) {
      canvas.drawArc(rect, -math.pi / 2 + i * step, sweep, false, paint);
    }
  }

  @override
  bool shouldRepaint(covariant _PathsPainter old) => old.t != t;
}
