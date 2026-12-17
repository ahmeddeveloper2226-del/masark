import 'package:flutter/material.dart';

/// The Masark logo tile (port of the design's BrandLogo.tsx): rounded tile with a teal gradient
/// behind the logo image, a soft teal glow, a thin white ring, and an optional one-time light sheen.
enum BrandLogoSize { sm, md, lg, xl }

class BrandLogo extends StatefulWidget {
  final BrandLogoSize size;
  final bool showSheen;
  const BrandLogo({super.key, this.size = BrandLogoSize.md, this.showSheen = false});

  static const String asset = 'assets/images/masark_logo.png';

  @override
  State<BrandLogo> createState() => _BrandLogoState();
}

class _BrandLogoState extends State<BrandLogo> with SingleTickerProviderStateMixin {
  // sheenSweep: 2.4s cubic-bezier(0.16, 1, 0.3, 1), delay 1.15s, once
  late final AnimationController _sheen;

  @override
  void initState() {
    super.initState();
    _sheen = AnimationController(vsync: this, duration: const Duration(milliseconds: 3550)); // made here: dispose() is too late for it
    if (widget.showSheen) _sheen.forward();
  }

  @override
  void dispose() {
    _sheen.dispose();
    super.dispose();
  }

  (double, double) get _dims => switch (widget.size) {
        BrandLogoSize.sm => (40, 12),
        BrandLogoSize.md => (56, 16),
        BrandLogoSize.lg => (96, 26),
        BrandLogoSize.xl => (128, 34),
      };

  @override
  Widget build(BuildContext context) {
    final (size, radius) = _dims;
    final br = BorderRadius.circular(radius);
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        borderRadius: br,
        boxShadow: const [
          // shadow-[0_18px_45px_-12px_rgba(44,230,206,0.45)]
          BoxShadow(color: Color.fromRGBO(44, 230, 206, 0.45), blurRadius: 45, spreadRadius: -12, offset: Offset(0, 18)),
        ],
      ),
      foregroundDecoration: BoxDecoration(
        borderRadius: br,
        border: Border.all(color: Colors.white.withValues(alpha: 0.30)), // ring-1 ring-white/30
      ),
      child: ClipRRect(
        borderRadius: br,
        child: Stack(fit: StackFit.expand, children: [
          const DecoratedBox(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [Color(0xFF5DF2DF), Color(0xFF13C8B5), Color(0xFF087F7A)],
              ),
            ),
          ),
          Transform.scale(
            scale: 1.06,
            child: Image.asset(
              BrandLogo.asset,
              fit: BoxFit.cover,
              filterQuality: FilterQuality.medium,
              errorBuilder: (_, __, ___) =>
                  Icon(Icons.school_rounded, size: size / 2, color: const Color(0xFF052328)),
            ),
          ),
          if (widget.showSheen)
            Positioned(
              top: 0,
              bottom: 0,
              left: 0,
              width: size / 2,
              child: AnimatedBuilder(
                animation: _sheen,
                builder: (_, __) {
                  // 1.15s of waiting, then a 2.4s sweep from -140% to 220% of half the tile width
                  const delay = 1150 / 3550;
                  final raw = ((_sheen.value - delay) / (1 - delay)).clamp(0.0, 1.0);
                  if (raw <= 0 || raw >= 1) return const SizedBox.shrink();
                  final t = const Cubic(0.16, 1, 0.3, 1).transform(raw);
                  final dx = (-1.4 + 3.6 * t) * size / 2;
                  return Transform(
                    transform: Matrix4.translationValues(dx, 0, 0)..multiply(Matrix4.skewX(-0.349)),
                    child: const DecoratedBox(
                      decoration: BoxDecoration(
                        gradient: LinearGradient(colors: [
                          Colors.transparent,
                          Color.fromRGBO(255, 255, 255, 0.45),
                          Colors.transparent,
                        ]),
                      ),
                    ),
                  );
                },
              ),
            ),
        ]),
      ),
    );
  }
}
