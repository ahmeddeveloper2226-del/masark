import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/models.dart';
import '../../widgets/pressable.dart';
import '../../widgets/subject_icon.dart';

/// The website's subject tile (components.css ".sj-tile"): a tall card in the subject's colour with
/// a floating glass badge, a % pill, a big tilted watermark icon, the name + "done of total", and a
/// white progress bar with an arrow. Tiles pop in one after another.
const _kToolBadge = {'biology': '3D', 'geography': 'MAP', 'math': 'fx'};

class SubjectTile extends StatelessWidget {
  final Subject subject;
  final S s;
  final int index;
  final VoidCallback onTap;
  const SubjectTile({super.key, required this.subject, required this.s, required this.index, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final color = Color(hexToArgb(subject.color));
    final pct = subject.total == 0 ? 0 : (100 * subject.completed / subject.total).round();
    final good = pct >= 50;
    final rtl = Directionality.of(context) == TextDirection.rtl;
    final badge = _kToolBadge[subject.slug];

    return _PopIn(
      index: index,
      child: PressableScale(
        onTap: onTap,
        child: Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(28),
            // linear-gradient(150deg, c 90% + white, c 74% + black)
            gradient: LinearGradient(
              begin: const Alignment(-0.5, -1),
              end: const Alignment(0.5, 1),
              colors: [Color.lerp(color, Colors.white, 0.10)!, Color.lerp(color, Colors.black, 0.26)!],
            ),
            boxShadow: [
              BoxShadow(color: color.withAlpha(150), blurRadius: 40, spreadRadius: -22, offset: const Offset(0, 22)),
            ],
          ),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(28),
            child: Stack(children: [
              // watermark: the subject's icon, big, tilted, faint, half out of the card
              PositionedDirectional(
                end: -30,
                bottom: -26,
                child: Transform.rotate(
                  angle: -14 * math.pi / 180,
                  child: SubjectIcon(subject.slug, size: 150, color: Colors.white.withAlpha(41), strokeWidth: 1.2),
                ),
              ),
              if (badge != null)
                PositionedDirectional(
                  end: 18,
                  top: 74,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 2),
                    decoration: BoxDecoration(
                      color: Colors.white.withAlpha(66),
                      borderRadius: BorderRadius.circular(Rd.pill),
                      border: Border.all(color: Colors.white.withAlpha(128)),
                    ),
                    child: Text(badge,
                        style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w800, letterSpacing: 0.7)),
                  ),
                ),
              Padding(
                padding: const EdgeInsets.all(18),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    _FloatingBadge(index: index, child: SubjectIcon(subject.slug, size: 28)),
                    const Spacer(),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                      decoration: BoxDecoration(
                        color: c.isDark ? const Color.fromRGBO(8, 22, 26, 0.85) : Colors.white,
                        borderRadius: BorderRadius.circular(Rd.pill),
                      ),
                      child: Text('$pct%',
                          style: T.small(context).copyWith(color: good ? c.good : c.bad, fontWeight: FontWeight.w800)),
                    ),
                  ]),
                  const Spacer(),
                  Text(subject.name,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: T.h3(context).copyWith(color: Colors.white, fontSize: 19, height: 1.2, fontWeight: FontWeight.w800)),
                  const SizedBox(height: 3),
                  Text(s('subj.tile_progress', {'done': '${subject.completed}', 'total': '${subject.total}'}),
                      style: T.small(context).copyWith(color: Colors.white.withAlpha(230), fontWeight: FontWeight.w700)),
                  const SizedBox(height: 12),
                  Row(children: [
                    Expanded(
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(9),
                        child: Container(
                          height: 8,
                          color: Colors.white.withAlpha(71),
                          alignment: AlignmentDirectional.centerStart,
                          // fills up after the tile has popped in, then glides when progress changes
                          child: TweenAnimationBuilder<double>(
                            tween: Tween(begin: 0, end: pct / 100),
                            duration: Duration(milliseconds: 1200 + 80 * index.clamp(0, 8)),
                            curve: const Interval(0.2, 1, curve: Motion.easeOut),
                            builder: (_, v, __) => FractionallySizedBox(
                              widthFactor: v.clamp(0.0, 1.0),
                              child: Container(
                                decoration:
                                    BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(9)),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Container(
                      width: 32,
                      height: 32,
                      decoration: BoxDecoration(color: Colors.white.withAlpha(61), shape: BoxShape.circle),
                      child: Icon(rtl ? Icons.chevron_left_rounded : Icons.chevron_right_rounded,
                          color: Colors.white, size: 22),
                    ),
                  ]),
                ]),
              ),
            ]),
          ),
        ),
      ),
    );
  }
}

/// The dashed "add a subject" tile at the end of the grid.
class AddSubjectTile extends StatelessWidget {
  final String label;
  final int index;
  final VoidCallback onTap;
  const AddSubjectTile({super.key, required this.label, required this.index, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return _PopIn(
      index: index,
      child: PressableScale(
        onTap: onTap,
        child: CustomPaint(
          foregroundPainter: _DashedBorder(color: c.brand400.withAlpha(153), radius: 28),
          child: Container(
            decoration: BoxDecoration(color: c.glass, borderRadius: BorderRadius.circular(28)),
            alignment: Alignment.center,
            padding: const EdgeInsets.all(18),
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                    gradient: c.gradientBrand, borderRadius: BorderRadius.circular(20), boxShadow: c.shadowBrand),
                child: const Icon(Icons.add_rounded, color: Colors.white, size: 32),
              ),
              const SizedBox(height: 12),
              Text(label,
                  textAlign: TextAlign.center,
                  style: T.body(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800, fontSize: 16)),
            ]),
          ),
        ),
      ),
    );
  }
}

/// The glass icon badge that gently floats up and down (each tile out of step with the others).
class _FloatingBadge extends StatefulWidget {
  final int index;
  final Widget child;
  const _FloatingBadge({required this.index, required this.child});

  @override
  State<_FloatingBadge> createState() => _FloatingBadgeState();
}

class _FloatingBadgeState extends State<_FloatingBadge> with SingleTickerProviderStateMixin {
  late final AnimationController _a = AnimationController(vsync: this, duration: const Duration(milliseconds: 4500))
    ..value = (widget.index * 0.7 / 4.5) % 1
    ..repeat();

  @override
  void dispose() {
    _a.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final badge = Container(
      width: 54,
      height: 54,
      decoration: BoxDecoration(
        color: Colors.white.withAlpha(56),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: Colors.white.withAlpha(102)),
      ),
      alignment: Alignment.center,
      child: widget.child,
    );
    return AnimatedBuilder(
      animation: _a,
      // float: translateY 0 -> -8px -> 0, eased
      builder: (_, child) => Transform.translate(
        offset: Offset(0, -8 * (0.5 - 0.5 * math.cos(2 * math.pi * _a.value))),
        child: child,
      ),
      child: RepaintBoundary(child: badge), // the badge is drawn once; only its position animates
    );
  }
}

/// Website "pop-in": each tile springs up from slightly smaller, 80 ms after the previous one.
class _PopIn extends StatefulWidget {
  final int index;
  final Widget child;
  const _PopIn({required this.index, required this.child});

  @override
  State<_PopIn> createState() => _PopInState();
}

class _PopInState extends State<_PopIn> with SingleTickerProviderStateMixin {
  late final AnimationController _a = AnimationController(vsync: this, duration: const Duration(milliseconds: 650));

  @override
  void initState() {
    super.initState();
    Future.delayed(Duration(milliseconds: 80 * widget.index.clamp(0, 8)), () {
      if (mounted) _a.forward();
    });
  }

  @override
  void dispose() {
    _a.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _a,
      builder: (_, child) {
        final fade = Curves.easeOut.transform(_a.value.clamp(0.0, 1.0));
        final grow = Motion.spring.transform(_a.value); // overshoots a little: only used for scale
        return Opacity(
          opacity: fade,
          child: Transform.translate(
            offset: Offset(0, 16 * (1 - fade)),
            child: Transform.scale(scale: 0.88 + 0.12 * grow, child: child),
          ),
        );
      },
      child: widget.child,
    );
  }
}

class _DashedBorder extends CustomPainter {
  final Color color;
  final double radius;
  const _DashedBorder({required this.color, required this.radius});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2;
    final path = Path()..addRRect(RRect.fromRectAndRadius(Offset.zero & size, Radius.circular(radius)).deflate(1));
    for (final m in path.computeMetrics()) {
      for (double d = 0; d < m.length; d += 13) {
        canvas.drawPath(m.extractPath(d, math.min(d + 7, m.length)), paint);
      }
    }
  }

  @override
  bool shouldRepaint(_DashedBorder old) => old.color != color || old.radius != radius;
}
