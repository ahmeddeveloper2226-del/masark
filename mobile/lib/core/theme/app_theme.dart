import 'package:flutter/cupertino.dart' show CupertinoPageTransitionsBuilder;
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import 'tokens.dart';

/// Cairo for everything (Arabic + Latin), like the website.
ThemeData buildTheme(Brightness brightness) {
  final c = brightness == Brightness.dark ? MasarkColors.dark : MasarkColors.light;
  final base = ThemeData(
    brightness: brightness,
    useMaterial3: true,
    colorScheme: ColorScheme.fromSeed(seedColor: c.brand500, brightness: brightness).copyWith(
      primary: c.accent,
      onPrimary: c.onAccent,
      surface: c.card,
      onSurface: c.ink900,
      error: c.bad,
    ),
    // the aurora background lives behind every screen, so scaffolds are transparent
    scaffoldBackgroundColor: Colors.transparent,
    canvasColor: c.card,
    dividerColor: c.border,
    splashFactory: NoSplash.splashFactory,
    highlightColor: Colors.transparent,
    // opening a page: the new one fades in and rises while the old one slides back a little
    pageTransitionsTheme: const PageTransitionsTheme(builders: {
      // transparent: by default this transition paints a solid surface colour while it runs, which
      // hid the aurora background (it "closed then opened") when entering / leaving a page
      TargetPlatform.android: FadeForwardsPageTransitionsBuilder(backgroundColor: Colors.transparent),
      TargetPlatform.iOS: CupertinoPageTransitionsBuilder(),
    }),
  );

  final text = GoogleFonts.cairoTextTheme(base.textTheme).apply(
    bodyColor: c.ink900,
    displayColor: c.ink900,
  );

  return base.copyWith(
    textTheme: text,
    primaryTextTheme: text,
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: c.isDark ? c.recessed : c.ink900,
      contentTextStyle: GoogleFonts.cairo(color: c.isDark ? c.ink900 : Colors.white, fontWeight: FontWeight.w600),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Rd.md)),
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: Colors.transparent,
      surfaceTintColor: Colors.transparent,
      modalBackgroundColor: Colors.transparent,
    ),
  );
}

/// Text styles that mirror the website's scale (display / h1 / h2 / h3 / body / small / tiny).
class T {
  static TextStyle display(BuildContext c) =>
      GoogleFonts.cairo(fontSize: 34, fontWeight: FontWeight.w800, height: 1.2, color: c.c.ink900);
  static TextStyle h1(BuildContext c) =>
      GoogleFonts.cairo(fontSize: 26, fontWeight: FontWeight.w800, height: 1.25, color: c.c.ink900);
  static TextStyle h2(BuildContext c) =>
      GoogleFonts.cairo(fontSize: 20, fontWeight: FontWeight.w800, height: 1.3, color: c.c.ink900);
  static TextStyle h3(BuildContext c) =>
      GoogleFonts.cairo(fontSize: 17, fontWeight: FontWeight.w700, height: 1.35, color: c.c.ink900);
  static TextStyle body(BuildContext c) =>
      GoogleFonts.cairo(fontSize: 15, fontWeight: FontWeight.w500, height: 1.55, color: c.c.ink900);
  static TextStyle muted(BuildContext c) =>
      GoogleFonts.cairo(fontSize: 14, fontWeight: FontWeight.w500, height: 1.5, color: c.c.ink500);
  static TextStyle small(BuildContext c) =>
      GoogleFonts.cairo(fontSize: 13, fontWeight: FontWeight.w600, height: 1.4, color: c.c.ink500);
  static TextStyle tiny(BuildContext c) =>
      GoogleFonts.cairo(fontSize: 11.5, fontWeight: FontWeight.w700, height: 1.3, color: c.c.ink500);
}
