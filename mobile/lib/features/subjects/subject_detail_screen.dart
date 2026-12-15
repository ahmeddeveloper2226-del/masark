import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../data/models/social.dart';
import '../weak_spots/weak_spots_screen.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/pressable.dart';
import '../../widgets/skeleton_box.dart';
import '../home/add_lecture_sheet.dart';
import '../lecture_tools/lecture_tools.dart';
import '../tools/calculator_screen.dart';
import '../tools/web_tool_screen.dart';
import '../homework/homework_screen.dart';
import '../papers/papers_screen.dart';
import 'add_subject_screen.dart';
import 'subject_utils.dart';
import 'topic_picker.dart';

/// One subject: its schedule, and every lecture with its two tasks (watch / homework).
class SubjectDetailScreen extends ConsumerWidget {
  final String subjectId;
  const SubjectDetailScreen({super.key, required this.subjectId});

  Future<void> _confirmDelete(BuildContext context, WidgetRef ref, Subject subject) async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('subj.delete_subject')),
        content: Text(s('subj.delete_subject_text')),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('common.delete'))),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(actionsProvider).deleteSubject(subject.id);
      if (context.mounted) Navigator.of(context).pop();
    } catch (_) {
      if (context.mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('common.error'))));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final subjects = ref.watch(subjectsProvider).valueOrNull ?? const <Subject>[];
    final matches = subjects.where((e) => e.id == subjectId);
    final subject = matches.isEmpty ? null : matches.first;
    final lectures = ref.watch(subjectLecturesProvider(subjectId));

    if (subject == null) {
      // deleted, or the list is still loading
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    final color = Color(hexToArgb(subject.color));

    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s7),
          children: [
            Row(children: [
              IconButton(icon: Icon(Icons.arrow_back_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
              Expanded(child: Text(subject.name, style: T.h1(context))),
              PopupMenuButton<String>(
                icon: Icon(Icons.more_vert_rounded, color: c.ink700),
                onSelected: (v) {
                  if (v == 'edit') {
                    Navigator.of(context).push(MaterialPageRoute(builder: (_) => AddSubjectScreen(editing: subject)));
                  } else if (v == 'delete') {
                    _confirmDelete(context, ref, subject);
                  }
                },
                itemBuilder: (_) => [
                  PopupMenuItem(value: 'edit', child: Text(s('subj.schedule_edit'))),
                  PopupMenuItem(value: 'delete', child: Text(s('subj.delete_subject'))),
                ],
              ),
            ]),
            GlassCard(
              child: Row(children: [
                Container(width: 8, height: 54, decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(Rd.pill))),
                const SizedBox(width: Sp.s4),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(scheduleSummary(subject, s), style: T.body(context)),
                    const SizedBox(height: 2),
                    Text(s('home.lectures_done', {'done': '${subject.completed}', 'total': '${subject.total}'}),
                        style: T.small(context)),
                  ]),
                ),
              ]),
            ),
            const SizedBox(height: Sp.s4),
            BrandButton(
              label: s('lec.sheet_title'),
              icon: Icons.add_rounded,
              onPressed: () => showAddLectureSheet(context, enrollmentId: subject.id, subjectName: subject.name),
            ),
            const SizedBox(height: Sp.s3),
            // this subject's weak spots (questions missed in tests / reviews), when there are any
            Builder(builder: (context) {
              final n = (ref.watch(weakSpotsProvider).valueOrNull?.subjects ?? const <WeakSubject>[])
                  .where((w) => w.enrollmentId == subject.id)
                  .fold<int>(0, (a, w) => a + w.count);
              if (n == 0) return const SizedBox.shrink();
              return Padding(
                padding: const EdgeInsets.only(bottom: Sp.s3),
                child: BrandButton(
                  label: s('weak.count', {'n': '$n'}),
                  icon: Icons.track_changes_rounded,
                  kind: BrandButtonKind.outline,
                  small: true,
                  onPressed: () => Navigator.of(context)
                      .push(MaterialPageRoute(builder: (_) => WeakSpotsScreen(enrollmentId: subject.id))),
                ),
              );
            }),
            Row(children: [
              Expanded(
                child: BrandButton(
                  label: s('tools.ask'),
                  icon: Icons.auto_awesome,
                  kind: BrandButtonKind.ghost,
                  small: true,
                  onPressed: () {
                    ref.read(coachSubjectRequestProvider.notifier).state = subject.slug;
                    ref.read(tabRequestProvider.notifier).state = 3;
                    Navigator.of(context).popUntil((r) => r.isFirst);
                  },
                ),
              ),
              // the subject's interactive tool, like the website (catalog `tool`)
              if (subject.slug == 'math' || subject.slug == 'biology' || subject.slug == 'geography') ...[
                const SizedBox(width: Sp.s2),
                Expanded(
                  child: BrandButton(
                    label: subject.slug == 'math'
                        ? s('tools.calculator')
                        : (subject.slug == 'biology' ? s('tools.skeleton') : s('tools.map')),
                    icon: subject.slug == 'math'
                        ? Icons.calculate_outlined
                        : (subject.slug == 'biology' ? Icons.accessibility_new_rounded : Icons.public_rounded),
                    kind: BrandButtonKind.ghost,
                    small: true,
                    onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                      builder: (_) => subject.slug == 'math'
                          ? const CalculatorScreen()
                          : WebToolScreen(tool: subject.slug == 'biology' ? WebTool.skeleton : WebTool.geomap),
                    )),
                  ),
                ),
              ],
            ]),
            SectionTitle(s('subj.lectures')),
            ...lectures.when(
              loading: () => const [SkeletonBox(height: 110, radius: Rd.lg), SizedBox(height: Sp.s3), SkeletonBox(height: 110, radius: Rd.lg)],
              error: (e, _) => [
                StateCard(
                  icon: Icons.cloud_off_rounded,
                  title: s('home.load_error'),
                  text: (e is ApiException && e.network) ? s('common.offline') : s('common.error'),
                  actionLabel: s('common.retry'),
                  onAction: () => ref.invalidate(subjectLecturesProvider(subjectId)),
                ),
              ],
              data: (list) {
                if (list.isEmpty) {
                  return [StateCard(icon: Icons.video_library_outlined, title: s('subj.no_lectures'))];
                }
                final sorted = [...list]..sort((a, b) {
                    final d = (b.lectureDate ?? '').compareTo(a.lectureDate ?? '');
                    return d != 0 ? d : b.number.compareTo(a.number);
                  });
                return [
                  for (final l in sorted)
                    Padding(
                      padding: const EdgeInsets.only(bottom: Sp.s3),
                      child: _LectureCard(lecture: l, subject: subject),
                    ),
                ];
              },
            ),
          ],
        ),
      ),
    );
  }
}

class _LectureCard extends ConsumerWidget {
  final Lecture lecture;
  final Subject subject;
  const _LectureCard({required this.lecture, required this.subject});

  Future<void> _flag(BuildContext context, WidgetRef ref, {bool? watch, bool? homework}) async {
    final s = ref.read(stringsProvider);
    try {
      await ref.read(actionsProvider).setLectureFlag(subject.id, lecture.id, watch: watch, homework: homework);
    } catch (_) {
      if (context.mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('common.error'))));
    }
  }

  Future<void> _delete(BuildContext context, WidgetRef ref) async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('subj.delete_lecture')),
        content: Text(lecture.title),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('common.delete'))),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(actionsProvider).deleteLecture(subject.id, lecture.id);
    } catch (_) {
      if (context.mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('common.error'))));
    }
  }

  Future<void> _editLesson(BuildContext context, WidgetRef ref) async {
    final s = ref.read(stringsProvider);
    final ctl = TextEditingController(text: lecture.lessonName ?? '');
    final name = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('lec.edit_lesson')),
        content: TextField(
          controller: ctl,
          autofocus: true,
          maxLength: 120,
          decoration: InputDecoration(hintText: s('lec.lesson_hint')),
          onSubmitted: (v) => Navigator.of(ctx).pop(v),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(ctl.text), child: Text(s('common.save'))),
        ],
      ),
    );
    if (name == null || name.trim() == (lecture.lessonName ?? '')) return;
    try {
      await ref.read(actionsProvider).setLessonName(subject.id, lecture.id, name);
    } catch (_) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('common.error'))));
      }
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final due = lecture.isCompleted ? '' : dueText(lecture.homeworkDue, lecture.isOverdue, s);

    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      radius: 24,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(children: [
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Wrap(spacing: 6, runSpacing: 4, children: [
                  TagPill(text: s(lecture.offline ? 'home.slot_offline' : 'home.slot_online')),
                  if (lecture.lectureDate != null) TagPill(text: relativeDay(lecture.lectureDate!, s)),
                  if (lecture.isCompleted) TagPill(text: s('common.done'), color: c.good, background: c.goodBg),
                ]),
                const SizedBox(height: 6),
                // "Lecture 3 · lesson name": tap to add / change the lesson name (the number stays)
                InkWell(
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => _editLesson(context, ref),
                  child: Row(mainAxisSize: MainAxisSize.min, children: [
                    Flexible(child: Text(lecture.title, style: T.h3(context))),
                    const SizedBox(width: 6),
                    Icon(Icons.edit_rounded, size: 16, color: c.ink300),
                  ]),
                ),
                if ((lecture.lessonName ?? '').isEmpty)
                  GestureDetector(
                    onTap: () => _editLesson(context, ref),
                    child: Text('+ ${s('lec.add_lesson')}',
                        style: T.tiny(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
                  ),
                if (due.isNotEmpty) Text(due, style: T.tiny(context).copyWith(color: lecture.isOverdue ? c.bad : c.ink500)),
                const SizedBox(height: 6),
                // its topics in the curriculum: results from this lecture count for them
                InkWell(
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => showTopicPicker(context, lecture),
                  child: lecture.topics.isEmpty
                      ? Text('+ ${s('topic.add')}',
                          style: T.tiny(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800))
                      : Wrap(spacing: 6, runSpacing: 4, children: [
                          for (final t in lecture.topics)
                            TagPill(text: t.name, color: c.ink700, background: c.recessed),
                        ]),
                ),
              ]),
            ),
            if ((lecture.url ?? '').isNotEmpty)
              IconButton(
                icon: Icon(Icons.open_in_new_rounded, color: c.accentStrong),
                onPressed: () async {
                  final uri = Uri.tryParse(lecture.url!.startsWith('http') ? lecture.url! : 'https://${lecture.url}');
                  if (uri != null) {
                    try {
                      await launchUrl(uri, mode: LaunchMode.externalApplication);
                    } catch (_) {}
                  }
                },
              ),
            IconButton(icon: Icon(Icons.delete_outline_rounded, color: c.ink300), onPressed: () => _delete(context, ref)),
          ]),
          const SizedBox(height: Sp.s3),
          // the whole lecture: done = watched (online) + homework, in one tap
          _LectureDoneButton(
            done: lecture.isCompleted,
            label: lecture.isCompleted ? s('lec.done') : s('lec.mark_done'),
            onTap: () async {
              HapticFeedback.mediumImpact();
              try {
                await ref.read(actionsProvider).setLectureDone(subject.id, lecture, !lecture.isCompleted);
                if (!lecture.isCompleted && context.mounted) {
                  ScaffoldMessenger.of(context)
                    ..hideCurrentSnackBar()
                    ..showSnackBar(SnackBar(content: Text(s('home.done_toast')), duration: const Duration(seconds: 2)));
                }
              } catch (_) {
                if (context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('common.error'))));
                }
              }
            },
          ),
          const SizedBox(height: Sp.s3),
          Wrap(spacing: 8, runSpacing: 8, children: [
            if (!lecture.offline)
              MasarkChip(
                label: s('subj.watched'),
                icon: Icons.play_circle_outline_rounded,
                selected: lecture.watchDone == true,
                onTap: () => _flag(context, ref, watch: !(lecture.watchDone == true)),
              ),
            MasarkChip(
              label: s('subj.hw_done'),
              icon: Icons.edit_note_rounded,
              selected: lecture.homeworkDone,
              onTap: () => _flag(context, ref, homework: !lecture.homeworkDone),
            ),
            if (!lecture.homeworkDone || lecture.homeworkStatus == 'checked')
              HomeworkStatusChip(
                  enrollmentId: subject.id,
                  lectureId: lecture.id,
                  title: lecture.title,
                  status: lecture.homeworkStatus,
                  score: lecture.homeworkScore),
            if (lecture.homeworkDone && lecture.homeworkStatus != 'checked')
              MasarkChip(
                  label: s('hw.add_marked'),
                  icon: Icons.add_a_photo_outlined,
                  onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(
                      builder: (_) => AddPaperScreen(enrollmentId: subject.id, lectureId: lecture.id, kind: 'homework')))),
          ]),
          const SizedBox(height: Sp.s3),
          // a finished lecture with nothing of the student's own cannot be reviewed: say how to fix it
          if (lecture.isCompleted && !lecture.hasNotes && !lecture.hasExplain) ...[
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Icon(Icons.info_outline_rounded, size: 16, color: c.accentStrong),
              const SizedBox(width: 6),
              Expanded(child: Text(s('lec.review_hint'), style: T.tiny(context).copyWith(height: 1.5))),
            ]),
            const SizedBox(height: Sp.s2),
          ],
          LectureToolButtons(
            enrollmentId: subject.id,
            lecture: lecture,
            notesLabel: s('lt.notes_btn'),
            explainLabel: s('lt.explain_btn'),
          ),
        ],
      ),
    );
  }
}

/// Big "Mark lecture done" button; when done it turns into a green "Lecture done ✓" pill (tap to undo).
class _LectureDoneButton extends StatelessWidget {
  final bool done;
  final String label;
  final VoidCallback onTap;
  const _LectureDoneButton({required this.done, required this.label, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return PressableScale(
      onTap: onTap,
      child: AnimatedContainer(
        duration: Motion.base,
        curve: Motion.easeOut,
        height: 44,
        decoration: BoxDecoration(
          gradient: done ? null : c.gradientBrand,
          color: done ? c.goodBg : null,
          borderRadius: BorderRadius.circular(Rd.pill),
          border: Border.all(color: done ? c.good.withAlpha(110) : Colors.transparent, width: 1.5),
        ),
        child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
          AnimatedSwitcher(
            duration: Motion.base,
            transitionBuilder: (child, a) => ScaleTransition(scale: a, child: child),
            child: Icon(
              done ? Icons.check_circle_rounded : Icons.task_alt_rounded,
              key: ValueKey(done),
              size: 20,
              color: done ? c.good : Colors.white,
            ),
          ),
          const SizedBox(width: Sp.s2),
          Text(label, style: T.small(context).copyWith(color: done ? c.good : Colors.white, fontWeight: FontWeight.w800)),
        ]),
      ),
    );
  }
}
