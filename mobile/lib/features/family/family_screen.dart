import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/notifications/push_service.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/ui_keys.dart';
import '../../data/models/family.dart';
import '../../state/family_providers.dart';
import '../../state/providers.dart';
import '../../widgets/app_text_field.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';
import '../auth/auth_service.dart';
import '../classes/classes_screen.dart' show whenText;
import 'child_screen.dart';
import 'family_settings.dart';

String pct(double? v) => v == null ? '—' : '${(v * 100).round()}%';

/// How a child goes: a sign and words, never the colour alone.
class StatePill extends StatelessWidget {
  final String state;
  final S s;
  const StatePill({super.key, required this.state, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final (icon, fg, bg) = switch (state) {
      'good' => (Icons.check_rounded, c.good, c.goodBg),
      'attention' => (Icons.priority_high_rounded, c.bad, c.badBg),
      'watch' => (Icons.visibility_outlined, c.accentStrong, c.recessed),
      _ => (Icons.hourglass_empty_rounded, c.ink500, c.recessed),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(Rd.pill)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(icon, size: 14, color: fg),
        const SizedBox(width: 4),
        Text(s('fam.st_$state'), style: T.tiny(context).copyWith(color: fg, fontWeight: FontWeight.w800)),
      ]),
    );
  }
}

/// The reasons and the numbers of a child, on the first page and on top of the child's own page.
class ChildFacts extends StatelessWidget {
  final ChildCard child;
  final S s;
  const ChildFacts({super.key, required this.child, required this.s});

  @override
  Widget build(BuildContext context) {
    final change = child.change;
    final sign = change == null || change == 0 ? '' : (change > 0 ? '+' : '−');
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      for (final r in child.reasons)
        Padding(padding: const EdgeInsets.only(bottom: 4), child: Text('• $r', style: T.body(context))),
      if (child.average != null || child.unfinished != null || child.weak != null) const SizedBox(height: Sp.s2),
      Wrap(spacing: Sp.s5, runSpacing: Sp.s2, children: [
        if (child.average != null)
          _fact(context, pct(child.average), s('fam.average'),
              change == null ? null : s('fam.change', {'n': '$sign${(change.abs() * 100).round()}%'})),
        if (child.unfinished != null) _fact(context, '${child.unfinished}', s('fam.late')),
        if (child.weak != null) _fact(context, '${child.weak}', s('fam.weak')),
      ]),
    ]);
  }

  Widget _fact(BuildContext context, String value, String label, [String? note]) =>
      Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(value, style: T.h2(context)),
        Text(label, style: T.small(context)),
        if (note != null) Text(note, style: T.tiny(context)),
      ]);
}

/// The parent's side of the app: the children, then what is new.
class FamilyShell extends ConsumerStatefulWidget {
  const FamilyShell({super.key});

  @override
  ConsumerState<FamilyShell> createState() => _FamilyShellState();
}

class _FamilyShellState extends ConsumerState<FamilyShell> with WidgetsBindingObserver {
  DateTime? _leftAt;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      PushService.start(
        api: ref.read(apiProvider),
        onRoute: _openRoute,
        onForeground: (title, body) {
          rootMessengerKey.currentState?.showSnackBar(SnackBar(content: Text('$title\n$body'), duration: const Duration(seconds: 5)));
          if (mounted) ref.invalidate(familyProvider);
        },
      );
    });
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused) {
      _leftAt = DateTime.now();
    } else if (state == AppLifecycleState.resumed) {
      if (!PushService.registered) PushService.registerNow(ref.read(apiProvider));
      if (_leftAt != null && DateTime.now().difference(_leftAt!) > const Duration(minutes: 1)) ref.invalidate(familyProvider);
      _leftAt = null;
    }
  }

  /// "/family/{child}" from a notification.
  void _openRoute(String route) {
    if (!mounted) return;
    ref.invalidate(familyProvider);
    final parts = route.split('/').where((p) => p.isNotEmpty).toList();
    if (parts.length == 2 && parts.first == 'family') _open(ChildScreen(uid: parts[1]));
  }

  void _open(Widget page) => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));

  void _openAlert(FamilyAlert a) => _open(ChildScreen(
      uid: a.student, name: a.name, tab: a.period != null || a.kind == 'teacher_report' ? 1 : 0, period: a.period ?? 'week', on: a.on ?? ''));

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    // what was new stays marked while this page is open; the next visit shows it as read
    ref.listen(familyProvider, (_, now) {
      if ((now.valueOrNull?.unseen ?? 0) > 0) ref.read(familyActionsProvider).seen().ignore();
    });
    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          color: c.accent,
          onRefresh: () async => ref.refresh(familyProvider.future).then((_) {}, onError: (_) {}),
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s4, Sp.s4, Sp.s6),
            children: [
              Row(children: [
                Expanded(child: Text(s('fam.title'), style: T.h1(context))),
                IconButton(
                    tooltip: s('fam.add'),
                    icon: Icon(Icons.person_add_alt_1_rounded, color: c.accentStrong),
                    onPressed: () => showAddChild(context)),
                IconButton(
                    tooltip: s('fam.settings'),
                    icon: Icon(Icons.settings_outlined, color: c.ink700),
                    onPressed: () => _open(const FamilySettingsScreen())),
              ]),
              const SizedBox(height: Sp.s3),
              ...ref.watch(familyProvider).when(
                    skipLoadingOnRefresh: true,
                    skipLoadingOnReload: true,
                    loading: () => [
                      for (int i = 0; i < 3; i++)
                        const Padding(padding: EdgeInsets.only(bottom: Sp.s3), child: SkeletonBox(height: 130, radius: Rd.lg)),
                    ],
                    error: (e, _) => [
                      StateCard(
                        icon: Icons.cloud_off_rounded,
                        title: s('home.load_error'),
                        text: s(e is ApiException && e.network ? 'common.offline' : 'common.error'),
                        actionLabel: s('common.retry'),
                        onAction: () => ref.invalidate(familyProvider),
                      ),
                    ],
                    data: (home) => _body(home, s, c),
                  ),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _body(FamilyHome home, S s, MasarkColors c) {
    if (home.children.isEmpty) {
      return [
        StateCard(
            icon: Icons.family_restroom_rounded,
            title: s('fam.none'),
            text: s('fam.none_text'),
            actionLabel: s('fam.add'),
            onAction: () => showAddChild(context)),
      ];
    }
    return [
      for (final k in home.children)
        Padding(
          padding: const EdgeInsets.only(bottom: Sp.s4),
          child: GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            onTap: () => _open(ChildScreen(uid: k.uid, name: k.name, children: home.children)),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Row(children: [
                Expanded(child: Text(k.name, style: T.h2(context), maxLines: 1, overflow: TextOverflow.ellipsis)),
                const SizedBox(width: Sp.s2),
                StatePill(state: k.state, s: s),
              ]),
              const SizedBox(height: Sp.s2),
              ChildFacts(child: k, s: s),
            ]),
          ),
        ),
      SectionTitle(s('fam.news')),
      GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: home.alerts.isEmpty
            ? Text(s('fam.no_news'), style: T.muted(context))
            : Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                for (final (i, a) in home.alerts.take(12).indexed) ...[
                  if (i > 0) Divider(color: c.border, height: Sp.s5),
                  InkWell(
                    onTap: () => _openAlert(a),
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Icon(
                          switch (a.tone) { 'bad' => Icons.error_outline_rounded, 'good' => Icons.check_circle_outline_rounded, _ => Icons.description_outlined },
                          size: 20,
                          color: switch (a.tone) { 'bad' => c.bad, 'good' => c.good, _ => c.accentStrong }),
                      const SizedBox(width: Sp.s3),
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(a.text, style: T.body(context)),
                          Text([a.name, if (a.at != null) whenText(a.at!, s), if (!a.seen) s('fam.new')].join(' · '), style: T.tiny(context)),
                        ]),
                      ),
                    ]),
                  ),
                ],
              ]),
      ),
    ];
  }
}

void showAddChild(BuildContext context) => showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => const _AddChild(),
    );

class _AddChild extends ConsumerStatefulWidget {
  const _AddChild();

  @override
  ConsumerState<_AddChild> createState() => _AddChildState();
}

class _AddChildState extends ConsumerState<_AddChild> {
  final _code = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _add() async {
    final s = ref.read(stringsProvider);
    if (_code.text.trim().length < 8) return setState(() => _error = s('fam.bad_code'));
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(familyActionsProvider).addChild(_code.text);
      if (mounted) Navigator.of(context).pop();
    } on ApiException catch (e) {
      if (mounted) {
        setState(() => _error = s(e.network ? 'common.offline' : e.status == 422 ? 'fam.bad_code' : e.status == 429 ? 'auth.err.too_many' : 'common.error'));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    return SheetShell(
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        SheetHeader(icon: Icons.person_add_alt_1_rounded, title: s('fam.add')),
        const SizedBox(height: Sp.s3),
        Text(s('fam.none_text'), style: T.small(context).copyWith(height: 1.6)),
        const SizedBox(height: Sp.s4),
        AppTextField(controller: _code, label: s('fam.code'), hint: 'ABCD2345', ltr: true, onSubmitted: (_) => _add()),
        if (_error != null)
          Padding(
              padding: const EdgeInsets.only(bottom: Sp.s3),
              child: Text(_error!, style: T.small(context).copyWith(color: context.c.bad))),
        BrandButton(label: s('fam.add_btn'), loading: _busy, onPressed: _busy ? null : _add),
      ]),
    );
  }
}

/// The first time: the name the child sees, then the parent's pages.
class ParentSetup extends ConsumerStatefulWidget {
  final String name;
  const ParentSetup({super.key, this.name = ''});

  @override
  ConsumerState<ParentSetup> createState() => _ParentSetupState();
}

class _ParentSetupState extends ConsumerState<ParentSetup> {
  late final _name = TextEditingController(text: widget.name);
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _go() async {
    final s = ref.read(stringsProvider);
    if (_name.text.trim().length < 2) return setState(() => _error = s('au.err.name'));
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(familyActionsProvider).becomeParent(_name.text);
    } catch (e) {
      if (mounted) setState(() => _error = s(e is ApiException && e.network ? 'common.offline' : 'common.error'));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(Sp.s4),
            child: Column(children: [
              GlassCard(
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Text(s('fam.setup'), style: T.h1(context)),
                  const SizedBox(height: Sp.s2),
                  Text(s('fam.setup_text'), style: T.muted(context)),
                  const SizedBox(height: Sp.s4),
                  AppTextField(controller: _name, label: s('fam.your_name'), onSubmitted: (_) => _go()),
                  if (_error != null)
                    Padding(
                        padding: const EdgeInsets.only(bottom: Sp.s3),
                        child: Text(_error!, style: T.small(context).copyWith(color: context.c.bad))),
                  BrandButton(label: s('common.next'), loading: _busy, onPressed: _busy ? null : _go),
                ]),
              ),
              const SizedBox(height: Sp.s3),
              TextButton(
                  onPressed: _busy ? null : () => ref.read(familyActionsProvider).switchSide(false), child: Text(s('fam.im_student'))),
              TextButton(onPressed: _busy ? null : AuthService.signOut, child: Text(s('profile.logout'))),
            ]),
          ),
        ),
      ),
    );
  }
}
