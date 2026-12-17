import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/classes.dart';
import '../../state/class_providers.dart';
import '../../state/providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart' show ChatInput, directionOf;
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import 'classes_screen.dart';

/// One class: messages to the class, its homework and exams, its sessions, and the way out.
class ClassScreen extends ConsumerWidget {
  final String id, name;
  const ClassScreen({super.key, required this.id, required this.name});

  Future<void> _leave(BuildContext context, WidgetRef ref) async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(title: Text(s('cls.leave')), content: Text(s('cls.leave_q')), actions: [
        TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
        TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('cls.leave'))),
      ]),
    );
    if (ok != true || !context.mounted) return;
    final nav = Navigator.of(context), m = ScaffoldMessenger.of(context);
    try {
      await ref.read(classActionsProvider).leave(id);
      nav.pop();
    } catch (e) {
      m.showSnackBar(SnackBar(content: Text(s(e is ApiException && e.network ? 'common.offline' : 'common.error'))));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    return AsyncPage<OneClass>(
      title: name,
      value: ref.watch(oneClassProvider(id)),
      reload: () => ref.invalidate(oneClassProvider(id)),
      builder: (k) {
        final open = [for (final w in k.work) if (w.open || w.state == 'waiting') w];
        final past = [for (final w in k.work) if (!open.contains(w)) w];
        return [
          Text('${k.info.subjectName} · ${k.info.teacher}', style: T.muted(context)),
          const SizedBox(height: Sp.s3),
          BrandButton(
              label: s('cls.ask', {'t': k.info.teacher}),
              icon: Icons.chat_bubble_outline_rounded,
              kind: BrandButtonKind.outline,
              onPressed: () => openPage(context, ClassChatScreen(id: id, teacher: k.info.teacher))),
          for (final h in k.support) ...[
            SectionTitle(s('cls.support')),
            GlassCard(
              padding: const EdgeInsets.all(Sp.s4),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text(h.assistants.join(s.isAr ? '، ' : ', '), style: T.h3(context)),
                Text(s('cls.support_text'), style: T.small(context).copyWith(height: 1.6)),
                const SizedBox(height: Sp.s2),
                for (final x in h.hours)
                  Text('${s.dayLong(x.day)}  \u2066${x.from} – ${x.to}\u2069', style: T.body(context)),
                const SizedBox(height: Sp.s3),
                BrandButton(
                    label: s('cls.support_open'),
                    icon: Icons.support_agent_rounded,
                    small: true,
                    kind: BrandButtonKind.outline,
                    onPressed: () => launchUrl(Uri.parse(h.contact.startsWith('https://') ? h.contact : 'tel:${h.contact}'), mode: LaunchMode.externalApplication)),
              ]),
            ),
          ],
          if (k.messages.isNotEmpty) ...[
            SectionTitle(s('cls.messages')),
            GlassCard(
              padding: const EdgeInsets.all(Sp.s4),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                for (final (i, m) in k.messages.reversed.take(5).indexed) ...[
                  if (i > 0) Divider(color: c.border, height: Sp.s5),
                  Text(m.text, textDirection: directionOf(m.text, context), style: T.body(context).copyWith(height: 1.6)),
                  if (m.at != null) Text(whenText(m.at!, s), style: T.tiny(context)),
                ],
              ]),
            ),
          ],
          SectionTitle(s('cls.work')),
          if (k.work.isEmpty) GlassCard(child: Text(s('cls.no_work'), style: T.body(context))),
          for (final w in open) WorkCard(w),
          if (k.sessions.isNotEmpty) ...[
            SectionTitle(s('cls.sessions')),
            for (final t in k.sessions.take(20)) TaskCard(t),
          ],
          if (past.isNotEmpty) ...[
            SectionTitle(s('cls.past')),
            for (final w in past) WorkCard(w),
          ],
          const SizedBox(height: Sp.s5),
          Center(
            child: TextButton(
                onPressed: () => _leave(context, ref),
                child: Text(s('cls.leave'), style: TextStyle(color: c.bad, fontWeight: FontWeight.w800))),
          ),
        ];
      },
    );
  }
}

/// The private conversation with the teacher.
class ClassChatScreen extends ConsumerStatefulWidget {
  final String id, teacher;
  const ClassChatScreen({super.key, required this.id, required this.teacher});

  @override
  ConsumerState<ClassChatScreen> createState() => _ClassChatScreenState();
}

class _ClassChatScreenState extends ConsumerState<ClassChatScreen> {
  final _text = TextEditingController();
  final List<ClassMessage> _sent = [];
  bool _busy = false;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final s = ref.read(stringsProvider), text = _text.text.trim();
    if (_busy || text.isEmpty) return;
    setState(() => _busy = true);
    try {
      final m = await ref.read(classActionsProvider).write(widget.id, text);
      if (!mounted) return;
      _text.clear();
      setState(() => _sent.add(m));
    } catch (e) {
      if (mounted) {
        final key = e is ApiException && e.network ? 'common.offline' : e is ApiException && e.status == 422 ? 'cls.bad_words' : 'common.error';
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s(key))));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    ref.listen(classChatProvider(widget.id), (_, next) {
      if (next.hasValue) ref.read(classActionsProvider).chatRead(); // the unread count on Home is out of date now
    });
    final chat = ref.watch(classChatProvider(widget.id));
    return Scaffold(
      body: SafeArea(
        child: Column(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s2, Sp.s2, Sp.s4, Sp.s2),
            child: Row(children: [
              IconButton(
                  tooltip: s('common.back'),
                  icon: Icon(Icons.arrow_back_rounded, color: c.ink900),
                  onPressed: () => Navigator.of(context).pop()),
              Expanded(child: Text(widget.teacher, style: T.h2(context), maxLines: 1, overflow: TextOverflow.ellipsis)),
            ]),
          ),
          Expanded(
            child: chat.when(
              loading: () => Center(child: CircularProgressIndicator(strokeWidth: 2.6, color: c.accent)),
              error: (e, _) => ListView(padding: const EdgeInsets.all(Sp.s4), children: [
                StateCard(
                    icon: Icons.cloud_off_rounded,
                    title: s('home.load_error'),
                    text: s(e is ApiException && e.network ? 'common.offline' : 'common.error'),
                    actionLabel: s('common.retry'),
                    onAction: () => ref.invalidate(classChatProvider(widget.id))),
              ]),
              data: (old) {
                final all = [...old, ..._sent].reversed.toList();
                return ListView(reverse: true, padding: const EdgeInsets.all(Sp.s4), children: [
                  for (final m in all) _bubble(m, s, c),
                  if (all.length < 3)
                    Padding(
                      padding: const EdgeInsets.only(bottom: Sp.s4),
                      child: Text(s('cls.chat_note'), style: T.small(context).copyWith(height: 1.6), textAlign: TextAlign.center),
                    ),
                ]);
              },
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s4, 0, Sp.s4, Sp.s3),
            child: ChatInput(controller: _text, hint: s('cls.write'), busy: _busy, onSend: _send, maxLength: 1500),
          ),
        ]),
      ),
    );
  }

  Widget _bubble(ClassMessage m, S s, MasarkColors c) => Align(
        alignment: m.mine ? AlignmentDirectional.centerEnd : AlignmentDirectional.centerStart,
        child: Container(
          constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.8),
          margin: const EdgeInsets.only(bottom: Sp.s3),
          padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s3),
          decoration: BoxDecoration(
              color: m.mine ? c.recessed : c.glass, border: Border.all(color: c.border), borderRadius: BorderRadius.circular(Rd.lg)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(m.text, textDirection: directionOf(m.text, context), style: T.body(context).copyWith(height: 1.6)),
            if (m.at != null) Text(whenText(m.at!, s), style: T.tiny(context)),
          ]),
        ),
      );
}
