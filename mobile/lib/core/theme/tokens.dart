import 'package:flutter/material.dart';

/// Design tokens ported 1:1 from the website (tokens.css): turquoise brand, deep ink-teal text,
/// warm off-white surfaces, aurora + glass layer. Green/red are for progress status ONLY.
class MasarkColors {
  final bool isDark;
  final Color brand50, brand300, brand400, brand500, brand600, brand700;
  final Color ink900, ink700, ink500, ink300;
  final Color bg, card, recessed, border;
  final Color good, goodBg, bad, badBg;
  final Color accent, accentStrong, onAccent;
  final Color glass, glassBorder;
  final Color aurora1, aurora2, aurora3;

  const MasarkColors({
    required this.isDark,
    required this.brand50,
    required this.brand300,
    required this.brand400,
    required this.brand500,
    required this.brand600,
    required this.brand700,
    required this.ink900,
    required this.ink700,
    required this.ink500,
    required this.ink300,
    required this.bg,
    required this.card,
    required this.recessed,
    required this.border,
    required this.good,
    required this.goodBg,
    required this.bad,
    required this.badBg,
    required this.accent,
    required this.accentStrong,
    required this.onAccent,
    required this.glass,
    required this.glassBorder,
    required this.aurora1,
    required this.aurora2,
    required this.aurora3,
  });

  static const light = MasarkColors(
    isDark: false,
    brand50: Color(0xFFEFFEFB),
    brand300: Color(0xFF6FE9D6),
    brand400: Color(0xFF34D3BE),
    brand500: Color(0xFF14B8A2),
    brand600: Color(0xFF0D9488),
    brand700: Color(0xFF0B7A73),
    ink900: Color(0xFF0B2027),
    ink700: Color(0xFF23434A),
    ink500: Color(0xFF547479),
    ink300: Color(0xFF93AEB1),
    bg: Color(0xFFFBFEFD),
    card: Color(0xFFFFFFFF),
    recessed: Color(0xFFF1FBF8),
    border: Color(0xFFDCEFEA),
    good: Color(0xFF12A96B),
    goodBg: Color(0xFFE5F8EE),
    bad: Color(0xFFE5484D),
    badBg: Color(0xFFFDECEC),
    accent: Color(0xFF14B8A2),
    accentStrong: Color(0xFF0B7A73),
    onAccent: Color(0xFFFFFFFF),
    glass: Color.fromRGBO(255, 255, 255, 0.64),
    glassBorder: Color.fromRGBO(255, 255, 255, 0.75),
    aurora1: Color(0xFF7CF2DE),
    aurora2: Color(0xFFC4B5FF),
    aurora3: Color(0xFFFFC9E0),
  );

  static const dark = MasarkColors(
    isDark: true,
    brand50: Color(0xFF123030),
    brand300: Color(0xFF6FE9D6),
    brand400: Color(0xFF34D3BE),
    brand500: Color(0xFF14B8A2),
    brand600: Color(0xFF0D9488),
    brand700: Color(0xFF0B7A73),
    ink900: Color(0xFFEAF6F4),
    ink700: Color(0xFFC3DAD7),
    ink500: Color(0xFF8FADA9),
    ink300: Color(0xFF547479),
    bg: Color(0xFF08161A),
    card: Color(0xFF0E2226),
    recessed: Color(0xFF123030),
    border: Color(0xFF1B3C3C),
    good: Color(0xFF35D089),
    goodBg: Color(0xFF10301F),
    bad: Color(0xFFFF6B6F),
    badBg: Color(0xFF3A1416),
    accent: Color(0xFF34D3BE),
    accentStrong: Color(0xFF6FE9D6),
    onAccent: Color(0xFF04201E),
    glass: Color.fromRGBO(14, 34, 38, 0.62),
    glassBorder: Color.fromRGBO(255, 255, 255, 0.09),
    aurora1: Color(0xFF0D6B62),
    aurora2: Color(0xFF3B2E7A),
    aurora3: Color(0xFF5A2447),
  );

  /// --gradient-brand: brand-400 -> brand-700 at 135deg
  LinearGradient get gradientBrand => LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [brand400, brand700],
      );

  /// --shadow-md (aurora v2): 0 18px 40px -18px
  List<BoxShadow> get shadowMd => [
        BoxShadow(
          color: isDark ? const Color.fromRGBO(0, 0, 0, 0.55) : const Color.fromRGBO(13, 148, 136, 0.38),
          blurRadius: 40,
          spreadRadius: -18,
          offset: const Offset(0, 18),
        ),
      ];

  /// --shadow-brand: 0 12px 28px -10px
  List<BoxShadow> get shadowBrand => const [
        BoxShadow(
          color: Color.fromRGBO(20, 184, 162, 0.45),
          blurRadius: 28,
          spreadRadius: -10,
          offset: Offset(0, 12),
        ),
      ];
}

class Sp {
  static const double s1 = 4, s2 = 8, s3 = 12, s4 = 16, s5 = 24, s6 = 32, s7 = 48, s8 = 64;
}

class Rd {
  static const double sm = 10, md = 20, lg = 28, pill = 999;
}

/// Brand easing from the website: --ease-out and the springy overshoot.
class Motion {
  static const Curve easeOut = Cubic(0.16, 1, 0.3, 1);
  static const Curve spring = Cubic(0.34, 1.56, 0.64, 1);
  static const Duration fast = Duration(milliseconds: 160);
  static const Duration base = Duration(milliseconds: 280);
  static const Duration slow = Duration(milliseconds: 620);
}

extension MasarkContext on BuildContext {
  /// The colour tokens for the current light/dark theme.
  MasarkColors get c => Theme.of(this).brightness == Brightness.dark ? MasarkColors.dark : MasarkColors.light;
}
