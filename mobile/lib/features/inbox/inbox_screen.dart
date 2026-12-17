import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/social.dart';
import '../../state/class_providers.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../classes/classes_screen.dart';
import '../community/badges_screen.dart';
import '../community/post_card.dart' show timeAgo;
import '../community/post_detail_screen.dart';
import '../papers/papers_screen.dart';
import '../reports/my_report_screen.dart';

/// Opens what a notification is about. Returns false when it is a place of the main tabs ("/home", "/plan").
bool openStudentRoute(BuildContext context, WidgetRef ref, String route) {
  final nav = Navigator.of(context);
  void push(Widget page) => nav.push(MaterialPageRoute<void>(builder: (_) => page));
  final parts = route.split('/').where((p) => p.isNotEmpty).toList();
  switch (parts.isEmpty ? '' : parts.first) {
    case 'classes':
      ref.invalidate(myClassesProvider);
      push(const ClassesScreen());
    case 'papers':
      push(const PapersScreen());
    case 'report':
      push(const MyReportScreen());
    case 'badges':
      push(const BadgesScreen());
    case 'inbox':
      push(const InboxScreen());
    case 'community' when parts.length == 2:
      final s = ref.read(stringsProvider);
      final messenger = ScaffoldMessenger.of(context);
      ref.read(socialProvider).getPost(parts[1]).then((p) => push(PostDetailScreen(post: p)),
          onError: (_) => messenger.showSnackBar(SnackBar(content: Text(s('inb.gone')))));
    default:
      return false;
  }
  return true;
}

const _icons = <String, IconData>{
  'work': Icons.assignment_outlined,
  'sessions': Icons.auto_awesome_outlined,
  'results': Icons.fact_check_outlined,
  'messages': Icons.chat_bubble_outline_rounded,
  'community': Icons.forum_outlined,
};

/// Everything Masark told the student lately, also what never rang. Opening it marks it as read.
class InboxScreen extends ConsumerStatefulWidget {
  const InboxScreen({super.key});

  @override
  ConsumerState<InboxScreen> createState() => _InboxScreenState();
}

class _InboxScreenState extends ConsumerState<InboxScreen> {
  Inbox? _shown; // what was new stays marked while this page is open

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final value = ref.watch(inboxProvider);
    ref.listen(inboxProvider, (_, now) => _read(now.valueOrNull));
    if (_shown == null && value.hasValue) WidgetsBinding.instance.addPostFrameCallback((_) => _read(value.valueOrNull));
    return AsyncPage<Inbox>(
      title: s('inb.title'),
      value: _shown != null ? AsyncData(_shown!) : value,
      reload: () {
        setState(() => _shown = null);
        ref.invalidate(inboxProvider);
      },
      builder: (box) => [
        if (box.items.isEmpty) StateCard(icon: Icons.notifications_none_rounded, title: s('inb.empty'), text: s('inb.empty_text')),
        for (final i in box.items)
          Padding(
            padding: const EdgeInsets.only(bottom: Sp.s2),
            child: GlassCard(
              radius: Rd.md,
              padding: const EdgeInsets.all(Sp.s4),
              onTap: () {
                if (!openStudentRoute(context, ref, i.route)) Navigator.of(context).popUntil((r) => r.isFirst);
              },
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Icon(_icons[i.group] ?? Icons.notifications_none_rounded, size: 22, color: i.seen ? c.ink500 : c.accentStrong),
                const SizedBox(width: Sp.s3),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(i.title, style: T.body(context).copyWith(fontWeight: i.seen ? FontWeight.w600 : FontWeight.w800)),
                    if (i.body.isNotEmpty) Text(i.body, maxLines: 3, overflow: TextOverflow.ellipsis, style: T.small(context)),
                    Text([timeAgo(i.at, s), if (!i.seen) s('fam.new')].join(' · '),
                        style: T.tiny(context).copyWith(color: i.seen ? null : c.accentStrong)),
                  ]),
                ),
              ]),
            ),
          ),
      ],
    );
  }

  void _read(Inbox? box) {
    if (box == null || _shown != null || !mounted) return;
    setState(() => _shown = box);
    if (box.unseen > 0) ref.read(socialProvider).inboxSeen().ignore();
  }
}

/// The bell on Home with how many are new.
class InboxBell extends ConsumerWidget {
  const InboxBell({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final n = ref.watch(inboxProvider).valueOrNull?.unseen ?? 0;
    return IconButton(
      tooltip: s('inb.title'),
      onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const InboxScreen())),
      icon: Badge(
        isLabelVisible: n > 0,
        label: Text(n > 9 ? '9+' : '$n'),
        backgroundColor: c.bad,
        child: Icon(n > 0 ? Icons.notifications_rounded : Icons.notifications_none_rounded, color: c.ink700),
      ),
    );
  }
}
