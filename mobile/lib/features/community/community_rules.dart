import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../state/providers.dart';

const _rulesKey = 'community.rules_ok';

/// The community rules, agreed to once before the first post or comment (zero tolerance for abuse;
/// the App Store requires this agreement for apps where users share content). Returns true when agreed.
Future<bool> ensureCommunityRules(BuildContext context, WidgetRef ref) async {
  final prefs = ref.read(sharedPrefsProvider);
  if (prefs.getBool(_rulesKey) == true) return true;
  final s = ref.read(stringsProvider);
  final c = context.c;
  final ok = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      icon: Icon(Icons.groups_rounded, color: c.accentStrong, size: 36),
      title: Text(s('com.rules_title')),
      content: SingleChildScrollView(child: Text(s('com.rules_text'), style: T.body(ctx).copyWith(height: 1.7))),
      actions: [
        TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
        FilledButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('com.rules_agree'))),
      ],
    ),
  );
  if (ok == true) await prefs.setBool(_rulesKey, true);
  return ok == true;
}
