import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/notifications/push_service.dart';
import '../../core/ui_keys.dart';
import '../../state/providers.dart';
import '../../widgets/fade_indexed_stack.dart';
import '../../widgets/glass_dock.dart';
import '../coach/coach_screen.dart';
import '../home/home_screen.dart';
import '../plan/plan_screen.dart';
import '../profile/profile_screen.dart';
import '../subjects/subjects_screen.dart';

/// The signed-in app: 5 tabs behind the floating glass dock.
class MainShell extends ConsumerStatefulWidget {
  const MainShell({super.key});

  @override
  ConsumerState<MainShell> createState() => _MainShellState();
}

class _MainShellState extends ConsumerState<MainShell> {
  int _index = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _afterFirstFrame());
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
      DockItem(Icons.person_outline_rounded, Icons.person_rounded, s('nav.profile')),
    ];

    // hide the dock while typing (the coach chat input sits right above it otherwise)
    final keyboardOpen = MediaQuery.of(context).viewInsets.bottom > 0;

    return Scaffold(
      extendBody: true,
      body: FadeIndexedStack(
        index: _index,
        children: const [
          HomeScreen(),
          SubjectsScreen(),
          PlanScreen(),
          CoachScreen(),
          ProfileScreen(),
        ],
      ),
      bottomNavigationBar: keyboardOpen
          ? null
          : GlassDock(items: items, index: _index, onTap: (i) => setState(() => _index = i)),
    );
  }
}
