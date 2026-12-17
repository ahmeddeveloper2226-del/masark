import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart' show chatErrorKey;
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';

/// On the papers page, only while a partner (Sahahly) is switched on: a teacher's question first, then the way in.
class PartnerCards extends ConsumerWidget {
  const PartnerCards({super.key});

  Future<void> _answer(BuildContext context, WidgetRef ref, String invite, bool yes) async {
    final messenger = ScaffoldMessenger.of(context);
    final s = ref.read(stringsProvider);
    try {
      await ref.read(studyHelpProvider).answerInvite(invite, yes);
      messenger.showSnackBar(SnackBar(content: Text(s(yes ? 'con.agreed' : 'con.declined'))));
    } catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(s(chatErrorKey(e)))));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final partners = ref.watch(partnersProvider).valueOrNull ?? const <PartnerLink>[];
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      for (final p in partners) ...[
        for (final i in p.invites)
          Padding(
            padding: const EdgeInsets.only(top: Sp.s3),
            child: GlassCard(
              padding: const EdgeInsets.all(Sp.s4),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text(s('con.ask', {'teacher': i.teacher, 'name': p.name}), style: T.h3(context)),
                const SizedBox(height: Sp.s2),
                Text(s('con.ask_text', {'name': p.name, 'class': i.className}), style: T.small(context).copyWith(height: 1.6)),
                const SizedBox(height: Sp.s3),
                Row(children: [
                  Expanded(child: BrandButton(label: s('con.yes'), small: true, onPressed: () => _answer(context, ref, i.id, true))),
                  const SizedBox(width: Sp.s2),
                  Expanded(
                      child: BrandButton(
                          label: s('con.no'), small: true, kind: BrandButtonKind.ghost, onPressed: () => _answer(context, ref, i.id, false))),
                ]),
              ]),
            ),
          ),
        Padding(
          padding: const EdgeInsets.only(top: Sp.s3),
          child: GlassCard(
            padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s3),
            onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => ConnectionScreen(partner: p.id))),
            child: Row(children: [
              Icon(p.connected ? Icons.link_rounded : Icons.add_link_rounded, color: p.connected ? c.good : c.accentStrong),
              const SizedBox(width: Sp.s3),
              Expanded(
                  child: Text(s(p.connected ? 'con.connected' : 'con.connect', {'name': p.name}),
                      style: T.body(context).copyWith(fontWeight: FontWeight.w700))),
            ]),
          ),
        ),
      ],
    ]);
  }
}

/// Connect with a one-time code, or end the connection and choose what happens to the results that arrived.
class ConnectionScreen extends ConsumerStatefulWidget {
  final String partner;
  const ConnectionScreen({super.key, required this.partner});

  @override
  ConsumerState<ConnectionScreen> createState() => _ConnectionScreenState();
}

class _ConnectionScreenState extends ConsumerState<ConnectionScreen> {
  String? _code;
  bool _busy = false, _copied = false;

  Future<void> _run(Future<void> Function() work) async {
    setState(() => _busy = true);
    try {
      await work();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(ref.read(stringsProvider)(chatErrorKey(e)))));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _end(PartnerLink p, S s) async {
    final delete = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('con.end')),
        content: Text(s('con.end_text', {'name': p.name, 'n': '${p.results}'})),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(), child: Text(s('common.cancel'))),
          if (p.results > 0) TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('con.end_delete'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s(p.results > 0 ? 'con.end_keep' : 'con.end'))),
        ],
      ),
    );
    if (delete != null) await _run(() => ref.read(studyHelpProvider).endPartner(p.id, deleteResults: delete));
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    return AsyncPage<List<PartnerLink>>(
      title: s('con.${widget.partner}'),
      value: ref.watch(partnersProvider),
      reload: () => ref.invalidate(partnersProvider),
      builder: (all) {
        final p = all.where((x) => x.id == widget.partner).firstOrNull;
        if (p == null) return [StateCard(icon: Icons.link_off_rounded, title: s('con.off'))];
        return [
          GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              for (final k in const ['con.what', 'con.safe', 'con.reviewed'])
                Padding(
                  padding: const EdgeInsets.only(bottom: Sp.s2),
                  child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Icon(Icons.check_rounded, size: 20, color: c.good),
                    const SizedBox(width: Sp.s2),
                    Expanded(child: Text(s(k, {'name': p.name}), style: T.body(context).copyWith(height: 1.6))),
                  ]),
                ),
            ]),
          ),
          const SizedBox(height: Sp.s4),
          if (p.connected) ...[
            Text(s('con.since', {'d': p.since == null ? '' : relativeDay(toIso(p.since!), s), 'n': '${p.results}'}), style: T.muted(context)),
            const SizedBox(height: Sp.s4),
            BrandButton(
                label: s('con.end'), icon: Icons.link_off_rounded, kind: BrandButtonKind.danger, onPressed: _busy ? null : () => _end(p, s)),
          ] else if (_code == null)
            BrandButton(
                label: s('acc.make'),
                icon: Icons.key_rounded,
                loading: _busy,
                onPressed: _busy
                    ? null
                    : () => _run(() async {
                          final code = await ref.read(studyHelpProvider).partnerCode(p.id);
                          if (mounted) setState(() => _code = code);
                        }))
          else ...[
            Container(
              padding: const EdgeInsets.symmetric(vertical: Sp.s5),
              alignment: Alignment.center,
              decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
              child: Directionality(
                textDirection: TextDirection.ltr,
                child: FittedBox(child: SelectableText(_code!, style: T.h1(context).copyWith(letterSpacing: 4))),
              ),
            ),
            const SizedBox(height: Sp.s3),
            Text(s('con.code_text', {'name': p.name}), style: T.small(context).copyWith(height: 1.6)),
            const SizedBox(height: Sp.s4),
            BrandButton(
                label: s(_copied ? 'acc.copied' : 'con.copy'),
                icon: _copied ? Icons.check_rounded : Icons.copy_rounded,
                onPressed: () async {
                  await Clipboard.setData(ClipboardData(text: _code!));
                  if (mounted) setState(() => _copied = true);
                }),
          ],
        ];
      },
    );
  }
}
