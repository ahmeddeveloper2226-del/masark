
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../state/providers.dart';
import '../../widgets/brand_logo.dart';
import '../../widgets/path_stage.dart';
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
  int _replay = 0; // restarts the paths + logo stage

  bool get _reduceMotion => MediaQuery.maybeOf(context)?.disableAnimations ?? false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _play());
  }

  void _play() {
    if (!mounted) return;
    if (_reduceMotion) {
      _intro.value = 1;
      return;
    }
    _intro.forward(from: 0);
  }

  void _replayIntro() {
    setState(() => _replay++);
    _play();
  }

  @override
  void dispose() {
    _intro.dispose();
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
          const Positioned.fill(child: Opacity(opacity: 0.06, child: CustomPaint(painter: OpeningGridPainter()))),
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
    return Column(children: [
      Center(child: PathStage(key: ValueKey(_replay))),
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

/// The opening page's faint coordinate grid (also behind the start-up splash).
class OpeningGridPainter extends CustomPainter {
  const OpeningGridPainter();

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
