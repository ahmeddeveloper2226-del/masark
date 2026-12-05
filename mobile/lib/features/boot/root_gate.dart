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
import '../../state/providers.dart';
import '../../widgets/brand_logo.dart';
import '../../widgets/common.dart';
import '../auth/login_screen.dart';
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

class _SignedIn extends ConsumerWidget {
  const _SignedIn();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return ref.watch(sessionProvider).when(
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
          data: (session) => session.onboardingCompleted ? const MainShell() : OnboardingScreen(session: session),
        );
  }
}

/// Loading screen in the opening page's colours, so start-up flows straight into it.
class _Splash extends StatelessWidget {
  const _Splash();

  @override
  Widget build(BuildContext context) {
    return const AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        backgroundColor: Color(0xFF073E47),
        body: DecoratedBox(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [Color(0xFF04242A), Color(0xFF073E47), Color(0xFF08384A)],
            ),
          ),
          child: Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                BrandLogo(size: BrandLogoSize.lg),
                SizedBox(height: Sp.s5),
                SizedBox(
                  width: 24,
                  height: 24,
                  child: CircularProgressIndicator(strokeWidth: 2.4, color: Color(0xFF2CE6CE)),
                ),
              ],
            ),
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
