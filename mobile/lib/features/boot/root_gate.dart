import 'dart:async';
import 'dart:io' show Platform;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/api/api_client.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/version.dart';
import '../../data/models/models.dart';
import '../../state/family_providers.dart';
import '../../state/providers.dart';
import '../../widgets/path_stage.dart';
import '../../widgets/common.dart';
import '../auth/auth_service.dart';
import '../auth/login_screen.dart';
import '../auth/opening_screen.dart' show OpeningGridPainter;
import '../family/family_screen.dart';
import '../onboarding/onboarding_screen.dart';
import '../shell/main_shell.dart';

final packageInfoProvider = FutureProvider<PackageInfo>((ref) => PackageInfo.fromPlatform());

/// Decides what the student sees: maintenance / update-required -> login -> onboarding -> the app.
class RootGate extends ConsumerWidget {
  const RootGate({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final config = ref.watch(remoteConfigProvider);
    final info = ref.watch(packageInfoProvider);
    if (config.isLoading || info.isLoading) return const _Splash();

    final cfg = config.valueOrNull ?? const RemoteConfig();
    if (cfg.maintenance) return _Maintenance(message: cfg.maintenanceMessage);

    final installed = info.valueOrNull?.version ?? '9999.0.0';
    final min = Platform.isIOS ? cfg.minIos : cfg.minAndroid;
    if (compareVersions(installed, min) < 0) {
      return _UpdateRequired(url: Platform.isIOS ? cfg.storeIos : cfg.storeAndroid);
    }

    return ref.watch(authStateProvider).when(
          loading: () => const _Splash(),
          error: (_, __) => const LoginScreen(),
          data: (user) => user == null ? const LoginScreen() : const _SignedIn(),
        );
  }
}

class _SignedIn extends ConsumerStatefulWidget {
  const _SignedIn();

  @override
  ConsumerState<_SignedIn> createState() => _SignedInState();
}

class _SignedInState extends ConsumerState<_SignedIn> {
  // Opening the app signed in: the splash plays the opening animation through once (logo + paths,
  // ~2 s from launch) before the app appears, even when everything loaded faster.
  bool _introShown = false;
  Timer? _wait;

  @override
  void initState() {
    super.initState();
    final left = PathStage.introSeconds + 0.35 - PathStage.appSeconds;
    if (left <= 0) {
      _introShown = true;
    } else {
      _wait = Timer(Duration(milliseconds: (left * 1000).round()), () {
        if (mounted) setState(() => _introShown = true);
      });
    }
  }

  @override
  void dispose() {
    _wait?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final session = ref.watch(sessionProvider);
    if (!_introShown && !session.hasError) return const _Splash();
    return session.when(
          loading: () => const _Splash(),
          error: (e, _) => Scaffold(
            body: SafeArea(
              child: Center(
                child: Padding(
                  padding: const EdgeInsets.all(Sp.s5),
                  child: StateCard(
                    icon: Icons.cloud_off_rounded,
                    title: s('boot.session_error'),
                    text: (e is ApiException && e.network) ? s('boot.server_unreachable') : s('common.error'),
                    actionLabel: s('common.retry'),
                    onAction: () => ref.invalidate(sessionProvider),
                  ),
                ),
              ),
            ),
          ),
          data: (session) => switch (session.role) {
            'teacher' => const _ViewerAccount(),
            'parent' => const FamilyShell(),
            _ when ref.watch(parentSideProvider) => ParentSetup(name: session.name ?? ''),
            _ => session.onboardingCompleted ? const MainShell() : OnboardingScreen(session: session),
          },
        );
  }
}

/// Start-up / loading screen: the opening page's background and its animation. Instead of a
/// spinner, the routes keep drawing towards the logo and coming back while the app loads. All
/// splashes share one clock, so moving between loading steps never restarts the animation.
class _Splash extends StatelessWidget {
  const _Splash();

  @override
  Widget build(BuildContext context) {
    return const AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        backgroundColor: Color(0xFF073E47),
        body: Stack(children: [
          Positioned.fill(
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
          Positioned.fill(child: Opacity(opacity: 0.06, child: CustomPaint(painter: OpeningGridPainter()))),
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  center: Alignment(0, -0.15),
                  radius: 0.9,
                  colors: [Color.fromRGBO(44, 230, 206, 0.14), Color.fromRGBO(44, 230, 206, 0)],
                ),
              ),
            ),
          ),
          Center(child: PathStage(loop: true, appClock: true, width: 330, height: 231)),
        ]),
      ),
    );
  }
}

/// A teacher signed in here: their place is the web dashboard.
class _ViewerAccount extends ConsumerWidget {
  const _ViewerAccount();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: Padding(
            padding: const EdgeInsets.all(Sp.s5),
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              StateCard(
                icon: Icons.supervisor_account_rounded,
                title: s('boot.viewer_title'),
                text: s('boot.viewer_text'),
                actionLabel: s('boot.viewer_open'),
                onAction: () =>
                    launchUrl(Uri.parse(ApiClient.fileUrl('/dashboard')), mode: LaunchMode.externalApplication),
              ),
              const SizedBox(height: Sp.s3),
              if (ref.watch(parentSideProvider))
                TextButton(
                    onPressed: () => ref.read(familyActionsProvider).switchSide(false), child: Text(s('fam.im_student'))),
              TextButton(onPressed: AuthService.signOut, child: Text(s('profile.logout'))),
            ]),
          ),
        ),
      ),
    );
  }
}

class _Maintenance extends ConsumerWidget {
  final String message;
  const _Maintenance({required this.message});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: Padding(
            padding: const EdgeInsets.all(Sp.s5),
            child: StateCard(
              icon: Icons.build_circle_outlined,
              title: s('boot.maintenance_title'),
              text: message.isNotEmpty ? message : s('boot.maintenance_text'),
              actionLabel: s('common.retry'),
              onAction: () => ref.invalidate(remoteConfigProvider),
            ),
          ),
        ),
      ),
    );
  }
}

class _UpdateRequired extends ConsumerWidget {
  final String url;
  const _UpdateRequired({required this.url});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: Padding(
            padding: const EdgeInsets.all(Sp.s5),
            child: StateCard(
              icon: Icons.system_update_rounded,
              title: s('boot.update_title'),
              text: s('boot.update_text'),
              actionLabel: url.isEmpty ? null : s('boot.update_button'),
              onAction: url.isEmpty ? null : () => launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication),
            ),
          ),
        ),
      ),
    );
  }
}
