import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/notifications/push_service.dart';
import '../../core/theme/tokens.dart';
import '../../core/api/api_client.dart';
import '../../core/ui_keys.dart';
import '../../state/class_providers.dart';
import '../../state/providers.dart';
import '../../widgets/fade_indexed_stack.dart';
import '../../widgets/glass_dock.dart';
import '../classes/classes_screen.dart';
import '../coach/coach_screen.dart';
import '../home/home_screen.dart';
import '../plan/plan_screen.dart';
import '../community/community_screen.dart';
import '../subjects/subjects_screen.dart';

/// The signed-in app: 5 tabs behind the floating glass dock.
class MainShell extends ConsumerStatefulWidget {
  const MainShell({super.key});

  @override
  ConsumerState<MainShell> createState() => _MainShellState();
}

class _MainShellState extends ConsumerState<MainShell> with WidgetsBindingObserver {
  int _index = 0;
  DateTime? _leftAt;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    WidgetsBinding.instance.addPostFrameCallback((_) => _afterFirstFrame());
    _api = ref.read(apiProvider);
    _api!.synced.addListener(_onSynced);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _api?.synced.removeListener(_onSynced);
    super.dispose();
  }

  ApiClient? _api;

  /// Ticks made offline were just sent: reload every list, and say so.
  void _onSynced() {
    if (!mounted) return;
    ref.read(actionsProvider).refreshHome();
    final s = ref.read(stringsProvider);
    rootMessengerKey.currentState?.showSnackBar(SnackBar(content: Text(s('off.synced'))));
  }

  /// Back in the app after a while (the day may have changed, a reminder may have been
  /// acted on elsewhere): reload every list so all tabs show the same, current state.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused) {
      _leftAt = DateTime.now();
    } else if (state == AppLifecycleState.resumed) {
      // a phone that could not get its push token yet (slow internet) tries again
      if (!PushService.registered) PushService.registerNow(ref.read(apiProvider));
      final left = _leftAt;
      _leftAt = null;
      if (left != null && DateTime.now().difference(left) > const Duration(minutes: 1)) {
        ref.read(actionsProvider).refreshHome();
      }
    }
  }

  Future<void> _afterFirstFrame() async {
    if (!mounted) return;
    // A device that never chose a language adopts the one saved on the account.
    final prefs = ref.read(sharedPrefsProvider);
    if (!prefs.containsKey('lang')) {
      try {
        final profile = await ref.read(profileProvider.future);
        if (mounted && (profile.language == 'ar' || profile.language == 'en')) {
          ref.read(localeProvider.notifier).set(profile.language);
        }
      } catch (_) {}
    }
    PushService.start(
      api: ref.read(apiProvider),
      onRoute: _openRoute,
      onForeground: (title, body) {
        rootMessengerKey.currentState?.showSnackBar(
          SnackBar(content: Text(title.isEmpty ? body : '$title\n$body'), duration: const Duration(seconds: 5)),
        );
      },
    );
  }

  void _openRoute(String route) {
    if (!mounted) return;
    setState(() => _index = route == '/plan' ? 2 : 0);
    if (route == '/classes') {
      ref.invalidate(myClassesProvider);
      Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const ClassesScreen()));
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    ref.listen<int?>(tabRequestProvider, (prev, next) {
      if (next != null) {
        setState(() => _index = next);
        ref.read(tabRequestProvider.notifier).state = null;
      }
    });

    final items = [
      DockItem(Icons.home_outlined, Icons.home_rounded, s('nav.home')),
      DockItem(Icons.menu_book_outlined, Icons.menu_book_rounded, s('nav.subjects')),
      DockItem(Icons.event_note_outlined, Icons.event_note_rounded, s('nav.plan')),
      DockItem(Icons.auto_awesome_outlined, Icons.auto_awesome, s('nav.coach')),
      DockItem(Icons.forum_outlined, Icons.forum_rounded, s('nav.community')),
    ];

    // hide the dock while typing (the coach chat input sits right above it otherwise)
    final keyboardOpen = MediaQuery.of(context).viewInsets.bottom > 0;

    return Scaffold(
      extendBody: true,
      body: Stack(children: [
        FadeIndexedStack(
          index: _index,
          children: const [
            HomeScreen(),
            SubjectsScreen(),
            PlanScreen(),
            CoachScreen(),
            CommunityScreen(),
          ],
        ),
        const _OfflineBanner(),
      ]),
      bottomNavigationBar: keyboardOpen
          ? null
          : GlassDock(items: items, index: _index, onTap: (i) => setState(() => _index = i)),
    );
  }
}

/// A slim pill at the top while the server can't be reached: saved data is shown, ticks wait.
class _OfflineBanner extends ConsumerWidget {
  const _OfflineBanner();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.watch(apiProvider);
    final s = ref.watch(stringsProvider);
    return ValueListenableBuilder<bool>(
      valueListenable: api.online,
      builder: (context, online, _) => ValueListenableBuilder<int>(
        valueListenable: api.pending,
        builder: (context, pending, _) {
          final show = !online || pending > 0;
          return AnimatedPositioned(
            duration: Motion.base,
            curve: Motion.easeOut,
            top: show ? MediaQuery.of(context).padding.top + 6 : -80,
            left: 24,
            right: 24,
            child: IgnorePointer(
              child: Center(
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                  decoration: BoxDecoration(
                    color: const Color(0xFF1F2937),
                    borderRadius: BorderRadius.circular(Rd.pill),
                    boxShadow: const [BoxShadow(color: Colors.black26, blurRadius: 12, offset: Offset(0, 4))],
                  ),
                  child: Row(mainAxisSize: MainAxisSize.min, children: [
                    Icon(online ? Icons.sync_rounded : Icons.cloud_off_rounded, color: Colors.white, size: 16),
                    const SizedBox(width: 8),
                    Flexible(
                      child: Text(
                        pending > 0 ? s('off.pending', {'n': '$pending'}) : s('off.banner'),
                        style: const TextStyle(color: Colors.white, fontSize: 12.5, fontWeight: FontWeight.w700),
                        maxLines: 2,
                        textAlign: TextAlign.center,
                      ),
                    ),
                  ]),
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}
