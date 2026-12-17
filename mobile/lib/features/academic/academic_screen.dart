import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/academic.dart';
import '../../data/models/models.dart';
import '../../state/academic_providers.dart';
import '../../state/providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/entrance.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/skeleton_box.dart';
import '../reports/my_report_screen.dart';
import '../training/session_screen.dart';
import 'study_help_row.dart';

/// The continuous academic profile: level per subject, what needs work (with its evidence and how it
/// developed), what got fixed, and the latest results with their source.
class AcademicScreen extends ConsumerWidget {
  const AcademicScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final data = ref.watch(academicProvider);
    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          color: c.accent,
          onRefresh: () async {
            ref.invalidate(academicProvider);
            try {
              await ref.read(academicProvider.future);
            } catch (_) {}
          },
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6),
            children: [
              Row(children: [
                IconButton(
                    icon: Icon(Icons.arrow_back_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
                Expanded(child: Text(s('aca.title'), style: T.h1(context))),
              ]),
              Padding(
                padding: const EdgeInsets.fromLTRB(4, 0, 4, Sp.s2),
                child: Text(s('aca.sub'), style: T.muted(context)),
              ),
              ...data.when(
                loading: () => [
                  for (int i = 0; i < 3; i++)
                    const Padding(padding: EdgeInsets.only(top: Sp.s3), child: SkeletonBox(height: 120, radius: Rd.lg)),
                ],
                error: (e, _) => [
                  StateCard(
                    icon: Icons.cloud_off_rounded,
                    title: s('home.load_error'),
                    text: e is ApiException && e.network ? s('common.offline') : s('common.error'),
                    actionLabel: s('common.retry'),
                    onAction: () => ref.invalidate(academicProvider),
                  ),
                ],
                data: (p) => p.isEmpty
                    ? [
                        const StudyHelpRow(),
                        const SizedBox(height: Sp.s4),
                        StateCard(icon: Icons.insights_rounded, title: s('aca.empty_title'), text: s('aca.empty_text')),
                      ]
                    : _content(context, p, s),
              ),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _content(BuildContext context, AcademicProfile p, S s) {
    final c = context.c;
    int i = 0;
    Widget card(Widget child) => Entrance(
        index: i++,
        child: Padding(
          padding: const EdgeInsets.only(bottom: Sp.s3),
          child: GlassCard(padding: const EdgeInsets.all(Sp.s4), child: child),
        ));
    return [
      const StudyHelpRow(),
      const SizedBox(height: Sp.s3),
      GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const MyReportScreen())),
        child: Row(children: [
          Icon(Icons.summarize_outlined, color: c.accentStrong),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s('rep.title'), style: T.h3(context)),
              Text(s('rep.sub'), style: T.small(context)),
            ]),
          ),
        ]),
      ),
      if (p.subjects.isNotEmpty) ...[
        SectionTitle(s('aca.subjects')),
        card(Column(children: [
          for (int k = 0; k < p.subjects.length; k++) ...[
            if (k > 0) const SizedBox(height: Sp.s4),
            _SubjectRow(subject: p.subjects[k], s: s),
          ],
        ])),
      ],
      SectionTitle(s('aca.needs_work')),
      if (p.needsWork.isEmpty) card(Text(s('aca.nothing_weak'), style: T.body(context))),
      for (final t in p.needsWork) card(_TopicBlock(topic: t, s: s, train: true)),
      if (p.resolved.isNotEmpty) ...[
        SectionTitle(s('aca.fixed')),
        for (final t in p.resolved) card(_TopicBlock(topic: t, s: s)),
      ],
      if (p.recent.isNotEmpty) ...[
        SectionTitle(s('aca.results')),
        card(Column(children: [
          for (int k = 0; k < p.recent.length; k++) ...[
            if (k > 0) Divider(color: c.border, height: Sp.s5),
            _ResultRow(a: p.recent[k], s: s),
          ],
        ])),
      ],
    ];
  }
}

class _Bar extends StatelessWidget {
  final double value;
  final Color color;
  const _Bar({required this.value, required this.color});

  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(Rd.pill),
        child: LinearProgressIndicator(
            value: value.clamp(0, 1), minHeight: 8, color: color, backgroundColor: context.c.recessed),
      );
}

class _SubjectRow extends StatelessWidget {
  final SubjectLevel subject;
  final S s;
  const _SubjectRow({required this.subject, required this.s});

  @override
  Widget build(BuildContext context) {
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Row(children: [
        Expanded(child: Text(subject.name, style: T.h3(context))),
        Text('${(subject.level * 100).round()}%', style: T.h3(context)),
      ]),
      const SizedBox(height: 6),
      _Bar(value: subject.level, color: Color(hexToArgb(subject.color))),
      const SizedBox(height: 6),
      Text(
        [
          s('aca.topics_n', {'n': '${subject.topics}'}),
          if (subject.needsWork > 0) s('aca.weak_n', {'n': '${subject.needsWork}'}),
        ].join(' · '),
        style: T.tiny(context),
      ),
    ]);
  }
}

/// Status = icon + word (never colour alone).
(IconData, Color, Color) _look(String status, MasarkColors c) => switch (status) {
      'recurring' => (Icons.replay_rounded, c.bad, c.badBg),
      'weak' => (Icons.trending_down_rounded, c.bad, c.badBg),
      'improving' => (Icons.trending_up_rounded, c.accentStrong, c.recessed),
      'resolved' => (Icons.verified_rounded, c.good, c.goodBg),
      'strong' => (Icons.star_rounded, c.good, c.goodBg),
      _ => (Icons.check_rounded, c.ink700, c.recessed),
    };

class StatusPill extends StatelessWidget {
  final String status;
  final S s;
  const StatusPill({super.key, required this.status, required this.s});

  @override
  Widget build(BuildContext context) {
    final (icon, fg, bg) = _look(status, context.c);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(Rd.pill)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(icon, size: 14, color: fg),
        const SizedBox(width: 4),
        Text(s('aca.st_$status'), style: T.tiny(context).copyWith(color: fg, fontWeight: FontWeight.w800)),
      ]),
    );
  }
}

class _TopicBlock extends StatelessWidget {
  final TopicState topic;
  final S s;
  final bool train;
  const _TopicBlock({required this.topic, required this.s, this.train = false});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final color = Color(hexToArgb(topic.color));
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Wrap(spacing: 6, runSpacing: 6, alignment: WrapAlignment.spaceBetween, children: [
        TagPill(text: topic.subjectName, color: color, background: color.withAlpha(34)),
        StatusPill(status: topic.status, s: s),
      ]),
      const SizedBox(height: Sp.s2),
      Text(topic.name, style: T.h3(context).copyWith(height: 1.4)),
      const SizedBox(height: Sp.s3),
      _Bar(value: topic.estimate, color: color),
      const SizedBox(height: 6),
      Text(
        [
          '${(topic.estimate * 100).round()}%',
          s('aca.answers_n', {'n': '${topic.count}'}),
          if (topic.confidence == 'low') s('aca.low_data'),
          if (topic.teacherVerified) s('aca.teacher_ok'),
        ].join(' · '),
        style: T.tiny(context),
      ),
      if (topic.history.length > 1) ...[
        const SizedBox(height: Sp.s3),
        Text(s('aca.history'), style: T.tiny(context).copyWith(fontWeight: FontWeight.w800, color: c.ink700)),
        const SizedBox(height: 4),
        Text(
          [for (final h in topic.history) '${s('aca.st_${h.status}')} ${_day(h.at)}'.trim()]
              .join(s.isAr ? '  ←  ' : '  →  '),
          style: T.tiny(context).copyWith(height: 1.7),
        ),
      ],
      if (train) ...[
        const SizedBox(height: Sp.s3),
        BrandButton(
            label: s('tr.train_this'),
            icon: Icons.fitness_center_rounded,
            kind: BrandButtonKind.ghost,
            small: true,
            onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(
                builder: (_) => SessionScreen(topicId: topic.id, topicName: topic.name, kind: 'training')))),
      ],
    ]);
  }

  String _day(DateTime? d) => d == null ? '' : '(${d.day}/${d.month})';
}

class _ResultRow extends StatelessWidget {
  final AssessmentSummary a;
  final S s;
  const _ResultRow({required this.a, required this.s});

  @override
  Widget build(BuildContext context) {
    return Row(children: [
      Expanded(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('${a.subjectName} · ${a.title}', style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 2),
          Text(
            [
              s('aca.kind_${a.kind}'),
              s('aca.src_${a.source}'),
              if (a.at != null) relativeDay(toIso(a.at!), s),
            ].join(' · '),
            style: T.tiny(context),
          ),
        ]),
      ),
      const SizedBox(width: Sp.s3),
      Directionality(textDirection: TextDirection.ltr, child: Text(a.result, style: T.h3(context))),
    ]);
  }
}
