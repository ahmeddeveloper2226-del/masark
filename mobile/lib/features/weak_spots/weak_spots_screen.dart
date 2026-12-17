import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/models.dart';
import '../../data/models/social.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart' show directionOf;
import '../../widgets/common.dart';
import '../../widgets/entrance.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/math_text.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';

/// Every question the student missed (in "Test yourself" or a review), per subject, to practise
/// until it is answered right twice in a row.
class WeakSpotsScreen extends ConsumerStatefulWidget {
  final String? enrollmentId; // open filtered on one subject
  const WeakSpotsScreen({super.key, this.enrollmentId});

  @override
  ConsumerState<WeakSpotsScreen> createState() => _WeakSpotsScreenState();
}

class _WeakSpotsScreenState extends ConsumerState<WeakSpotsScreen> {
  late String? _subject = widget.enrollmentId;

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final data = ref.watch(weakSpotsProvider);

    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          color: c.accent,
          onRefresh: () async {
            ref.invalidate(weakSpotsProvider);
            try {
              await ref.read(weakSpotsProvider.future);
            } catch (_) {}
          },
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6),
            children: [
              Row(children: [
                IconButton(
                    icon: Icon(Icons.arrow_back_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
                Expanded(child: Text(s('weak.title'), style: T.h1(context))),
              ]),
              Padding(
                padding: const EdgeInsets.fromLTRB(4, 0, 4, Sp.s4),
                child: Text(s('weak.sub'), style: T.muted(context)),
              ),
              ...data.when(
                loading: () => [for (int i = 0; i < 3; i++) const Padding(
                    padding: EdgeInsets.only(bottom: Sp.s3), child: SkeletonBox(height: 140, radius: Rd.lg))],
                error: (e, _) => [
                  StateCard(
                    icon: Icons.cloud_off_rounded,
                    title: s('home.load_error'),
                    text: e is ApiException && e.network ? s('common.offline') : s('common.error'),
                    actionLabel: s('common.retry'),
                    onAction: () => ref.invalidate(weakSpotsProvider),
                  ),
                ],
                data: (w) {
                  if (w.spots.isEmpty) {
                    return [StateCard(icon: Icons.verified_rounded, title: s('weak.empty_title'), text: s('weak.empty_text'))];
                  }
                  final spots = _subject == null ? w.spots : w.spots.where((x) => x.enrollmentId == _subject).toList();
                  return [
                    SizedBox(
                      height: 40,
                      child: ListView(scrollDirection: Axis.horizontal, children: [
                        MasarkChip(
                            label: '${s('weak.all')} · ${w.total}',
                            selected: _subject == null,
                            onTap: () => setState(() => _subject = null)),
                        for (final sub in w.subjects) ...[
                          const SizedBox(width: 8),
                          MasarkChip(
                            label: '${sub.subjectName} · ${sub.count}',
                            dot: Color(hexToArgb(sub.color)),
                            selected: _subject == sub.enrollmentId,
                            onTap: () => setState(() => _subject = sub.enrollmentId),
                          ),
                        ],
                      ]),
                    ),
                    const SizedBox(height: Sp.s4),
                    for (int i = 0; i < spots.length; i++)
                      Entrance(
                        key: ValueKey(spots[i].id),
                        index: i,
                        child: Padding(
                          padding: const EdgeInsets.only(bottom: Sp.s3),
                          child: _SpotCard(spot: spots[i], s: s),
                        ),
                      ),
                  ];
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SpotCard extends ConsumerWidget {
  final WeakSpot spot;
  final S s;
  const _SpotCard({required this.spot, required this.s});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    final color = Color(hexToArgb(spot.color));
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          TagPill(text: spot.subjectName, color: color, background: color.withAlpha(34)),
          const SizedBox(width: 6),
          Expanded(
            child: Text(spot.lectureTitle.isEmpty && spot.workKind.isNotEmpty ? s('aca.kind_${spot.workKind}') : spot.lectureTitle, style: T.tiny(context), maxLines: 1, overflow: TextOverflow.ellipsis),
          ),
          _Dots(hits: spot.hits, needed: spot.needed),
        ]),
        const SizedBox(height: Sp.s3),
        QuestionText(spot.question, textDirection: directionOf(spot.question, context), style: T.h3(context).copyWith(height: 1.5)),
        if (spot.feedback.isNotEmpty) ...[
          const SizedBox(height: Sp.s2),
          Container(
            padding: const EdgeInsets.all(Sp.s3),
            decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Icon(Icons.lightbulb_outline_rounded, size: 18, color: c.accentStrong),
              const SizedBox(width: Sp.s2),
              Expanded(child: MathText(spot.feedback, style: T.small(context).copyWith(color: c.ink700, height: 1.6))),
            ]),
          ),
        ],
        const SizedBox(height: Sp.s3),
        Row(children: [
          Expanded(
            flex: 3,
            child: BrandButton(
              label: s('weak.practice'),
              icon: Icons.fitness_center_rounded,
              small: true,
              onPressed: () => showModalBottomSheet<void>(
                context: context,
                isScrollControlled: true,
                backgroundColor: Colors.transparent,
                builder: (_) => _PracticeSheet(spot: spot),
              ),
            ),
          ),
          const SizedBox(width: Sp.s2),
          Expanded(
            flex: 2,
            child: BrandButton(
              label: s('weak.know'),
              small: true,
              kind: BrandButtonKind.ghost,
              onPressed: () => ref.read(socialProvider).weakDismiss(spot.id),
            ),
          ),
        ]),
      ]),
    );
  }
}

class _Dots extends StatelessWidget {
  final int hits, needed;
  const _Dots({required this.hits, required this.needed});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Row(mainAxisSize: MainAxisSize.min, children: [
      for (int i = 0; i < needed; i++)
        AnimatedContainer(
          duration: Motion.base,
          width: 10,
          height: 10,
          margin: const EdgeInsets.symmetric(horizontal: 2),
          decoration: BoxDecoration(color: i < hits ? c.good : c.recessed, shape: BoxShape.circle),
        ),
    ]);
  }
}

class _PracticeSheet extends ConsumerStatefulWidget {
  final WeakSpot spot;
  const _PracticeSheet({required this.spot});

  @override
  ConsumerState<_PracticeSheet> createState() => _PracticeSheetState();
}

class _PracticeSheetState extends ConsumerState<_PracticeSheet> {
  final _answer = TextEditingController();
  bool _busy = false;
  WeakAnswer? _result;
  late int _hits = widget.spot.hits;

  @override
  void dispose() {
    _answer.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final s = ref.read(stringsProvider);
    if (_answer.text.trim().isEmpty || _busy) return;
    setState(() => _busy = true);
    try {
      final r = await ref.read(socialProvider).weakAnswer(widget.spot.id, _answer.text.trim());
      HapticFeedback.mediumImpact();
      if (!mounted) return;
      setState(() {
        _result = r;
        _hits = r.hits;
      });
      if (!r.resolved) ref.invalidate(weakSpotsProvider);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(e is ApiException && e.network ? s('common.offline') : s('common.error'))));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final r = _result;
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: SheetShell(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          SheetHeader(icon: Icons.fitness_center_rounded, title: s('weak.practice'), subtitle: widget.spot.subjectName),
          const SizedBox(height: Sp.s3),
          Row(children: [
            Expanded(child: QuestionText(widget.spot.question, textDirection: directionOf(widget.spot.question, context), style: T.h3(context).copyWith(height: 1.5))),
            _Dots(hits: _hits, needed: widget.spot.needed),
          ]),
          const SizedBox(height: Sp.s3),
          if (r?.resolved == true)
            Container(
              padding: const EdgeInsets.all(Sp.s5),
              decoration: BoxDecoration(color: c.goodBg, borderRadius: BorderRadius.circular(Rd.md)),
              child: Column(children: [
                Icon(Icons.verified_rounded, size: 48, color: c.good),
                const SizedBox(height: Sp.s2),
                Text(s('weak.fixed'), style: T.h2(context).copyWith(color: c.good)),
                if (r!.points > 0) Text(s('rev.plus', {'n': '${r.points}'}), style: T.body(context)),
              ]),
            )
          else ...[
            TextField(
              controller: _answer,
              minLines: 2,
              maxLines: 6,
              decoration: InputDecoration(hintText: s('rev.answer_hint')),
            ),
            if (r != null) ...[
              const SizedBox(height: Sp.s3),
              Container(
                padding: const EdgeInsets.all(Sp.s3),
                decoration: BoxDecoration(
                    color: r.verdict == 'correct' ? c.goodBg : c.badBg, borderRadius: BorderRadius.circular(Rd.md)),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(r.verdict == 'correct' ? s('weak.one_more') : s('weak.again'),
                      style: T.h3(context).copyWith(color: r.verdict == 'correct' ? c.good : c.bad)),
                  if (r.feedback.isNotEmpty) ...[
                    const SizedBox(height: 4),
                    MathText(r.feedback, style: T.small(context).copyWith(color: c.ink700, height: 1.6)),
                  ],
                ]),
              ),
            ],
          ],
          const SizedBox(height: Sp.s4),
          if (r?.resolved == true)
            BrandButton(label: s('rev.close'), onPressed: () => Navigator.of(context).pop())
          else
            BrandButton(label: s('rev.check'), icon: Icons.check_rounded, loading: _busy, onPressed: _send),
        ]),
      ),
    );
  }
}
