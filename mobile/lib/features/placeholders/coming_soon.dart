import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../state/providers.dart';
import '../../widgets/common.dart';

/// Tabs that arrive in the next phase (study plan, coach).
class ComingSoonScreen extends ConsumerWidget {
  final String titleKey;
  final IconData icon;
  const ComingSoonScreen({super.key, required this.titleKey, required this.icon});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return SafeArea(
      child: ListView(
        padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s5, Sp.s4, 120),
        children: [
          Text(s(titleKey), style: T.h1(context)),
          const SizedBox(height: Sp.s5),
          StateCard(icon: icon, title: s('common.coming_soon_title'), text: s('common.coming_soon_text')),
        ],
      ),
    );
  }
}
