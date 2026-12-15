import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../state/providers.dart';
import '../../widgets/glass_card.dart';
import '../homework/homework_screen.dart';
import '../papers/papers_screen.dart';
import '../training/training_screen.dart';
import 'timeline_screen.dart';

/// Homework · exams · training · journey, one tap away (Home and the academic profile).
class StudyHelpRow extends ConsumerWidget {
  const StudyHelpRow({super.key});

  static const _items = <(String, IconData, Widget)>[
    ('sh.homework', Icons.edit_note_rounded, HomeworkScreen()),
    ('sh.papers', Icons.document_scanner_rounded, PapersScreen()),
    ('sh.training', Icons.fitness_center_rounded, TrainingScreen()),
    ('sh.timeline', Icons.timeline_rounded, TimelineScreen()),
  ];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    return GlassCard(
      padding: const EdgeInsets.symmetric(horizontal: Sp.s2, vertical: Sp.s2),
      child: Row(children: [
        for (final (key, icon, page) in _items)
          Expanded(
            child: InkWell(
              borderRadius: BorderRadius.circular(Rd.md),
              onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page)),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: Sp.s3, horizontal: 2),
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  Icon(icon, color: c.accentStrong, size: 26),
                  const SizedBox(height: 6),
                  Text(s(key),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      textAlign: TextAlign.center,
                      style: T.tiny(context).copyWith(fontWeight: FontWeight.w800, color: c.ink900)),
                ]),
              ),
            ),
          ),
      ]),
    );
  }
}
