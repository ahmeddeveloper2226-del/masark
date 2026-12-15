import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart' show chatErrorKey;
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/sheet.dart';
import '../papers/papers_screen.dart';

const _icons = {
  'todo': Icons.radio_button_unchecked_rounded,
  'doing': Icons.timelapse_rounded,
  'stuck': Icons.help_outline_rounded,
  'done': Icons.check_circle_rounded,
  'checked': Icons.fact_check_rounded,
};

(Color, Color) homeworkColors(String status, MasarkColors c) => switch (status) {
      'stuck' => (c.bad, c.badBg),
      'done' || 'checked' => (c.good, c.goodBg),
      _ => (c.accentStrong, c.recessed),
    };

/// The homework's status; tap to change it.
class HomeworkStatusChip extends ConsumerWidget {
  final String enrollmentId, lectureId, title, status;
  final double? score;
  const HomeworkStatusChip(
      {super.key,
      required this.enrollmentId,
      required this.lectureId,
      required this.title,
      required this.status,
      this.score});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final (fg, bg) = homeworkColors(status, context.c);
    final label = status == 'checked' && score != null
        ? s('hw.st_checked_n', {'n': '${(score! * 100).round()}'})
        : s('hw.st_$status');
    return Material(
      color: bg,
      borderRadius: BorderRadius.circular(Rd.pill),
      child: InkWell(
        borderRadius: BorderRadius.circular(Rd.pill),
        onTap: () => _choose(context, ref, s),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Icon(_icons[status] ?? Icons.edit_note_rounded, size: 17, color: fg),
            const SizedBox(width: 6),
            Flexible(
              child: Text(label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: T.small(context).copyWith(color: fg, fontWeight: FontWeight.w800)),
            ),
            Icon(Icons.expand_more_rounded, size: 18, color: fg),
          ]),
        ),
      ),
    );
  }

  Future<void> _choose(BuildContext context, WidgetRef ref, S s) async {
    final messenger = ScaffoldMessenger.of(context);
    final actions = ref.read(studyHelpProvider);
    final current = status == 'checked' ? 'done' : status;
    final picked = await showModalBottomSheet<String>(
      context: context,
      backgroundColor: Colors.transparent,
      isScrollControlled: true,
      builder: (ctx) => SheetShell(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          SheetHeader(icon: Icons.edit_note_rounded, title: s('hw.status'), subtitle: title),
          const SizedBox(height: Sp.s3),
          for (final x in const ['todo', 'doing', 'stuck', 'done'])
            Material(
              type: MaterialType.transparency,
              child: ListTile(
                leading: Icon(_icons[x], color: homeworkColors(x, ctx.c).$1),
                title: Text(s('hw.st_$x'), style: T.body(ctx).copyWith(fontWeight: FontWeight.w700)),
                subtitle: x == 'stuck' ? Text(s('hw.stuck_hint'), style: T.tiny(ctx)) : null,
                trailing: current == x ? Icon(Icons.check_rounded, color: ctx.c.accentStrong) : null,
                onTap: () => Navigator.of(ctx).pop(x),
              ),
            ),
        ]),
      ),
    );
    if (picked == null || picked == current) return;
    HapticFeedback.selectionClick();
    try {
      await actions.setHomework(enrollmentId, lectureId, picked);
    } catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(s(chatErrorKey(e)))));
    }
  }
}

/// Every homework in one list: late first, then what needs help, then the rest.
class HomeworkScreen extends ConsumerWidget {
  const HomeworkScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return AsyncPage<Homework>(
      title: s('hw.title'),
      subtitle: s('hw.sub'),
      value: ref.watch(homeworkProvider),
      reload: () => ref.invalidate(homeworkProvider),
      action: BrandButton(
          label: s('hw.marked_papers'),
          icon: Icons.add_a_photo_outlined,
          kind: BrandButtonKind.ghost,
          small: true,
          onPressed: () => Navigator.of(context)
              .push(MaterialPageRoute<void>(builder: (_) => const PapersScreen(kind: 'homework')))),
      builder: (h) => [
        if (h.open.isEmpty)
          StateCard(
              icon: Icons.celebration_rounded,
              title: s(h.done.isEmpty ? 'hw.none' : 'hw.all_done'),
              text: h.done.isEmpty ? s('hw.none_text') : null),
        for (final i in h.open) _row(context, i, s),
        if (h.done.isNotEmpty) SectionTitle(s('hw.done_title')),
        for (final i in h.done) _row(context, i, s),
      ],
    );
  }

  Widget _row(BuildContext context, HomeworkItem i, S s) {
    final c = context.c;
    final color = Color(hexToArgb(i.color));
    final open = i.status != 'done' && i.status != 'checked';
    final due = open ? dueText(i.due, i.late, s) : '';
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s3),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Wrap(spacing: 6, runSpacing: 6, children: [
            TagPill(text: i.subjectName, color: color, background: color.withAlpha(34)),
            if (due.isNotEmpty)
              TagPill(text: due, color: i.late ? c.bad : c.ink700, background: i.late ? c.badBg : c.recessed),
          ]),
          const SizedBox(height: Sp.s2),
          Text(i.title, style: T.h3(context)),
          const SizedBox(height: Sp.s3),
          HomeworkStatusChip(
              enrollmentId: i.enrollmentId, lectureId: i.lectureId, title: i.title, status: i.status, score: i.score),
        ]),
      ),
    );
  }
}
