import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../../core/l10n/strings.dart';

/// Shared look of the opening + sign-in screens (ported from the design's Tailwind classes).
/// Fonts like the design: Plus Jakarta Sans in English, Cairo in Arabic.
TextStyle authFont(
  S s, {
  double size = 14,
  FontWeight weight = FontWeight.w500,
  Color color = Colors.white,
  double? height,
  double? letterSpacing,
}) {
  return s.isAr
      ? GoogleFonts.cairo(fontSize: size, fontWeight: weight, color: color, height: height, letterSpacing: letterSpacing)
      : GoogleFonts.plusJakartaSans(
          fontSize: size, fontWeight: weight, color: color, height: height, letterSpacing: letterSpacing);
}

/// The design's ease curves.
const Cubic kPathEase = Cubic(0.22, 1, 0.36, 1); // [0.22, 1, 0.36, 1]
const Cubic kOutEase = Cubic(0.16, 1, 0.3, 1); // [0.16, 1, 0.3, 1]

/// "العربية / English" pill with a globe icon (both screens' top bars).
class LangPill extends StatelessWidget {
  final S s;
  final VoidCallback onTap;
  final Color iconColor;
  final double bgAlpha;
  final double borderAlpha;
  const LangPill({
    super.key,
    required this.s,
    required this.onTap,
    this.iconColor = const Color(0xFF2CE6CE),
    this.bgAlpha = 0.10,
    this.borderAlpha = 0.15,
  });

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.white.withValues(alpha: bgAlpha),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: Colors.white.withValues(alpha: borderAlpha)),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 40),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 6),
            child: Row(mainAxisSize: MainAxisSize.min, children: [
              Icon(Icons.language_rounded, size: 14, color: iconColor),
              const SizedBox(width: 6),
              // the label is always the OTHER language, like the design
              Text(s.isAr ? 'English' : 'العربية',
                  style: s.isAr
                      ? GoogleFonts.plusJakartaSans(fontSize: 12, fontWeight: FontWeight.w500, color: Colors.white)
                      : GoogleFonts.cairo(fontSize: 12, fontWeight: FontWeight.w600, color: Colors.white)),
            ]),
          ),
        ),
      ),
    );
  }
}

/// A 0..1 value of [parent] that runs between [start] and [end] seconds of a [total]-second timeline.
Animation<double> timeline(Animation<double> parent, double start, double end, double total, {Curve curve = kPathEase}) {
  return CurvedAnimation(
    parent: parent,
    curve: Interval((start / total).clamp(0.0, 1.0), (end / total).clamp(0.0, 1.0), curve: curve),
  );
}
