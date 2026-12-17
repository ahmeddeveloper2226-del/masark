import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api/api_client.dart';
import '../../core/notifications/push_service.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/models.dart';
import '../../data/models/study_help.dart' show kExplainNames;
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/sheet.dart';
import '../../widgets/weekday_picker.dart';
import '../academic/academic_screen.dart';
import '../academic/access_screen.dart';
import '../auth/auth_service.dart';

class ProfileScreen extends ConsumerStatefulWidget {
  const ProfileScreen({super.key});

  @override
  ConsumerState<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends ConsumerState<ProfileScreen> with WidgetsBindingObserver {
  bool _busy = false;
  bool _osAllowed = true; // can this phone show our notifications?

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _checkOs();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  // back from the system settings: re-check, and register this phone if it was just allowed
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _checkOs();
  }

  Future<void> _checkOs() async {
    final ok = await PushService.enabled();
    if (ok && !PushService.registered) await PushService.registerNow(ref.read(apiProvider));
    if (mounted && ok != _osAllowed) setState(() => _osAllowed = ok);
  }

  void _toast(String text) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _setLanguage(String lang) async {
    await ref.read(localeProvider.notifier).set(lang);
    try {
      await ref.read(actionsProvider).updateProfile({'language': lang});
    } catch (_) {
      // the phone keeps the choice; the account is updated next time
    }
  }

  Future<void> _setExplain(String style) async {
    final s = ref.read(stringsProvider);
    try {
      await ref.read(actionsProvider).updateProfile({'explain_lang': style});
      _toast(s('profile.saved'));
    } catch (_) {
      _toast(s('common.error'));
    }
  }

  Future<void> _pickTime(Profile p) async {
    final s = ref.read(stringsProvider);
    final parts = p.reminderTime.split(':');
    final initial = TimeOfDay(hour: int.tryParse(parts.first) ?? 18, minute: int.tryParse(parts.last) ?? 0);
    final picked = await showTimePicker(context: context, initialTime: initial);
    if (picked == null) return;
    final hhmm = '${picked.hour.toString().padLeft(2, '0')}:${picked.minute.toString().padLeft(2, '0')}';
    try {
      await ref.read(actionsProvider).updateProfile({'reminder_time': hhmm});
      _toast(s('profile.saved'));
    } catch (_) {
      _toast(s('common.error'));
    }
  }

  Future<void> _pickMorning(Profile p) async {
    final s = ref.read(stringsProvider);
    final parts = (p.planMorningTime ?? '07:30').split(':');
    final picked = await showTimePicker(
      context: context,
      initialTime: TimeOfDay(hour: int.tryParse(parts.first) ?? 7, minute: int.tryParse(parts.last) ?? 30),
    );
    if (picked == null) return;
    final hhmm = '${picked.hour.toString().padLeft(2, '0')}:${picked.minute.toString().padLeft(2, '0')}';
    try {
      await ref.read(actionsProvider).updateProfile({'plan_morning_time': hhmm});
      _toast(s('profile.saved'));
    } catch (_) {
      _toast(s('common.error'));
    }
  }

  Future<void> _morningOff() async {
    final s = ref.read(stringsProvider);
    try {
      await ref.read(actionsProvider).updateProfile({'plan_morning_time': null});
    } catch (_) {
      _toast(s('common.error'));
    }
  }

  Future<void> _editStudyTime(Profile p) async {
    final s = ref.read(stringsProvider);
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => _StudyTimeSheet(profile: p),
    );
    if (saved == true) _toast(s('profile.saved'));
  }

  Future<void> _toggleNotifications(bool v) async {
    final s = ref.read(stringsProvider);
    try {
      await ref.read(actionsProvider).updateProfile({'notifications_enabled': v});
    } catch (_) {
      _toast(s('common.error'));
    }
  }

  Future<void> _test() async {
    final s = ref.read(stringsProvider);
    setState(() => _busy = true);
    try {
      if (!await PushService.enabled()) {
        if (mounted) setState(() => _osAllowed = false);
        _toast(s('profile.notif_blocked'));
        return;
      }
      // this phone may never have been registered (e.g. permission given later): do it now
      if (!PushService.registered && !await PushService.registerNow(ref.read(apiProvider), quick: true)
              .timeout(const Duration(seconds: 25), onTimeout: () => false)) {
        _toast(s('profile.test_no_token'));
        return;
      }
      final r = await ref.read(actionsProvider).testNotification();
      final delivered = (r['delivered'] as num?)?.toInt() ?? 0;
      _toast(delivered > 0 ? s('profile.test_sent') : s('profile.test_none'));
    } catch (_) {
      _toast(s('common.error'));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _logout() async {
    await PushService.stop(ref.read(apiProvider));
    await AuthService.signOut();
    // the root gate shows the login screen as soon as Firebase reports no user
  }

  Future<void> _deleteAccount() async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('profile.delete_title')),
        content: Text(s('profile.delete_text')),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('common.delete'))),
        ],
      ),
    );
    if (ok != true) return;
    setState(() => _busy = true);
    try {
      await ref.read(actionsProvider).deleteAccount();
      await PushService.stop(ref.read(apiProvider));
      await AuthService.signOut();
    } on ApiException {
      _toast(s('profile.delete_failed'));
    } catch (_) {
      _toast(s('profile.delete_failed'));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final lang = ref.watch(localeProvider);
    final mode = ref.watch(themeModeProvider);
    final profile = ref.watch(profileProvider).valueOrNull;
    final name = (profile?.fullName ?? '').isEmpty ? s('app.name') : profile!.fullName;

    return SafeArea(
      bottom: false,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s4, Sp.s4, 120),
        children: [
          Text(s('profile.title'), style: T.h1(context)),
          const SizedBox(height: Sp.s4),
          GlassCard(
            child: Row(children: [
              Container(
                width: 56,
                height: 56,
                alignment: Alignment.center,
                decoration: BoxDecoration(gradient: c.gradientBrand, shape: BoxShape.circle),
                child: Text(name.isEmpty ? '?' : name.substring(0, 1).toUpperCase(),
                    style: T.h2(context).copyWith(color: Colors.white)),
              ),
              const SizedBox(width: Sp.s4),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(name, style: T.h3(context)),
                  if ((profile?.email ?? '').isNotEmpty) Text(profile!.email!, style: T.small(context)),
                ]),
              ),
            ]),
          ),
          SectionTitle(s('aca.section')),
          _LinkCard(
            icon: Icons.insights_rounded,
            title: s('aca.title'),
            text: s('aca.sub'),
            onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const AcademicScreen())),
          ),
          const SizedBox(height: Sp.s3),
          _LinkCard(
            icon: Icons.admin_panel_settings_outlined,
            title: s('acc.title'),
            text: s('acc.card'),
            onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const AccessScreen())),
          ),
          SectionTitle(s('profile.language')),
          Wrap(spacing: 8, runSpacing: 8, children: [
            MasarkChip(label: 'العربية', selected: lang == 'ar', onTap: () => _setLanguage('ar')),
            MasarkChip(label: 'English', selected: lang == 'en', onTap: () => _setLanguage('en')),
          ]),
          SectionTitle(s('style.title')),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final e in kExplainNames.entries)
              MasarkChip(label: e.value, selected: profile?.explainLang == e.key, onTap: () => _setExplain(e.key)),
          ]),
          const SizedBox(height: Sp.s2),
          Text(s('style.${profile?.explainLang ?? 'ar'}'), style: T.small(context)),
          SectionTitle(s('profile.theme')),
          Wrap(spacing: 8, runSpacing: 8, children: [
            MasarkChip(
                label: s('profile.theme_system'),
                selected: mode == ThemeMode.system,
                onTap: () => ref.read(themeModeProvider.notifier).set(ThemeMode.system)),
            MasarkChip(
                label: s('profile.theme_light'),
                selected: mode == ThemeMode.light,
                onTap: () => ref.read(themeModeProvider.notifier).set(ThemeMode.light)),
            MasarkChip(
                label: s('profile.theme_dark'),
                selected: mode == ThemeMode.dark,
                onTap: () => ref.read(themeModeProvider.notifier).set(ThemeMode.dark)),
          ]),
          SectionTitle(s('profile.study_time')),
          GlassCard(
            onTap: profile == null ? null : () => _editStudyTime(profile),
            child: Row(children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(color: c.recessed, shape: BoxShape.circle),
                child: Icon(Icons.schedule_rounded, color: c.accentStrong),
              ),
              const SizedBox(width: Sp.s3),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(
                    profile == null
                        ? '—'
                        : '${s('onb.weekday_hours')}: ${_h(profile.weekdayHours)}  ·  ${s('onb.weekend_hours')}: ${_h(profile.weekendHours)}',
                    style: T.body(context),
                  ),
                  if (profile != null && profile.offDays.isNotEmpty)
                    Text('${s('onb.off_days')}: ${profile.offDays.map(s.dayShort).join('، ')}', style: T.small(context)),
                  Text(s('profile.study_time_hint'), style: T.tiny(context)),
                ]),
              ),
              Icon(Icons.edit_rounded, color: c.ink300, size: 20),
            ]),
          ),
          SectionTitle(s('profile.reminders')),
          GlassCard(
            child: Column(children: [
              if (!_osAllowed) ...[
                Container(
                  padding: const EdgeInsets.all(Sp.s3),
                  decoration: BoxDecoration(color: c.badBg, borderRadius: BorderRadius.circular(Rd.md)),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Icon(Icons.notifications_off_rounded, color: c.bad, size: 20),
                      const SizedBox(width: Sp.s2),
                      Expanded(child: Text(s('profile.notif_blocked'), style: T.small(context).copyWith(color: c.ink900))),
                    ]),
                    const SizedBox(height: Sp.s2),
                    BrandButton(
                      label: s('profile.notif_open_settings'),
                      icon: Icons.settings_rounded,
                      small: true,
                      onPressed: PushService.openSettings,
                    ),
                  ]),
                ),
                const SizedBox(height: Sp.s3),
              ],
              Row(children: [
                Expanded(child: Text(s('profile.notifications'), style: T.body(context))),
                Switch(value: profile?.notificationsEnabled ?? true, onChanged: profile == null ? null : _toggleNotifications),
              ]),
              Divider(color: c.border),
              InkWell(
                onTap: profile == null ? null : () => _pickTime(profile),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: Sp.s2),
                  child: Row(children: [
                    Expanded(child: Text(s('profile.reminder_time'), style: T.body(context))),
                    Text(profile?.reminderTime ?? '--:--', style: T.h3(context).copyWith(color: c.accentStrong)),
                    const SizedBox(width: Sp.s2),
                    Icon(Icons.schedule_rounded, color: c.ink500, size: 20),
                  ]),
                ),
              ),
              Divider(color: c.border),
              InkWell(
                onTap: profile == null ? null : () => _pickMorning(profile),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: Sp.s2),
                  child: Row(children: [
                    Expanded(child: Text(s('profile.plan_morning'), style: T.body(context))),
                    Text(profile?.planMorningTime ?? s('profile.plan_morning_off'),
                        style: T.h3(context).copyWith(color: profile?.planMorningTime == null ? c.ink500 : c.accentStrong)),
                    if (profile?.planMorningTime != null)
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        icon: Icon(Icons.close_rounded, color: c.ink500, size: 18),
                        onPressed: _morningOff,
                      )
                    else ...[
                      const SizedBox(width: Sp.s2),
                      Icon(Icons.wb_sunny_outlined, color: c.ink500, size: 20),
                    ],
                  ]),
                ),
              ),
              if (profile?.notificationsEnabled ?? false) ...[
                Divider(color: c.border),
                for (final g in (ref.watch(notifyProvider).valueOrNull ?? const <String, bool>{}).entries)
                  Row(children: [
                    Expanded(child: Text(s('inb.g_${g.key}'), style: T.body(context))),
                    Switch(
                        value: g.value,
                        onChanged: (v) => ref.read(socialProvider).setNotify(g.key, v).catchError((_) => _toast(s('common.error')))),
                  ]),
                Text(s('inb.quiet'), style: T.small(context).copyWith(height: 1.6)),
              ],
              const SizedBox(height: Sp.s3),
              BrandButton(
                label: s('profile.test_notification'),
                icon: Icons.notifications_active_outlined,
                kind: BrandButtonKind.ghost,
                loading: _busy,
                onPressed: _busy ? null : _test,
              ),
            ]),
          ),
          const SizedBox(height: Sp.s5),
          // the store pages (privacy policy, how to delete the account), served by the backend
          Row(children: [
            Expanded(
              child: TextButton.icon(
                icon: const Icon(Icons.privacy_tip_outlined, size: 18),
                label: Text(s('profile.privacy')),
                onPressed: () => launchUrl(Uri.parse(ApiClient.fileUrl('/privacy')), mode: LaunchMode.externalApplication),
              ),
            ),
            Expanded(
              child: TextButton.icon(
                icon: const Icon(Icons.help_outline_rounded, size: 18),
                label: Text(s('profile.delete_help')),
                onPressed: () =>
                    launchUrl(Uri.parse(ApiClient.fileUrl('/delete-account')), mode: LaunchMode.externalApplication),
              ),
            ),
          ]),
          const SizedBox(height: Sp.s2),
          BrandButton(label: s('profile.logout'), icon: Icons.logout_rounded, kind: BrandButtonKind.outline, onPressed: _busy ? null : _logout),
          const SizedBox(height: Sp.s3),
          BrandButton(
              label: s('profile.delete'),
              icon: Icons.delete_forever_rounded,
              kind: BrandButtonKind.danger,
              onPressed: _busy ? null : _deleteAccount),
        ],
      ),
    );
  }

  String _h(double v) => v % 1 == 0 ? v.toInt().toString() : v.toStringAsFixed(1);
}

class _LinkCard extends StatelessWidget {
  final IconData icon;
  final String title, text;
  final VoidCallback onTap;
  const _LinkCard({required this.icon, required this.title, required this.text, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return GlassCard(
      onTap: onTap,
      child: Row(children: [
        Container(
          width: 44,
          height: 44,
          decoration: BoxDecoration(color: c.recessed, shape: BoxShape.circle),
          child: Icon(icon, color: c.accentStrong),
        ),
        const SizedBox(width: Sp.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(title, style: T.h3(context)),
            Text(text, style: T.small(context)),
          ]),
        ),
        Icon(Icons.chevron_right_rounded, color: c.ink300),
      ]),
    );
  }
}

/// Edit the study hours the planner uses (same controls as onboarding step 3).
class _StudyTimeSheet extends ConsumerStatefulWidget {
  final Profile profile;
  const _StudyTimeSheet({required this.profile});

  @override
  ConsumerState<_StudyTimeSheet> createState() => _StudyTimeSheetState();
}

class _StudyTimeSheetState extends ConsumerState<_StudyTimeSheet> {
  late double _weekday = widget.profile.weekdayHours.clamp(0, 12).toDouble();
  late double _weekend = widget.profile.weekendHours.clamp(0, 12).toDouble();
  late Set<int> _off = widget.profile.offDays.toSet();
  bool _saving = false;

  String _hours(double v) {
    final s = ref.read(stringsProvider);
    return s('onb.hours_value', {'n': v % 1 == 0 ? v.toInt().toString() : v.toStringAsFixed(1)});
  }

  Future<void> _save() async {
    final s = ref.read(stringsProvider);
    setState(() => _saving = true);
    try {
      await ref.read(actionsProvider).updateProfile({
        'availability': {'weekday_hours': _weekday, 'weekend_hours': _weekend, 'off_days': _off.toList()..sort()},
      });
      if (mounted) Navigator.of(context).pop(true);
    } catch (_) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('common.error'))));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    Widget slider(String label, double value, ValueChanged<double> onChanged) => Column(children: [
          Row(children: [
            Expanded(child: Text(label, style: T.small(context))),
            Text(_hours(value), style: T.h3(context)),
          ]),
          Slider(
            value: value,
            min: 0,
            max: 12,
            divisions: 24,
            activeColor: c.accent,
            onChanged: onChanged,
          ),
        ]);
    return SheetShell(
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
        Text(s('profile.study_time'), style: T.h2(context)),
        Text(s('profile.study_time_hint'), style: T.muted(context)),
        const SizedBox(height: Sp.s4),
        slider(s('onb.weekday_hours'), _weekday, (v) => setState(() => _weekday = v)),
        slider(s('onb.weekend_hours'), _weekend, (v) => setState(() => _weekend = v)),
        const SizedBox(height: Sp.s2),
        Text(s('onb.off_days'), style: T.small(context)),
        const SizedBox(height: Sp.s2),
        WeekdayPicker(selected: _off, onChanged: (v) => setState(() => _off = v), s: s),
        const SizedBox(height: Sp.s5),
        BrandButton(label: s('common.save'), loading: _saving, onPressed: _saving ? null : _save),
      ]),
    );
  }
}
