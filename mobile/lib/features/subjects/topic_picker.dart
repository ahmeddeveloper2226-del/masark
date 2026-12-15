import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/academic.dart';
import '../../data/models/models.dart';
import '../../state/academic_providers.dart';
import '../../state/providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/common.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';

/// The topics of a lecture, saved straight away.
void showTopicPicker(BuildContext context, Lecture lecture) => showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => _TopicPicker(
          slug: lecture.subjectSlug,
          text: lecture.lessonName ?? '',
          subtitle: lecture.title,
          initial: lecture.topics,
          save: (ref, picked) => ref
              .read(actionsProvider)
              .setLectureTopics(lecture.enrollmentId, lecture.id, [for (final t in picked) t.id])),
    );

/// Choose topics for something else (a question of a paper). null = closed without choosing.
Future<List<TopicRef>?> pickTopics(BuildContext context,
        {required String slug, required String text, required List<TopicRef> initial, int max = 3}) =>
    showModalBottomSheet<List<TopicRef>>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => _TopicPicker(
          slug: slug,
          text: text.length > 120 ? text.substring(0, 120) : text,
          subtitle: text,
          initial: initial,
          max: max),
    );

final _alef = RegExp('[أإآ]');
final _marks = RegExp('[ً-ٟـ]');

/// Arabic letters that are typed interchangeably count as the same when searching.
String foldForSearch(String v) =>
    v.toLowerCase().replaceAll(_alef, 'ا').replaceAll('ة', 'ه').replaceAll('ى', 'ي').replaceAll(_marks, '').trim();

/// Choose what the lecture is about, from the subject's curriculum tree (or type your own topic).
class _TopicPicker extends ConsumerStatefulWidget {
  final String slug, text, subtitle;
  final List<TopicRef> initial;
  final int? max;
  final Future<void> Function(WidgetRef ref, List<TopicRef> picked)? save;
  const _TopicPicker(
      {required this.slug, required this.text, required this.subtitle, required this.initial, this.max, this.save});

  @override
  ConsumerState<_TopicPicker> createState() => _TopicPickerState();
}

class _TopicPickerState extends ConsumerState<_TopicPicker> {
  late final Map<String, String> _picked = {for (final t in widget.initial) t.id: t.name};
  final _search = TextEditingController();
  bool _busy = false;
  String? _note; // shown inside the sheet (a snack bar would be hidden behind it)

  (String, String) get _key => (widget.slug, widget.text);

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _failed(Object e) {
    final s = ref.read(stringsProvider);
    if (mounted) setState(() => _note = e is ApiException && e.network ? s('common.offline') : s('common.error'));
  }

  void _toggle(CurriculumTopic t, int max) {
    setState(() {
      _note = null;
      if (_picked.containsKey(t.id)) {
        _picked.remove(t.id);
      } else if (_picked.length < max) {
        _picked[t.id] = t.name;
      } else {
        _note = ref.read(stringsProvider)('topic.max', {'n': '$max'});
      }
    });
  }

  Future<void> _addOwn(int max) async {
    final name = _search.text.trim();
    if (name.length < 2 || _busy) return;
    setState(() => _busy = true);
    try {
      final t = await ref.read(academicActionsProvider).addTopic(widget.slug, name);
      if (!mounted) return;
      _search.clear();
      _toggle(t, max);
      ref.invalidate(curriculumProvider(_key));
    } catch (e) {
      _failed(e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save() async {
    setState(() => _busy = true);
    try {
      final picked = [for (final e in _picked.entries) TopicRef(e.key, e.value)];
      await widget.save?.call(ref, picked);
      if (mounted) Navigator.of(context).pop(widget.save == null ? picked : null);
    } catch (e) {
      _failed(e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final tree = ref.watch(curriculumProvider(_key));
    return SheetShell(
      scroll: false,
      height: MediaQuery.of(context).size.height * 0.82,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        SheetHeader(icon: Icons.account_tree_rounded, title: s('topic.title'), subtitle: widget.subtitle),
        const SizedBox(height: Sp.s3),
        Text(s('topic.sub', {'n': '${widget.max ?? tree.valueOrNull?.max ?? 5}'}), style: T.small(context)),
        const SizedBox(height: Sp.s3),
        TextField(
          controller: _search,
          maxLength: 80,
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(
              hintText: s('topic.search'), counterText: '', prefixIcon: const Icon(Icons.search_rounded)),
        ),
        Expanded(
          child: tree.when(
            skipLoadingOnRefresh: true,
            loading: () => ListView(children: [
              for (int i = 0; i < 3; i++)
                const Padding(padding: EdgeInsets.only(top: Sp.s3), child: SkeletonBox(height: 90, radius: Rd.md)),
            ]),
            error: (e, _) => SingleChildScrollView(
              child: StateCard(
                icon: Icons.cloud_off_rounded,
                title: s('home.load_error'),
                text: e is ApiException && e.network ? s('common.offline') : s('common.error'),
                actionLabel: s('common.retry'),
                onAction: () => ref.invalidate(curriculumProvider(_key)),
              ),
            ),
            data: (t) => _list(t, s),
          ),
        ),
        if (_note != null)
          Padding(
            padding: const EdgeInsets.only(top: Sp.s2),
            child: Text(_note!, textAlign: TextAlign.center, style: T.small(context).copyWith(color: c.bad)),
          ),
        const SizedBox(height: Sp.s3),
        BrandButton(
            label: _picked.isEmpty ? s('common.save') : '${s('common.save')} (${_picked.length})',
            icon: Icons.check_rounded,
            loading: _busy,
            onPressed: _busy ? null : _save),
      ]),
    );
  }

  Widget _list(CurriculumTree tree, S s) {
    final q = foldForSearch(_search.text);
    final byId = {for (final u in tree.units) for (final t in u.topics) t.id: t};
    final suggested = [for (final id in tree.suggested) if (byId[id] != null) byId[id]!];
    final units = [
      for (final u in tree.units)
        CurriculumUnit(u.name, [
          for (final t in u.topics)
            if (q.isEmpty || foldForSearch(t.name).contains(q) || foldForSearch(u.name).contains(q)) t
        ])
    ].where((u) => u.topics.isNotEmpty).toList();
    final exact = byId.values.any((t) => foldForSearch(t.name) == q);

    Widget chips(List<CurriculumTopic> topics) => Wrap(spacing: 8, runSpacing: 8, children: [
          for (final t in topics)
            MasarkChip(label: t.name, selected: _picked.containsKey(t.id), onTap: () => _toggle(t, widget.max ?? tree.max)),
        ]);
    Widget title(String text) => Padding(
          padding: const EdgeInsets.only(top: Sp.s4, bottom: Sp.s2),
          child: Text(text, style: T.small(context).copyWith(fontWeight: FontWeight.w800)),
        );

    return ListView(children: [
      if (q.isEmpty && suggested.isNotEmpty) ...[title(s('topic.suggested')), chips(suggested)],
      for (final u in units) ...[title(u.name), chips(u.topics)],
      if (q.isNotEmpty && units.isEmpty)
        Padding(padding: const EdgeInsets.only(top: Sp.s4), child: Text(s('topic.none'), style: T.muted(context))),
      if (q.length >= 2 && !exact) ...[
        title(s('topic.own')),
        Align(
          alignment: AlignmentDirectional.centerStart,
          child: MasarkChip(
            label: s('topic.own_add', {'name': _search.text.trim()}),
            icon: Icons.add_rounded,
            onTap: () => _addOwn(widget.max ?? tree.max),
          ),
        ),
      ],
      const SizedBox(height: Sp.s4),
    ]);
  }
}
