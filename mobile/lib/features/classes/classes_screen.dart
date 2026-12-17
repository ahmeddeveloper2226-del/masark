import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/classes.dart';
import '../../data/models/models.dart' show hexToArgb;
import '../../data/models/study_help.dart' show markText;
import '../../state/class_providers.dart';
import '../../state/providers.dart';
import '../../widgets/async_page.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/sheet.dart';
import '../training/session_screen.dart';
import 'class_screen.dart';
import 'reports_screen.dart';
import 'work_screen.dart';

void openPage(BuildContext context, Widget page) =>
    Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));

void openTask(BuildContext context, AiTask t) => openPage(context,
    SessionScreen(topicId: t.topicId, topicName: t.topicName, kind: t.type == 'test' ? 'recheck' : 'training', taskId: t.id));

void showJoinSheet(BuildContext context) => showModalBottomSheet<void>(
    context: context, isScrollControlled: true, backgroundColor: Colors.transparent, builder: (_) => const JoinSheet());

/// "Thursday 18/12, 6:00 PM"
String whenText(DateTime d, S s) {
  final h = d.hour % 12 == 0 ? 12 : d.hour % 12;
  return '${relativeDay(toIso(d), s)}${s.isAr ? '،' : ','} $h:${d.minute.toString().padLeft(2, '0')} ${s(d.hour < 12 ? 'cls.am' : 'cls.pm')}';
}

/// All my classes: what to do now first, then the classes themselves.
class ClassesScreen extends ConsumerWidget {
  const ClassesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return AsyncPage<MyClasses>(
      title: s('cls.title'),
      subtitle: s('cls.sub'),
      value: ref.watch(myClassesProvider),
      reload: () => ref.invalidate(myClassesProvider),
      action: BrandButton(label: s('cls.join'), icon: Icons.group_add_rounded, onPressed: () => showJoinSheet(context)),
      builder: (m) => m.classes.isEmpty
          ? [StateCard(icon: Icons.school_rounded, title: s('cls.none'), text: s('cls.none_text'))]
          : [
              if (m.workNow.isNotEmpty || m.sessionsNow.isNotEmpty) ...[
                SectionTitle(s('cls.now')),
                for (final w in m.workNow) WorkCard(w),
                for (final t in m.sessionsNow) TaskCard(t),
              ],
              SectionTitle(s('cls.title')),
              for (final k in m.classes) _ClassCard(k),
              const SizedBox(height: Sp.s3),
              BrandButton(
                  label: s('cls.reports'),
                  icon: Icons.assignment_turned_in_outlined,
                  kind: BrandButtonKind.outline,
                  onPressed: () => openPage(context, const ReportsScreen())),
            ],
    );
  }
}

class _ClassCard extends StatelessWidget {
  final ClassInfo k;
  const _ClassCard(this.k);

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final color = Color(hexToArgb(k.color));
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s3),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        onTap: () => openPage(context, ClassScreen(id: k.id, name: k.name)),
        child: Row(children: [
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Wrap(spacing: 6, runSpacing: 6, children: [
                TagPill(text: k.subjectName, color: color, background: color.withAlpha(34)),
                if (k.group != null) TagPill(text: k.group!, color: c.ink700),
              ]),
              const SizedBox(height: Sp.s2),
              Text(k.name, style: T.h3(context)),
              Text(k.teacher, style: T.small(context)),
            ]),
          ),
          if (k.unread > 0)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
              decoration: BoxDecoration(color: c.bad, borderRadius: BorderRadius.circular(Rd.pill)),
              child: Text('${k.unread}', style: T.tiny(context).copyWith(color: Colors.white, fontWeight: FontWeight.w800)),
            ),
          Icon(Icons.chevron_right_rounded, color: c.ink500),
        ]),
      ),
    );
  }
}

/// A homework or an exam in a list.
class WorkCard extends ConsumerWidget {
  final WorkItem w;
  const WorkCard(this.w, {super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final color = Color(hexToArgb(w.color));
    final (String label, Color ink, Color bg) = switch (w.state) {
      'returned' => ('${markText(w.marks)}/${markText(w.total)}', c.good, c.goodBg),
      'submitted' => (s('cls.st_submitted'), c.ink700, c.recessed),
      'missed' => (s('cls.st_missed'), c.bad, c.badBg),
      'waiting' => (s('cls.st_waiting'), c.ink700, c.recessed),
      'doing' => (s('cls.st_doing'), c.accentStrong, c.recessed),
      _ => w.late ? (s('cls.st_late'), c.bad, c.badBg) : (s('cls.st_todo'), c.accentStrong, c.recessed),
    };
    final time = switch (w.state) {
      'waiting' when w.startsAt != null => s('cls.starts', {'d': whenText(w.startsAt!, s)}),
      'todo' || 'doing' when w.dueAt != null => s('cls.due', {'d': whenText(w.dueAt!, s)}),
      _ => null,
    };
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s3),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        onTap: () => openPage(context, WorkScreen(id: w.id, title: w.title)),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(w.isExam ? Icons.timer_outlined : Icons.edit_note_rounded, color: color, size: 26),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(w.title, style: T.h3(context).copyWith(height: 1.4)),
              Text('${s(w.isExam ? 'cls.exam' : 'cls.homework')} · ${w.subjectName} · ${w.count > 0 ? s('cls.count', {'n': '${w.count}'}) : s('cls.file')}',
                  style: T.small(context)),
              if (time != null)
                Text(time,
                    style: T.small(context).copyWith(color: w.late ? c.bad : c.ink700, fontWeight: FontWeight.w700)),
            ]),
          ),
          const SizedBox(width: Sp.s2),
          TagPill(text: label, color: ink, background: bg),
        ]),
      ),
    );
  }
}

/// A session the teacher set up.
class TaskCard extends ConsumerWidget {
  final AiTask t;
  const TaskCard(this.t, {super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final done = t.status == 'done';
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s3),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        onTap: t.open || done ? () => openTask(context, t) : null,
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(Icons.auto_awesome_rounded, color: c.accentStrong, size: 24),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(t.topicName, style: T.h3(context).copyWith(height: 1.4)),
              Text(t.school.isEmpty ? s('cls.task_${t.type}') : '${s('cls.task_${t.type}')} · ${s('cls.from_school', {'n': t.school})}', style: T.small(context)),
              if (t.objective.isNotEmpty) Text(t.objective, style: T.small(context).copyWith(color: c.ink700)),
              if (t.state == 'waiting' && t.startsAt != null)
                Text(s('cls.starts', {'d': whenText(t.startsAt!, s)}), style: T.small(context).copyWith(fontWeight: FontWeight.w700))
              else if (t.open && t.dueAt != null)
                Text(s('cls.due', {'d': whenText(t.dueAt!, s)}), style: T.small(context).copyWith(fontWeight: FontWeight.w700)),
            ]),
          ),
          const SizedBox(width: Sp.s2),
          if (done)
            TagPill(text: '${((t.score ?? 0) * 100).round()}%', color: c.good, background: c.goodBg)
          else if (!t.open)
            TagPill(text: s(t.state == 'waiting' ? 'cls.st_waiting' : 'cls.st_missed'), color: c.ink700)
          else
            TagPill(text: s(t.status == 'open' ? 'tr.continue' : 'cls.st_todo'), color: c.accentStrong),
        ]),
      ),
    );
  }
}

/// On Home: what teachers are waiting for. Without a class: one quiet line to join one.
class TeacherHomeCard extends ConsumerWidget {
  const TeacherHomeCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final m = ref.watch(myClassesProvider).valueOrNull;
    if (m == null) return const SizedBox.shrink();
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final work = m.workNow, tasks = m.sessionsNow;
    final line = m.classes.isEmpty
        ? s('cls.home_join')
        : work.isEmpty && tasks.isEmpty
            ? s('cls.home_free')
            : [
                if (work.isNotEmpty) s('cls.home_work', {'n': '${work.length}'}),
                if (tasks.isNotEmpty) s('cls.home_tasks', {'n': '${tasks.length}'}),
              ].join(' · ');
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s3),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        onTap: () => openPage(context, const ClassesScreen()),
        child: Row(children: [
          Icon(Icons.school_rounded, color: c.accentStrong, size: 26),
          const SizedBox(width: Sp.s3),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s('cls.title'), style: T.h3(context)),
              Text(line, style: T.small(context).copyWith(height: 1.5)),
              if (work.isNotEmpty && work.first.dueAt != null)
                Text('${work.first.title}: ${s('cls.due', {'d': whenText(work.first.dueAt!, s)})}',
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: T.small(context).copyWith(fontWeight: FontWeight.w700, color: work.first.late ? c.bad : c.ink900)),
            ]),
          ),
          if (m.unread > 0)
            Padding(
              padding: const EdgeInsetsDirectional.only(start: Sp.s2),
              child: TagPill(text: s('cls.unread', {'n': '${m.unread}'}), color: c.bad, background: c.badBg),
            ),
          Icon(Icons.chevron_right_rounded, color: c.ink500),
        ]),
      ),
    );
  }
}

/// Teacher ID -> choose the class -> see what will be shared -> join.
class JoinSheet extends ConsumerStatefulWidget {
  const JoinSheet({super.key});

  @override
  ConsumerState<JoinSheet> createState() => _JoinSheetState();
}

class _JoinSheetState extends ConsumerState<JoinSheet> {
  final _code = TextEditingController();
  String? _teacher, _error;
  List<ClassInfo> _classes = const [];
  ClassInfo? _chosen;
  bool _busy = false;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _do(Future<void> Function() work, {String notFound = 'common.error'}) async {
    final s = ref.read(stringsProvider);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await work();
    } catch (e) {
      if (mounted) {
        setState(() => _error = e is ApiException && e.network
            ? s('common.offline')
            : e is ApiException && e.status == 404
                ? s(notFound)
                : e is ApiException && e.status == 409
                    ? s('cls.closed')
                    : s('common.error'));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _find() => _do(() async {
        final (name, classes) = await ref.read(classActionsProvider).find(_code.text);
        if (!mounted) return;
        setState(() {
          _teacher = name;
          _classes = classes;
          _chosen = classes.where((c) => !c.joined).length == 1 ? classes.firstWhere((c) => !c.joined) : null;
        });
      }, notFound: 'cls.wrong_id');

  Future<void> _join() => _do(() async {
        await ref.read(classActionsProvider).join(_chosen!.id, _code.text);
        HapticFeedback.mediumImpact();
        if (!mounted) return;
        final s = ref.read(stringsProvider), m = ScaffoldMessenger.of(context);
        Navigator.of(context).pop();
        m.showSnackBar(SnackBar(content: Text(s('cls.joined', {'name': _chosen!.name}))));
      });

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final found = _teacher != null;
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: SheetShell(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          SheetHeader(icon: Icons.group_add_rounded, title: found ? _teacher! : s('cls.join'), subtitle: found ? s('cls.pick') : null),
          const SizedBox(height: Sp.s4),
          if (!found) ...[
            Text(s('cls.id_text'), style: T.body(context).copyWith(height: 1.6)),
            const SizedBox(height: Sp.s3),
            Directionality(
              textDirection: TextDirection.ltr,
              child: TextField(
                controller: _code,
                autofocus: true,
                textAlign: TextAlign.center,
                textCapitalization: TextCapitalization.characters,
                maxLength: 8,
                style: T.h1(context).copyWith(letterSpacing: 6),
                decoration: const InputDecoration(hintText: 'ABC234', counterText: ''),
                onChanged: (_) => setState(() {}),
              ),
            ),
          ] else ...[
            if (_classes.isEmpty) Text(s('cls.no_open'), style: T.body(context)),
            for (final k in _classes)
              Padding(
                padding: const EdgeInsets.only(bottom: Sp.s2),
                child: Material(
                  color: _chosen?.id == k.id ? c.recessed : Colors.transparent,
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(Rd.md),
                      side: BorderSide(color: _chosen?.id == k.id ? c.accent : c.border, width: 1.5)),
                  child: ListTile(
                    enabled: !k.joined,
                    onTap: () => setState(() => _chosen = k),
                    title: Text(k.name, style: T.h3(context)),
                    subtitle: Text(k.joined ? s('cls.already') : k.subjectName, style: T.small(context)),
                    trailing: _chosen?.id == k.id ? Icon(Icons.check_circle_rounded, color: c.accentStrong) : null,
                  ),
                ),
              ),
            if (_chosen != null) ...[
              const SizedBox(height: Sp.s2),
              Container(
                padding: const EdgeInsets.all(Sp.s3),
                decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
                child: Text(s('cls.consent', {'t': _teacher!, 's': _chosen!.subjectName}), style: T.small(context).copyWith(color: c.ink700, height: 1.7)),
              ),
            ],
          ],
          if (_error != null) ...[
            const SizedBox(height: Sp.s3),
            Text(_error!, style: T.small(context).copyWith(color: c.bad, fontWeight: FontWeight.w700)),
          ],
          const SizedBox(height: Sp.s5),
          if (!found)
            BrandButton(label: s('cls.find'), icon: Icons.search_rounded, loading: _busy, onPressed: _busy || _code.text.trim().length < 6 ? null : _find)
          else
            BrandButton(label: s('cls.join_this'), icon: Icons.check_rounded, loading: _busy, onPressed: _busy || _chosen == null ? null : _join),
        ]),
      ),
    );
  }
}
