import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/academic.dart';
import '../../state/academic_providers.dart';
import '../../state/providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';
import '../community/post_card.dart' show timeAgo;

/// Who can see the student's data: give access with a one-time code, see every visit, stop any time.
class AccessScreen extends ConsumerWidget {
  const AccessScreen({super.key});

  Future<void> _stop(BuildContext context, WidgetRef ref, AccessPerson p) async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('acc.stop')),
        content: Text(s('acc.stop_confirm', {'name': p.name})),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('acc.stop'))),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(academicActionsProvider).stop(p.uid);
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(e is ApiException && e.network ? s('common.offline') : s('common.error'))));
      }
    }
  }

  String _action(AccessVisit v, S s) => v.action.startsWith('viewed:')
      ? s('acc.act_viewed', {'what': s('acc.scope_${v.action.substring(7)}')})
      : s('acc.act_${v.action}');

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6), children: [
          Row(children: [
            IconButton(
                icon: Icon(Icons.arrow_back_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
            Expanded(child: Text(s('acc.title'), style: T.h1(context))),
          ]),
          Padding(
            padding: const EdgeInsets.fromLTRB(4, 0, 4, Sp.s4),
            child: Text(s('acc.intro'), style: T.muted(context)),
          ),
          BrandButton(
            label: s('acc.new'),
            icon: Icons.person_add_alt_1_rounded,
            onPressed: () => showModalBottomSheet<void>(
              context: context,
              isScrollControlled: true,
              backgroundColor: Colors.transparent,
              builder: (_) => const _CodeSheet(),
            ),
          ),
          SectionTitle(s('acc.people')),
          ...ref.watch(accessProvider).when(
                loading: () => [const SkeletonBox(height: 90, radius: Rd.lg)],
                error: (e, _) => [
                  StateCard(
                    icon: Icons.cloud_off_rounded,
                    title: s('home.load_error'),
                    text: e is ApiException && e.network ? s('common.offline') : s('common.error'),
                    actionLabel: s('common.retry'),
                    onAction: () => ref.invalidate(accessProvider),
                  ),
                ],
                data: (a) => [
                  if (a.people.isEmpty)
                    GlassCard(
                      padding: const EdgeInsets.all(Sp.s4),
                      child: Row(children: [
                        Icon(Icons.lock_outline_rounded, color: c.accentStrong),
                        const SizedBox(width: Sp.s3),
                        Expanded(child: Text(s('acc.nobody'), style: T.body(context))),
                      ]),
                    ),
                  for (final p in a.people)
                    Padding(
                      padding: const EdgeInsets.only(bottom: Sp.s3),
                      child: GlassCard(
                        padding: const EdgeInsets.all(Sp.s4),
                        child: Row(children: [
                          Expanded(
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                              Text(p.name, style: T.h3(context)),
                              const SizedBox(height: 6),
                              Wrap(spacing: 6, runSpacing: 6, children: [
                                TagPill(text: s('acc.role_${p.role}')),
                                for (final x in p.scopes) TagPill(text: s('acc.scope_$x'), color: c.ink700),
                              ]),
                              if (p.fromClass)
                                Padding(
                                    padding: const EdgeInsets.only(top: 6),
                                    child: Text(s('acc.class_only'), style: T.tiny(context))),
                            ]),
                          ),
                          TextButton(
                            onPressed: () => _stop(context, ref, p),
                            child: Text(s('acc.stop'), style: TextStyle(color: c.bad, fontWeight: FontWeight.w800)),
                          ),
                        ]),
                      ),
                    ),
                  if (a.visits.isNotEmpty) ...[
                    SectionTitle(s('acc.visits')),
                    GlassCard(
                      padding: const EdgeInsets.all(Sp.s4),
                      child: Column(children: [
                        for (int i = 0; i < a.visits.length; i++) ...[
                          if (i > 0) Divider(color: c.border),
                          Row(children: [
                            Expanded(
                                child: Text('${a.visits[i].name} · ${_action(a.visits[i], s)}', style: T.small(context))),
                            const SizedBox(width: Sp.s2),
                            Text(timeAgo(a.visits[i].at, s), style: T.tiny(context)),
                          ]),
                        ],
                      ]),
                    ),
                  ],
                ],
              ),
        ]),
      ),
    );
  }
}

class _CodeSheet extends ConsumerStatefulWidget {
  const _CodeSheet();

  @override
  ConsumerState<_CodeSheet> createState() => _CodeSheetState();
}

class _CodeSheetState extends ConsumerState<_CodeSheet> {
  static const _scopes = ['progress', 'results', 'plan'];
  String _role = 'parent';
  final Set<String> _share = {..._scopes};
  String? _code, _error;
  bool _busy = false, _copied = false;

  /// A teacher works in the browser; a parent gets the app.
  String get _url => ApiClient.fileUrl(_role == 'teacher' ? '/teacher' : '/get');

  Future<void> _make() async {
    final s = ref.read(stringsProvider);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final code = await ref
          .read(academicActionsProvider)
          .createCode(_role, [for (final x in _scopes) if (_share.contains(x)) x]);
      if (mounted) setState(() => _code = code);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiException && e.network ? s('common.offline') : s('common.error'));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _copy() async {
    final s = ref.read(stringsProvider);
    await Clipboard.setData(ClipboardData(text: s('acc.share_$_role', {'url': _url, 'code': _code!})));
    HapticFeedback.mediumImpact();
    if (mounted) setState(() => _copied = true);
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final code = _code;
    return SheetShell(
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        SheetHeader(
            icon: code == null ? Icons.person_add_alt_1_rounded : Icons.key_rounded,
            title: code == null ? s('acc.new') : s('acc.code_title')),
        const SizedBox(height: Sp.s4),
        if (code == null) ...[
          Text(s('acc.who'), style: T.h3(context)),
          const SizedBox(height: Sp.s2),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final r in const ['parent', 'teacher'])
              MasarkChip(label: s('acc.role_$r'), selected: _role == r, onTap: () => setState(() => _role = r)),
          ]),
          const SizedBox(height: Sp.s4),
          Text(s('acc.what'), style: T.h3(context)),
          const SizedBox(height: Sp.s2),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final x in _scopes)
              MasarkChip(
                label: s('acc.scope_$x'),
                icon: _share.contains(x) ? Icons.check_rounded : Icons.add_rounded,
                selected: _share.contains(x),
                onTap: () => setState(() => _share.contains(x) ? _share.remove(x) : _share.add(x)),
              ),
          ]),
          if (_role == 'parent' || _share.contains('results')) ...[
            const SizedBox(height: Sp.s3),
            Text(s('acc.${_role}_note'), style: T.small(context)),
          ],
          if (_error != null) ...[
            const SizedBox(height: Sp.s3),
            Text(_error!, style: T.small(context).copyWith(color: c.bad)),
          ],
          const SizedBox(height: Sp.s5),
          BrandButton(
              label: s('acc.make'),
              icon: Icons.key_rounded,
              loading: _busy,
              onPressed: _busy || _share.isEmpty ? null : _make),
        ] else ...[
          Container(
            padding: const EdgeInsets.symmetric(vertical: Sp.s5),
            alignment: Alignment.center,
            decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
            child: Directionality(
              textDirection: TextDirection.ltr,
              child: SelectableText(code, style: T.h1(context).copyWith(letterSpacing: 5)),
            ),
          ),
          const SizedBox(height: Sp.s3),
          Text(s('acc.code_text'), style: T.small(context)),
          Directionality(
            textDirection: TextDirection.ltr,
            child: Text(_url,
                textAlign: TextAlign.center, style: T.small(context).copyWith(color: c.accentStrong, height: 2)),
          ),
          const SizedBox(height: Sp.s4),
          BrandButton(
              label: _copied ? s('acc.copied') : s('acc.copy'),
              icon: _copied ? Icons.check_rounded : Icons.copy_rounded,
              onPressed: _copy),
        ],
      ]),
    );
  }
}
