import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api/api_client.dart';
import '../../core/notifications/push_service.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../state/family_providers.dart';
import '../../state/providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../auth/auth_service.dart';

/// The parent's settings: which alerts ring, language, the student side, sign out, delete.
class FamilySettingsScreen extends ConsumerStatefulWidget {
  const FamilySettingsScreen({super.key});

  @override
  ConsumerState<FamilySettingsScreen> createState() => _FamilySettingsScreenState();
}

class _FamilySettingsScreenState extends ConsumerState<FamilySettingsScreen> with WidgetsBindingObserver {
  final Map<String, bool> _changed = {};
  bool _busy = false, _allowed = true;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _check();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _check(); // back from the phone's own settings
  }

  Future<void> _check() async {
    final ok = await PushService.enabled();
    if (ok && !PushService.registered) PushService.registerNow(ref.read(apiProvider)).ignore();
    if (mounted && ok != _allowed) setState(() => _allowed = ok);
  }

  void _say(String key) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(ref.read(stringsProvider)(key))));
  }

  Future<void> _flip(String kind, bool on) async {
    setState(() => _changed[kind] = on);
    try {
      await ref.read(familyActionsProvider).setAlert(kind, on);
      ref.invalidate(familyProvider);
    } catch (_) {
      if (mounted) setState(() => _changed[kind] = !on);
      _say('common.error');
    }
  }

  Future<void> _language(String lang) async {
    await ref.read(localeProvider.notifier).set(lang);
    try {
      await ref.read(familyActionsProvider).setLanguage(lang);
    } catch (_) {
      // the phone keeps the choice
    }
  }

  /// These pages close by themselves: what is under them is replaced.
  Future<void> _leave(Future<void> Function() how) async {
    setState(() => _busy = true);
    final nav = Navigator.of(context);
    try {
      await how();
      nav.popUntil((r) => r.isFirst);
    } catch (_) {
      _say('common.error');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _signOut() async {
    await PushService.stop(ref.read(apiProvider));
    await AuthService.signOut();
  }

  Future<void> _delete() async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('profile.delete_title')),
        content: Text(s('fam.delete_text')),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('common.delete'))),
        ],
      ),
    );
    if (ok != true) return;
    await _leave(() async {
      await ref.read(actionsProvider).deleteAccount();
      await _signOut();
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final lang = ref.watch(localeProvider);
    final saved = ref.watch(familyProvider).valueOrNull?.settings ?? const <String, bool>{};
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6), children: [
          Row(children: [
            IconButton(
                tooltip: s('common.back'),
                icon: Icon(Icons.arrow_back_rounded, color: c.ink900),
                onPressed: () => Navigator.of(context).pop()),
            Expanded(child: Text(s('fam.settings'), style: T.h1(context))),
          ]),
          SectionTitle(s('fam.alerts')),
          GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              if (!_allowed) ...[
                Text(s('fam.blocked'), style: T.small(context).copyWith(color: c.bad)),
                const SizedBox(height: Sp.s2),
                BrandButton(
                    label: s('profile.notif_open_settings'), icon: Icons.settings_rounded, small: true, onPressed: PushService.openSettings),
                const SizedBox(height: Sp.s3),
              ],
              for (final k in const ['missed', 'changes', 'reports'])
                Row(children: [
                  Expanded(child: Text(s('fam.al_$k'), style: T.body(context))),
                  Switch(value: _changed[k] ?? saved[k] ?? true, onChanged: (v) => _flip(k, v)),
                ]),
              const SizedBox(height: Sp.s2),
              Text(s('fam.alerts_note'), style: T.small(context)),
            ]),
          ),
          SectionTitle(s('profile.language')),
          Wrap(spacing: 8, children: [
            MasarkChip(label: 'العربية', selected: lang == 'ar', onTap: () => _language('ar')),
            MasarkChip(label: 'English', selected: lang == 'en', onTap: () => _language('en')),
          ]),
          const SizedBox(height: Sp.s6),
          BrandButton(
              label: s('fam.open_web'),
              icon: Icons.open_in_new_rounded,
              kind: BrandButtonKind.outline,
              onPressed: () => launchUrl(Uri.parse(ApiClient.fileUrl('/dashboard')), mode: LaunchMode.externalApplication)),
          const SizedBox(height: Sp.s3),
          BrandButton(
              label: s('fam.im_student'),
              icon: Icons.school_outlined,
              kind: BrandButtonKind.outline,
              onPressed: _busy ? null : () => _leave(() => ref.read(familyActionsProvider).switchSide(false))),
          const SizedBox(height: Sp.s3),
          BrandButton(
              label: s('profile.logout'),
              icon: Icons.logout_rounded,
              kind: BrandButtonKind.outline,
              onPressed: _busy ? null : () => _leave(_signOut)),
          const SizedBox(height: Sp.s3),
          BrandButton(
              label: s('profile.delete'),
              icon: Icons.delete_forever_rounded,
              kind: BrandButtonKind.danger,
              onPressed: _busy ? null : _delete),
        ]),
      ),
    );
  }
}
