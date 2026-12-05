import 'package:flutter/material.dart';

import 'auth_screen.dart';
import 'auth_style.dart';
import 'opening_screen.dart';

/// What a signed-out student sees: the opening page, then sign in / create account.
/// (Like the design: opening fades out with a tiny scale-down; the sign-in page fades up 12px.)
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  bool _opening = true;

  @override
  Widget build(BuildContext context) {
    return PopScope(
      // Android back on the sign-in page returns to the opening page first
      canPop: _opening,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop && !_opening) setState(() => _opening = true);
      },
      child: AnimatedSwitcher(
        duration: const Duration(milliseconds: 260),
        switchInCurve: kOutEase,
        switchOutCurve: kOutEase,
        transitionBuilder: (child, anim) {
          final isAuth = child.key == const ValueKey('auth');
          return FadeTransition(
            opacity: anim,
            child: isAuth
                ? SlideTransition(
                    position: Tween(begin: const Offset(0, 0.015), end: Offset.zero).animate(anim),
                    child: child,
                  )
                : ScaleTransition(scale: Tween(begin: 0.985, end: 1.0).animate(anim), child: child),
          );
        },
        child: _opening
            ? OpeningScreen(key: const ValueKey('opening'), onContinue: () => setState(() => _opening = false))
            : AuthScreen(key: const ValueKey('auth'), onBackToOpening: () => setState(() => _opening = true)),
      ),
    );
  }
}
