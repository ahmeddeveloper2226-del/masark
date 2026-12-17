import 'dart:io' show Platform;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../state/providers.dart';
import '../../widgets/brand_logo.dart';
import 'auth_service.dart';
import 'auth_style.dart';

enum AuthMode { login, signup, forgot }

enum _Strength { weak, fair, strong }

_Strength _strength(String p) {
  if (p.length < 6) return _Strength.weak;
  final mixed = RegExp('[A-Z]').hasMatch(p) && RegExp('[0-9]').hasMatch(p);
  if (p.length >= 10 || (p.length >= 8 && mixed)) return _Strength.strong;
  return _Strength.fair;
}

final _emailPattern = RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$');

/// Sign in / create account / forgot password (port of the design's AuthShell.tsx), on real
/// Firebase Auth. Signing in moves on by itself: the root gate sees the user.
class AuthScreen extends ConsumerStatefulWidget {
  final VoidCallback onBackToOpening;
  const AuthScreen({super.key, required this.onBackToOpening});

  @override
  ConsumerState<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends ConsumerState<AuthScreen> with TickerProviderStateMixin {
  AuthMode _mode = AuthMode.login;
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  bool _showPassword = false, _showConfirm = false, _busy = false;
  String? _socialBusy; // 'google' | 'apple'
  String? _resetSentTo;
  Map<String, String> _errors = {}; // name | email | password | confirm | form

  // the three drifting blue haze plumes (13s, 16s, 11s loops)
  late final AnimationController _haze1 = AnimationController(vsync: this, duration: const Duration(seconds: 13));
  late final AnimationController _haze2 = AnimationController(vsync: this, duration: const Duration(seconds: 16));
  late final AnimationController _haze3 = AnimationController(vsync: this, duration: const Duration(seconds: 11));

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted || (MediaQuery.maybeOf(context)?.disableAnimations ?? false)) return;
      _haze1.repeat();
      _haze2.repeat();
      _haze3.repeat();
    });
    _password.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    for (final c in [_name, _email, _password, _confirm]) {
      c.dispose();
    }
    _haze1.dispose();
    _haze2.dispose();
    _haze3.dispose();
    super.dispose();
  }

  void _switch(AuthMode m) {
    FocusScope.of(context).unfocus();
    setState(() {
      _mode = m;
      _errors = {};
      _resetSentTo = null;
      _showPassword = false;
      _showConfirm = false;
    });
  }

  void _clearError(String field) {
    if (_errors.containsKey(field)) setState(() => _errors = {..._errors}..remove(field));
  }

  // ---------------------------------------------------------------- actions
  Future<void> _run(Future<void> Function() action, {String? social}) async {
    final s = ref.read(stringsProvider);
    FocusScope.of(context).unfocus();
    setState(() {
      _busy = true;
      _socialBusy = social;
      _errors = {};
    });
    try {
      await action();
    } on AuthCancelled {
      // closed the Google / Apple sheet
    } catch (e) {
      if (mounted) setState(() => _errors = {'form': authErrorText(e, s)});
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          _socialBusy = null;
        });
      }
    }
  }

  String? _checkEmail(S s) {
    final t = _email.text.trim();
    if (t.isEmpty) return s('au.err.email_required');
    if (!_emailPattern.hasMatch(t)) return s('au.err.email_invalid');
    return null;
  }

  String? _checkPassword(S s) {
    if (_password.text.isEmpty) return s('au.err.password_required');
    if (_password.text.length < 6) return s('au.err.password_short');
    return null;
  }

  void _submitLogin() {
    final s = ref.read(stringsProvider);
    final e = <String, String>{
      if (_checkEmail(s) != null) 'email': _checkEmail(s)!,
      if (_checkPassword(s) != null) 'password': _checkPassword(s)!,
    };
    if (e.isNotEmpty) return setState(() => _errors = e);
    _run(() => AuthService.signInWithEmail(_email.text, _password.text));
  }

  void _submitSignup() {
    final s = ref.read(stringsProvider);
    final e = <String, String>{
      if (_name.text.trim().isEmpty) 'name': s('au.err.name'),
      if (_checkEmail(s) != null) 'email': _checkEmail(s)!,
      if (_checkPassword(s) != null) 'password': _checkPassword(s)!,
      if (_confirm.text != _password.text) 'confirm': s('au.err.confirm'),
    };
    if (e.isNotEmpty) return setState(() => _errors = e);
    _run(() => AuthService.registerWithEmail(_email.text, _password.text, fullName: _name.text));
  }

  void _submitForgot() {
    final s = ref.read(stringsProvider);
    final err = _checkEmail(s);
    if (err != null) return setState(() => _errors = {'email': err});
    final email = _email.text.trim();
    _run(() async {
      await AuthService.sendPasswordReset(email);
      if (mounted) setState(() => _resetSentTo = email);
    });
  }

  // ---------------------------------------------------------------- build
  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final rtl = s.isAr;

    final (title, subtitle) = switch (_mode) {
      AuthMode.login => (s('au.login_title'), s('au.login_sub')),
      AuthMode.signup => (s('au.signup_title'), s('au.signup_sub')),
      AuthMode.forgot => (s('au.forgot_title'), s('au.forgot_sub')),
    };

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light.copyWith(statusBarColor: Colors.transparent),
      child: Scaffold(
        backgroundColor: const Color(0xFF074D56),
        body: Stack(children: [
          // bg-gradient-to-b from-[#04343B] via-[#074D56] to-[#05363D]
          const Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [Color(0xFF04343B), Color(0xFF074D56), Color(0xFF05363D)],
                ),
              ),
            ),
          ),
          Positioned.fill(child: IgnorePointer(child: _haze())),
          SafeArea(
            child: SingleChildScrollView(
              padding: const EdgeInsets.only(bottom: 32),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                // top bar: back to the intro + language
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
                  child: Row(children: [
                    Flexible(
                      child: InkWell(
                        borderRadius: BorderRadius.circular(12),
                        onTap: widget.onBackToOpening,
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(minHeight: 40),
                          child: Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 10),
                            child: Row(mainAxisSize: MainAxisSize.min, children: [
                              Icon(rtl ? Icons.arrow_forward_rounded : Icons.arrow_back_rounded,
                                  size: 16, color: Colors.white.withValues(alpha: 0.9)),
                              const SizedBox(width: 6),
                              Flexible(
                                child: Text(s('au.back_intro'),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: authFont(s, size: 12, color: Colors.white.withValues(alpha: 0.9))),
                              ),
                            ]),
                          ),
                        ),
                      ),
                    ),
                    const Spacer(),
                    LangPill(
                      s: s,
                      iconColor: const Color(0xFF7DD3FC),
                      bgAlpha: 0.12,
                      borderAlpha: 0.20,
                      onTap: () => ref.read(localeProvider.notifier).set(s.isAr ? 'en' : 'ar'),
                    ),
                  ]),
                ),
                // brand + welcome
                Padding(
                  padding: const EdgeInsets.fromLTRB(20, 8, 20, 16),
                  child: Column(children: [
                    Stack(alignment: Alignment.center, clipBehavior: Clip.none, children: [
                      Container(
                        width: 72,
                        height: 72,
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(24),
                          boxShadow: const [BoxShadow(color: Color.fromRGBO(56, 189, 248, 0.30), blurRadius: 24)],
                        ),
                      ),
                      const BrandLogo(size: BrandLogoSize.md),
                    ]),
                    const SizedBox(height: 12),
                    AnimatedSwitcher(
                      duration: const Duration(milliseconds: 200),
                      child: Column(key: ValueKey(_mode), children: [
                        Text(title,
                            textAlign: TextAlign.center,
                            style: authFont(s, size: 24.8, weight: FontWeight.w700, height: 1.25, letterSpacing: -0.4)),
                        const SizedBox(height: 4),
                        ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 300),
                          child: Text(subtitle,
                              textAlign: TextAlign.center,
                              style: authFont(s, size: 12.5, height: 1.6, color: const Color(0xFFCDEEF7))),
                        ),
                      ]),
                    ),
                  ]),
                ),
                // the green card
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: Center(
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 460),
                      child: _card(s, rtl),
                    ),
                  ),
                ),
              ]),
            ),
          ),
        ]),
      ),
    );
  }

  // ---------------------------------------------------------------- haze
  Widget _haze() {
    return LayoutBuilder(builder: (context, box) {
      final w = box.maxWidth;
      return Stack(clipBehavior: Clip.hardEdge, children: [
        // primary sapphire plume, upper left: x [0,72,-18,0] y [0,34,12,0] scale [1,1.14,.95,1]
        Positioned(
          top: -80 - 64,
          left: -64 - 64,
          child: AnimatedBuilder(
            animation: _haze1,
            child: const _Plume(width: 320, height: 280, blur: 64, color: Color.fromRGBO(37, 99, 235, 0.48)),
            builder: (_, child) {
              final t = _haze1.value;
              return Transform.translate(
                offset: Offset(_kf(t, [0, 72, -18, 0]), _kf(t, [0, 34, 12, 0])),
                child: Transform.scale(scale: _kf(t, [1, 1.14, 0.95, 1]), child: child),
              );
            },
          ),
        ),
        // electric sky-blue plume, upper right: x [0,-82,20,0] y [0,44,-10,0] scale [1.05,.92,1.12,1.05]
        Positioned(
          top: -48 - 58,
          right: -80 - 58,
          child: AnimatedBuilder(
            animation: _haze2,
            child: const _Plume(width: 300, height: 250, blur: 58, color: Color.fromRGBO(56, 189, 248, 0.36)),
            builder: (_, child) {
              final t = _haze2.value;
              return Transform.translate(
                offset: Offset(_kf(t, [0, -82, 20, 0]), _kf(t, [0, 44, -10, 0])),
                child: Transform.scale(scale: _kf(t, [1.05, 0.92, 1.12, 1.05]), child: child),
              );
            },
          ),
        ),
        // royal-blue mist across the upper middle: x [-28,36,-28] y [0,-24,0] opacity [.65,.95,.65]
        Positioned(
          top: 112 - 68,
          left: w / 2 - (340 + 136) / 2,
          child: AnimatedBuilder(
            animation: _haze3,
            child: const _Plume(width: 340, height: 200, blur: 68, color: Color.fromRGBO(59, 130, 246, 0.32)),
            builder: (_, child) {
              final t = _haze3.value;
              return Transform.translate(
                offset: Offset(_kf(t, [-28, 36, -28]), _kf(t, [0, -24, 0])),
                child: Opacity(opacity: _kf(t, [0.65, 0.95, 0.65]).clamp(0.0, 1.0), child: child),
              );
            },
          ),
        ),
        // fine mist: from-[#1D4ED8]/10 via-transparent to-[#03262B]/65
        const Positioned.fill(
          child: DecoratedBox(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [Color.fromRGBO(29, 78, 216, 0.10), Color.fromRGBO(29, 78, 216, 0), Color.fromRGBO(3, 38, 43, 0.65)],
              ),
            ),
          ),
        ),
      ]);
    });
  }

  /// Keyframes evenly spread over 0..1, each step eased in-out (like motion's keyframes).
  static double _kf(double t, List<double> v) {
    final segs = v.length - 1;
    final x = (t * segs).clamp(0.0, segs.toDouble());
    final i = x.floor().clamp(0, segs - 1);
    final local = Curves.easeInOut.transform(x - i);
    return v[i] + (v[i + 1] - v[i]) * local;
  }

  // ---------------------------------------------------------------- card
  Widget _card(S s, bool rtl) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(28),
        gradient: const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            Color.fromRGBO(14, 110, 86, 0.92), // #0E6E56/92
            Color.fromRGBO(10, 87, 68, 0.95), // #0A5744/95
            Color.fromRGBO(6, 62, 48, 0.98), // #063E30/98
          ],
        ),
        border: Border.all(color: const Color.fromRGBO(74, 222, 128, 0.30)),
        boxShadow: const [
          BoxShadow(color: Color.fromRGBO(2, 18, 16, 0.75), blurRadius: 64, spreadRadius: -16, offset: Offset(0, 26)),
        ],
      ),
      foregroundDecoration: BoxDecoration(
        borderRadius: BorderRadius.circular(28),
        // inset 0 1px 0 rgba(255,255,255,0.22): a light top edge
        gradient: const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment(0, -0.985),
          colors: [Color.fromRGBO(255, 255, 255, 0.22), Color.fromRGBO(255, 255, 255, 0)],
        ),
      ),
      child: AnimatedSize(
        duration: const Duration(milliseconds: 220),
        curve: kOutEase,
        alignment: Alignment.topCenter,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (_mode != AuthMode.forgot) ...[_tabs(s), const SizedBox(height: 10), _side(s), const SizedBox(height: 20)],
          AnimatedSwitcher(
            duration: const Duration(milliseconds: 180),
            transitionBuilder: (child, a) => FadeTransition(
              opacity: a,
              child: SlideTransition(
                position: Tween(begin: const Offset(0, 0.03), end: Offset.zero).animate(a),
                child: child,
              ),
            ),
            child: KeyedSubtree(
              key: ValueKey('$_mode${_resetSentTo != null}'),
              child: switch (_mode) {
                AuthMode.login => _login(s, rtl),
                AuthMode.signup => _signup(s, rtl),
                AuthMode.forgot => _forgot(s, rtl),
              },
            ),
          ),
        ]),
      ),
    );
  }

  Widget _tabs(S s) {
    Widget tab(String label, AuthMode m) {
      final active = _mode == m;
      return Expanded(
        child: GestureDetector(
          onTap: _busy ? null : () => _switch(m),
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 180),
            constraints: const BoxConstraints(minHeight: 40),
            alignment: Alignment.center,
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(12),
              gradient: active ? const LinearGradient(colors: [Color(0xFF34D399), Color(0xFF2CE6CE)]) : null,
              boxShadow: active ? const [BoxShadow(color: Color.fromRGBO(0, 0, 0, 0.12), blurRadius: 2, offset: Offset(0, 1))] : null,
            ),
            child: Text(label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: authFont(s,
                    size: 12, weight: FontWeight.w600, color: active ? const Color(0xFF03261E) : const Color(0xFFB5EBDC))),
          ),
        ),
      );
    }

    return Container(
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(
        color: const Color.fromRGBO(4, 50, 39, 0.80),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color.fromRGBO(94, 234, 212, 0.20)),
      ),
      child: Row(children: [
        tab(s('au.signin'), AuthMode.login),
        const SizedBox(width: 6),
        tab(s('au.create'), AuthMode.signup),
      ]),
    );
  }

  /// Student or parent: the same sign-in opens a different side of the app.
  Widget _side(S s) {
    final parent = ref.watch(parentSideProvider);
    Widget option(String key, bool value) => Expanded(
          child: Semantics(
            button: true,
            selected: parent == value,
            child: InkWell(
              borderRadius: BorderRadius.circular(12),
              onTap: _busy ? null : () => ref.read(parentSideProvider.notifier).set(value),
              child: ConstrainedBox(
                constraints: const BoxConstraints(minHeight: 40),
                child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                  Icon(parent == value ? Icons.radio_button_checked_rounded : Icons.radio_button_off_rounded,
                      size: 16, color: parent == value ? const Color(0xFF2CE6CE) : const Color(0xFFA7DFCD)),
                  const SizedBox(width: 6),
                  Flexible(
                    child: Text(s(key),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: authFont(s,
                            size: 12.5, weight: FontWeight.w600, color: parent == value ? Colors.white : const Color(0xFFB5EBDC))),
                  ),
                ]),
              ),
            ),
          ),
        );
    return Row(children: [option('fam.im_student', false), const SizedBox(width: 6), option('fam.im_parent', true)]);
  }

  Widget _formError(S s) {
    final msg = _errors['form'];
    if (msg == null) return const SizedBox.shrink();
    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: const Color.fromRGBO(69, 10, 10, 0.60), // red-950/60
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: const Color.fromRGBO(248, 113, 113, 0.40)), // red-400/40
      ),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Padding(
          padding: EdgeInsets.only(top: 2),
          child: Icon(Icons.error_outline_rounded, size: 16, color: Color(0xFFFCA5A5)), // red-300
        ),
        const SizedBox(width: 8),
        Expanded(child: Text(msg, style: authFont(s, size: 12, height: 1.5, color: const Color(0xFFFEE2E2)))), // red-100
      ]),
    );
  }

  Widget _login(S s, bool rtl) {
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      _formError(s),
      _AuthField(
        s: s,
        label: s('au.email'),
        controller: _email,
        hint: s('au.email_ph'),
        icon: Icons.mail_outline_rounded,
        keyboard: TextInputType.emailAddress,
        autofill: const [AutofillHints.email],
        action: TextInputAction.next,
        error: _errors['email'],
        onChanged: () => _clearError('email'),
      ),
      const SizedBox(height: 16),
      _AuthField(
        s: s,
        label: s('au.password'),
        trailing: GestureDetector(
          onTap: _busy ? null : () => _switch(AuthMode.forgot),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 2),
            child: Text(s('au.forgot_link'),
                style: authFont(s, size: 12, color: const Color(0xFF6EE7B7))),
          ),
        ),
        controller: _password,
        hint: s('au.password_ph'),
        icon: Icons.lock_outline_rounded,
        obscure: !_showPassword,
        onToggleObscure: () => setState(() => _showPassword = !_showPassword),
        autofill: const [AutofillHints.password],
        action: TextInputAction.done,
        onSubmitted: _submitLogin,
        error: _errors['password'],
        onChanged: () => _clearError('password'),
      ),
      const SizedBox(height: 20),
      _PrimaryButton(
        s: s,
        label: s('au.signin'),
        busyLabel: s('au.signing_in'),
        busy: _busy && _socialBusy == null,
        enabled: !_busy,
        icon: rtl ? Icons.arrow_back_rounded : Icons.arrow_forward_rounded,
        onTap: _submitLogin,
      ),
      _social(s),
    ]);
  }

  Widget _signup(S s, bool rtl) {
    final strength = _strength(_password.text);
    Color seg(int i) {
      const weak = Color(0xFFFBBF24), fair = Color(0xFF2CE6CE), strong = Color(0xFF4ADE80);
      final off = Colors.white.withValues(alpha: 0.15);
      switch (strength) {
        case _Strength.weak:
          return i == 0 ? weak : off;
        case _Strength.fair:
          return i < 2 ? fair : off;
        case _Strength.strong:
          return strong;
      }
    }

    final strengthLabel = switch (strength) {
      _Strength.weak => s('au.strength_weak'),
      _Strength.fair => s('au.strength_fair'),
      _Strength.strong => s('au.strength_strong'),
    };

    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      _formError(s),
      _AuthField(
        s: s,
        label: s('au.name'),
        controller: _name,
        hint: s('au.name_ph'),
        icon: Icons.person_outline_rounded,
        ltr: false,
        keyboard: TextInputType.name,
        autofill: const [AutofillHints.name],
        action: TextInputAction.next,
        compact: true,
        error: _errors['name'],
        onChanged: () => _clearError('name'),
      ),
      const SizedBox(height: 14),
      _AuthField(
        s: s,
        label: s('au.email'),
        controller: _email,
        hint: s('au.email_ph'),
        icon: Icons.mail_outline_rounded,
        keyboard: TextInputType.emailAddress,
        autofill: const [AutofillHints.email],
        action: TextInputAction.next,
        compact: true,
        error: _errors['email'],
        onChanged: () => _clearError('email'),
      ),
      const SizedBox(height: 14),
      _AuthField(
        s: s,
        label: s('au.password'),
        controller: _password,
        hint: s('au.password_ph'),
        icon: Icons.lock_outline_rounded,
        obscure: !_showPassword,
        onToggleObscure: () => setState(() => _showPassword = !_showPassword),
        autofill: const [AutofillHints.newPassword],
        action: TextInputAction.next,
        compact: true,
        error: _errors['password'],
        onChanged: () => _clearError('password'),
        below: _password.text.isEmpty
            ? null
            : Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    for (int i = 0; i < 3; i++) ...[
                      if (i > 0) const SizedBox(width: 6),
                      Expanded(
                        child: AnimatedContainer(
                          duration: const Duration(milliseconds: 200),
                          height: 6,
                          decoration: BoxDecoration(color: seg(i), borderRadius: BorderRadius.circular(99)),
                        ),
                      ),
                    ],
                  ]),
                  const SizedBox(height: 4),
                  Text.rich(
                    TextSpan(children: [
                      TextSpan(text: '${s('au.strength')}: '),
                      TextSpan(text: strengthLabel, style: authFont(s, size: 11, weight: FontWeight.w600)),
                    ]),
                    style: authFont(s, size: 11, color: const Color(0xFFA7DFCD)),
                  ),
                ]),
              ),
      ),
      const SizedBox(height: 14),
      _AuthField(
        s: s,
        label: s('au.confirm'),
        controller: _confirm,
        hint: s('au.confirm_ph'),
        icon: Icons.lock_outline_rounded,
        obscure: !_showConfirm,
        onToggleObscure: () => setState(() => _showConfirm = !_showConfirm),
        autofill: const [AutofillHints.newPassword],
        action: TextInputAction.done,
        onSubmitted: _submitSignup,
        compact: true,
        error: _errors['confirm'],
        onChanged: () => _clearError('confirm'),
      ),
      const SizedBox(height: 16),
      _PrimaryButton(
        s: s,
        label: s('au.create'),
        busyLabel: s('au.creating'),
        busy: _busy && _socialBusy == null,
        enabled: !_busy,
        icon: rtl ? Icons.arrow_back_rounded : Icons.arrow_forward_rounded,
        onTap: _submitSignup,
      ),
      _social(s),
    ]);
  }

  Widget _forgot(S s, bool rtl) {
    final back = Align(
      alignment: AlignmentDirectional.centerStart,
      child: InkWell(
        borderRadius: BorderRadius.circular(8),
        onTap: _busy ? null : () => _switch(AuthMode.login),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 40),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 2),
            child: Row(mainAxisSize: MainAxisSize.min, children: [
              Icon(rtl ? Icons.arrow_forward_rounded : Icons.arrow_back_rounded, size: 16, color: const Color(0xFFA7DFCD)),
              const SizedBox(width: 6),
              Text(s('au.back_login'), style: authFont(s, size: 12, color: const Color(0xFFA7DFCD))),
            ]),
          ),
        ),
      ),
    );

    if (_resetSentTo != null) {
      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        back,
        const SizedBox(height: 12),
        Align(
          alignment: AlignmentDirectional.centerStart,
          child: Container(
            width: 48,
            height: 48,
            decoration: BoxDecoration(
              color: const Color.fromRGBO(52, 211, 153, 0.20),
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: const Color.fromRGBO(110, 231, 183, 0.30)),
            ),
            child: const Icon(Icons.check_circle_outline_rounded, color: Color(0xFF6EE7B7)),
          ),
        ),
        const SizedBox(height: 16),
        Text(s('au.reset_title'), style: authFont(s, size: 20, weight: FontWeight.w700)),
        const SizedBox(height: 16),
        Text.rich(
          TextSpan(children: [
            TextSpan(text: '${s('au.reset_body')} '),
            TextSpan(text: _resetSentTo, style: authFont(s, size: 14, weight: FontWeight.w600)),
          ]),
          style: authFont(s, size: 14, height: 1.6, color: const Color(0xFFBCEFE0)),
        ),
        const SizedBox(height: 16),
        _PrimaryButton(s: s, label: s('au.back_login'), enabled: true, onTap: () => _switch(AuthMode.login)),
      ]);
    }

    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      back,
      const SizedBox(height: 12),
      _formError(s),
      _AuthField(
        s: s,
        label: s('au.email'),
        controller: _email,
        hint: s('au.email_ph'),
        icon: Icons.mail_outline_rounded,
        keyboard: TextInputType.emailAddress,
        autofill: const [AutofillHints.email],
        action: TextInputAction.done,
        onSubmitted: _submitForgot,
        error: _errors['email'],
        onChanged: () => _clearError('email'),
      ),
      const SizedBox(height: 16),
      _PrimaryButton(
        s: s,
        label: s('au.send_reset'),
        busyLabel: s('au.sending'),
        busy: _busy,
        enabled: !_busy,
        onTap: _submitForgot,
      ),
    ]);
  }

  /// Google (and Apple on iPhone) under a thin divider, in the design's secondary-button style.
  Widget _social(S s) {
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: Container(
        padding: const EdgeInsets.only(top: 16),
        decoration: BoxDecoration(border: Border(top: BorderSide(color: Colors.white.withValues(alpha: 0.15)))),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(s('au.or'), textAlign: TextAlign.center, style: authFont(s, size: 11, color: const Color(0xFFA7DFCD))),
          const SizedBox(height: 10),
          _SecondaryButton(
            s: s,
            label: s('auth.google'),
            leading: const _GoogleMark(),
            busy: _socialBusy == 'google',
            enabled: !_busy,
            onTap: () => _run(AuthService.signInWithGoogle, social: 'google'),
          ),
          if (Platform.isIOS) ...[
            const SizedBox(height: 10),
            _SecondaryButton(
              s: s,
              label: s('auth.apple'),
              leading: const Icon(Icons.apple, size: 18, color: Colors.white),
              busy: _socialBusy == 'apple',
              enabled: !_busy,
              onTap: () => _run(AuthService.signInWithApple, social: 'apple'),
            ),
          ],
        ]),
      ),
    );
  }
}

// ==================================================================== pieces

/// A blurred colour plume (blur-[64px] etc.): an oval whose colour fades out radially.
class _Plume extends StatelessWidget {
  final double width, height, blur;
  final Color color;
  const _Plume({required this.width, required this.height, required this.blur, required this.color});

  @override
  Widget build(BuildContext context) {
    // the blur spreads the oval by about `blur` on every side
    return SizedBox(
      width: width + blur * 2,
      height: height + blur * 2,
      child: DecoratedBox(
        decoration: BoxDecoration(
          shape: BoxShape.rectangle,
          gradient: RadialGradient(
            colors: [color, color.withValues(alpha: color.a * 0.55), color.withValues(alpha: 0)],
            stops: const [0, 0.45, 1],
          ),
        ),
      ),
    );
  }
}

class _AuthField extends StatefulWidget {
  final S s;
  final String label;
  final Widget? trailing;
  final TextEditingController controller;
  final String hint;
  final IconData icon;
  final bool obscure;
  final VoidCallback? onToggleObscure;
  final TextInputType? keyboard;
  final Iterable<String>? autofill;
  final TextInputAction? action;
  final VoidCallback? onSubmitted;
  final VoidCallback? onChanged;
  final String? error;
  final bool ltr;
  final bool compact; // sign-up fields are a bit shorter (46 vs 48)
  final Widget? below;

  const _AuthField({
    required this.s,
    required this.label,
    required this.controller,
    required this.hint,
    required this.icon,
    this.trailing,
    this.obscure = false,
    this.onToggleObscure,
    this.keyboard,
    this.autofill,
    this.action,
    this.onSubmitted,
    this.onChanged,
    this.error,
    this.ltr = true,
    this.compact = false,
    this.below,
  });

  @override
  State<_AuthField> createState() => _AuthFieldState();
}

class _AuthFieldState extends State<_AuthField> {
  final _focus = FocusNode();

  @override
  void initState() {
    super.initState();
    _focus.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.s;
    final hasError = widget.error != null;
    final focused = _focus.hasFocus;
    final borderColor = hasError
        ? const Color.fromRGBO(248, 113, 113, 0.80)
        : (focused ? const Color(0xFF4ADE80) : const Color.fromRGBO(110, 231, 183, 0.25));
    final ringColor = hasError ? const Color.fromRGBO(248, 113, 113, 0.30) : const Color.fromRGBO(74, 222, 128, 0.25);

    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Padding(
        padding: const EdgeInsets.only(bottom: 6),
        child: Row(children: [
          Expanded(
            child: Text(widget.label,
                style: authFont(s, size: 12, weight: FontWeight.w600, color: const Color(0xFFD1FAE5))),
          ),
          if (widget.trailing != null) widget.trailing!,
        ]),
      ),
      AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(12),
          // focus:ring-2
          boxShadow: focused ? [BoxShadow(color: ringColor, spreadRadius: 2)] : null,
        ),
        child: TextField(
          controller: widget.controller,
          focusNode: _focus,
          obscureText: widget.obscure,
          keyboardType: widget.keyboard,
          autofillHints: widget.autofill,
          textInputAction: widget.action,
          autocorrect: false,
          enableSuggestions: !widget.obscure && !widget.ltr,
          textDirection: widget.ltr ? TextDirection.ltr : null,
          onChanged: (_) => widget.onChanged?.call(),
          onSubmitted: (_) => widget.onSubmitted?.call(),
          cursorColor: const Color(0xFF4ADE80),
          style: authFont(s, size: 14, color: Colors.white),
          decoration: InputDecoration(
            isDense: true,
            hintText: widget.hint,
            hintTextDirection: widget.ltr ? TextDirection.ltr : null,
            hintStyle: authFont(s, size: 14, color: const Color(0xFF78BFA9)),
            filled: true,
            fillColor: focused ? const Color(0xFF03251D) : const Color.fromRGBO(4, 47, 37, 0.80),
            constraints: BoxConstraints(minHeight: widget.compact ? 46 : 48),
            contentPadding: EdgeInsets.symmetric(horizontal: 16, vertical: widget.compact ? 13 : 14),
            prefixIcon: Icon(widget.icon, size: 16, color: const Color(0xFF6EE7B7)),
            prefixIconConstraints: const BoxConstraints(minWidth: 40, minHeight: 40),
            suffixIcon: widget.onToggleObscure == null
                ? null
                : IconButton(
                    tooltip: widget.obscure ? s('au.show_password') : s('au.hide_password'),
                    onPressed: widget.onToggleObscure,
                    icon: Icon(widget.obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined,
                        size: 16, color: const Color(0xFF8CE6C6)),
                  ),
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide(color: borderColor)),
            enabledBorder:
                OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide(color: borderColor)),
            focusedBorder:
                OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide(color: borderColor)),
          ),
        ),
      ),
      if (widget.below != null) widget.below!,
      if (hasError)
        Padding(
          padding: EdgeInsets.only(top: widget.compact ? 4 : 6),
          child: Text(widget.error!, style: authFont(s, size: 12, color: const Color(0xFFFECACA))), // red-200
        ),
    ]);
  }
}

class _PrimaryButton extends StatefulWidget {
  final S s;
  final String label;
  final String? busyLabel;
  final bool busy, enabled;
  final IconData? icon;
  final VoidCallback onTap;
  const _PrimaryButton({
    required this.s,
    required this.label,
    required this.enabled,
    required this.onTap,
    this.busyLabel,
    this.busy = false,
    this.icon,
  });

  @override
  State<_PrimaryButton> createState() => _PrimaryButtonState();
}

class _PrimaryButtonState extends State<_PrimaryButton> {
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    const ink = Color(0xFF03261E);
    final s = widget.s;
    return GestureDetector(
      onTapDown: widget.enabled ? (_) => setState(() => _down = true) : null,
      onTapCancel: () => setState(() => _down = false),
      onTapUp: (_) => setState(() => _down = false),
      onTap: widget.enabled ? widget.onTap : null,
      child: AnimatedScale(
        scale: _down ? 0.98 : 1,
        duration: const Duration(milliseconds: 120),
        child: Opacity(
          opacity: widget.enabled || widget.busy ? (widget.busy ? 0.7 : 1) : 0.7,
          child: Container(
            constraints: const BoxConstraints(minHeight: 48),
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(16),
              gradient: LinearGradient(
                colors: _down
                    ? const [Color(0xFF4ADE80), Color(0xFF49F2DC)]
                    : const [Color(0xFF34D399), Color(0xFF2CE6CE)],
              ),
              boxShadow: const [
                BoxShadow(color: Color.fromRGBO(52, 211, 153, 0.5), blurRadius: 30, spreadRadius: -8, offset: Offset(0, 14)),
              ],
            ),
            child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
              if (widget.busy) ...[
                const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: ink)),
                const SizedBox(width: 8),
                Flexible(
                  child: Text(widget.busyLabel ?? widget.label,
                      maxLines: 1, overflow: TextOverflow.ellipsis, style: authFont(s, size: 14, weight: FontWeight.w700, color: ink)),
                ),
              ] else ...[
                Flexible(
                  child: Text(widget.label,
                      maxLines: 1, overflow: TextOverflow.ellipsis, style: authFont(s, size: 14, weight: FontWeight.w700, color: ink)),
                ),
                if (widget.icon != null) ...[const SizedBox(width: 8), Icon(widget.icon, size: 16, color: ink)],
              ],
            ]),
          ),
        ),
      ),
    );
  }
}

/// The design's outlined secondary button (bg white/10, border emerald/25).
class _SecondaryButton extends StatelessWidget {
  final S s;
  final String label;
  final Widget leading;
  final bool busy, enabled;
  final VoidCallback onTap;
  const _SecondaryButton({
    required this.s,
    required this.label,
    required this.leading,
    required this.busy,
    required this.enabled,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Opacity(
      opacity: enabled || busy ? 1 : 0.6,
      child: Material(
        color: Colors.white.withValues(alpha: 0.10),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: const BorderSide(color: Color.fromRGBO(110, 231, 183, 0.25)),
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(12),
          onTap: enabled ? onTap : null,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 44),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                busy
                    ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Color(0xFF4ADE80)))
                    : leading,
                const SizedBox(width: 10),
                Flexible(
                  child: Text(label,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: authFont(s, size: 13, weight: FontWeight.w600, color: const Color(0xFFE2FCEF))),
                ),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

/// A small Google "G" mark in a white circle.
class _GoogleMark extends StatelessWidget {
  const _GoogleMark();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 20,
      height: 20,
      decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
      alignment: Alignment.center,
      child: const Text('G',
          style: TextStyle(fontSize: 13, height: 1, fontWeight: FontWeight.w800, color: Color(0xFF4285F4))),
    );
  }
}
