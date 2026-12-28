import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/models.dart' show TopicRef;
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/app_text_field.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart' show chatErrorKey, directionOf;
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/math_text.dart';
import '../../widgets/pill_tabs.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';
import '../subjects/topic_picker.dart';
import '../training/training_screen.dart';
import 'explain_box.dart';
import 'papers_screen.dart' show pickLecture;

/// One paper: waiting while it is read, then every question to check against the photo, then saved.
/// Nothing counts in the academic record before the student pressed save.
class PaperScreen extends ConsumerStatefulWidget {
  final Paper paper;
  const PaperScreen({super.key, required this.paper});

  @override
  ConsumerState<PaperScreen> createState() => _PaperScreenState();
}

class _PaperScreenState extends ConsumerState<PaperScreen> {
  late Paper _p = widget.paper;
  String? _lang; // the explanations' language; null = the one used last time
  List<PaperItem> _items = [];
  bool _loaded = false, _failed = false, _busy = false, _dirty = false;
  Timer? _poll;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }

  void _take(Paper p) {
    _poll?.cancel();
    if (!mounted) return;
    final wasReading = _p.status == 'reading';
    setState(() {
      _p = p;
      _items = [...p.items];
      _loaded = true;
      _failed = false;
      _dirty = false;
    });
    if (p.status == 'reading') {
      _poll = Timer(Duration(seconds: p.waiting ? 30 : 3), _load);
    } else if (wasReading) {
      ref.invalidate(papersProvider);
    }
  }

  Future<void> _load() async {
    try {
      _take(await ref.read(studyHelpProvider).paper(_p.id));
    } catch (_) {
      if (!mounted) return;
      if (_loaded && _p.status == 'reading') {
        _poll = Timer(const Duration(seconds: 6), _load); // the connection dropped: keep waiting
      } else {
        setState(() => _failed = true);
      }
    }
  }

  void _say(String text) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _run(Future<void> Function() work) async {
    setState(() => _busy = true);
    try {
      await work();
    } catch (e) {
      _say(ref.read(stringsProvider)(chatErrorKey(e)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save() async {
    final s = ref.read(stringsProvider);
    if (_items.any((i) => !i.valid)) return _say(s('pap.bad_mark'));
    await _run(() async {
      _take(await ref.read(studyHelpProvider).confirmPaper(_p.id, _p.title, _items));
      HapticFeedback.mediumImpact();
      _say(s('pap.saved'));
    });
  }

  Future<void> _delete() async {
    final s = ref.read(stringsProvider);
    final nav = Navigator.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('pap.delete')),
        content: Text(s(_p.verified == 'teacher' ? 'pap.delete_teacher' : 'pap.delete_text')),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('common.delete'))),
        ],
      ),
    );
    if (ok != true) return;
    await _run(() async {
      await ref.read(studyHelpProvider).deletePaper(_p.id);
      nav.pop();
    });
  }

  Future<void> _edit(int? index) async {
    final item = await showModalBottomSheet<(PaperItem?,)>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => _EditSheet(item: index == null ? const PaperItem() : _items[index], isNew: index == null, slug: _p.subjectSlug, paperId: _p.id),
    );
    if (item == null || !mounted) return;
    setState(() {
      _dirty = true;
      final changed = item.$1;
      if (index == null) {
        if (changed != null) _items.add(changed);
      } else if (changed == null) {
        _items.removeAt(index);
      } else {
        _items[index] = changed;
      }
    });
  }

  /// A question the teacher gave no mark: right = full marks, wrong = 0, out of 1 when the paper says nothing.
  void _rate(int i, bool right) {
    final it = _items[i];
    final max = (it.maxMarks ?? 0) > 0 ? it.maxMarks! : 1.0;
    setState(() {
      _dirty = true;
      _items[i] = it.edited(question: it.question, answer: it.answer, marks: right ? max : 0, maxMarks: max);
    });
  }

  Future<void> _connect() async {
    final s = ref.read(stringsProvider);
    if (_dirty) return _say(s('pap.save_first'));
    await _run(() async {
      final lectures = await ref.read(subjectLecturesProvider(_p.enrollmentId).future);
      if (!mounted) return;
      final picked = await pickLecture(context, lectures, _p.lectureId);
      if (picked != null && picked.$1 != _p.lectureId) {
        _take(await ref.read(studyHelpProvider).connectPaper(_p.id, picked.$1));
      }
    });
  }

  void _photo(int n) => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => _PhotoPage(id: _p.id, page: n)));

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6), children: [
          Row(children: [
            IconButton(
                tooltip: s('common.back'),
                icon: Icon(Icons.arrow_back_rounded, color: c.ink900),
                onPressed: () => Navigator.of(context).pop()),
            Expanded(
                child: Text(_p.title.isEmpty ? '${s('aca.kind_${_p.kind}')} · ${_p.subjectName}' : _p.title,
                    style: T.h2(context))),
            if (_p.source == null) IconButton(
                tooltip: s('pap.delete'),
                icon: Icon(Icons.delete_outline_rounded, color: c.ink500),
                onPressed: _busy ? null : _delete),
          ]),
          const SizedBox(height: Sp.s2),
          if (_failed)
            StateCard(
                icon: Icons.cloud_off_rounded,
                title: s('home.load_error'),
                actionLabel: s('common.retry'),
                onAction: () {
                  setState(() => _failed = false);
                  _load();
                })
          else if (!_loaded)
            const SkeletonBox(height: 160, radius: Rd.lg)
          else
            ...switch (_p.status) {
              'reading' => _reading(s, c),
              'failed' => [
                  StateCard(
                      icon: Icons.image_not_supported_rounded,
                      title: s('pap.st_failed'),
                      text: s(_p.error == 'unreadable' ? 'pap.err_unreadable' : 'pap.err_busy'),
                      actionLabel: _busy ? null : s('common.retry'),
                      onAction: () => _run(() async => _take(await ref.read(studyHelpProvider).retryPaper(_p.id)))),
                ],
              _ => _review(s, c),
            },
        ]),
      ),
    );
  }

  List<Widget> _reading(S s, MasarkColors c) => [
        GlassCard(
          child: Column(children: [
            if (_p.waiting)
              Icon(Icons.schedule_rounded, size: 38, color: c.accentStrong)
            else
              SizedBox(width: 34, height: 34, child: CircularProgressIndicator(strokeWidth: 3, color: c.accent)),
            const SizedBox(height: Sp.s4),
            Text(s(_p.waiting ? 'pap.waiting' : 'pap.reading'), style: T.h3(context), textAlign: TextAlign.center),
            const SizedBox(height: Sp.s2),
            Text(s(_p.waiting ? 'pap.waiting_text' : 'pap.reading_text'), style: T.muted(context), textAlign: TextAlign.center),
          ]),
        ),
      ];

  List<Widget> _review(S s, MasarkColors c) {
    final locked = _p.verified == 'teacher';
    final marked = [for (final i in _items) if (i.marked) i];
    final unmarked = _items.length - marked.length;
    final got = marked.fold<double>(0, (a, i) => a + i.marks!);
    final max = marked.fold<double>(0, (a, i) => a + i.maxMarks!);
    final written = _p.readTotal;
    final differs = written != null && marked.isNotEmpty && unmarked == 0 && (got - written).abs() > 0.01;
    final saved = _p.status == 'confirmed' && !_dirty;
    return [
      Container(
        padding: const EdgeInsets.all(Sp.s4),
        decoration: BoxDecoration(
            color: saved ? c.goodBg : const Color(0x22F59E0B), borderRadius: BorderRadius.circular(Rd.md)),
        child: Text(s(_p.source != null ? 'con.by_${_p.source}' : locked ? 'pap.by_teacher' : (saved ? 'pap.is_saved' : 'pap.check')),
            style: T.body(context).copyWith(height: 1.6)),
      ),
      const SizedBox(height: Sp.s3),
      Wrap(spacing: 8, runSpacing: 8, children: [
        for (int i = 0; i < _p.pages; i++)
          MasarkChip(
              label: _p.pages == 1 ? s('pap.photo') : '${s('pap.photo')} ${i + 1}',
              icon: Icons.image_rounded,
              onTap: () => _photo(i)),
        if (_p.source == null || _p.enrollmentId.isNotEmpty) MasarkChip(
            label: _p.lectureTitle.isEmpty ? s('pap.connect') : _p.lectureTitle,
            icon: _p.lectureTitle.isEmpty ? Icons.add_link_rounded : Icons.link_rounded,
            onTap: _busy ? null : _connect),
      ]),
      const SizedBox(height: Sp.s4),
      if (marked.isNotEmpty)
        Row(children: [
          Expanded(child: Text(s('pap.total'), style: T.h3(context))),
          Directionality(
              textDirection: TextDirection.ltr, child: Text('${markText(got)}/${markText(max)}', style: T.h1(context))),
        ]),
      if (unmarked > 0)
        Text(s(marked.isEmpty ? 'pap.unmarked_all' : 'pap.unmarked', {'n': '$unmarked'}),
            style: T.small(context).copyWith(height: 1.5)),
      if (differs)
        Padding(
          padding: const EdgeInsets.only(top: 4),
          child: Text(s('pap.total_differs', {'n': markText(written)}),
              style: T.small(context).copyWith(color: c.bad, height: 1.5)),
        ),
      if (_items.any((i) => i.lost)) ...[
        const SizedBox(height: Sp.s4),
        Text(s('pap.explain_lang'), style: T.small(context).copyWith(fontWeight: FontWeight.w800)),
        const SizedBox(height: Sp.s2),
        PillTabs(
            dense: true,
            labels: kExplainNames.values.toList(),
            index: kExplainNames.keys.toList().indexOf(_lang ?? _p.explainLang).clamp(0, 2),
            onChanged: (i) => setState(() => _lang = kExplainNames.keys.elementAt(i))),
        const SizedBox(height: 6),
        Text(s('style.${_lang ?? _p.explainLang}'), style: T.tiny(context)),
      ],
      const SizedBox(height: Sp.s3),
      for (int i = 0; i < _items.length; i++)
        Padding(
            padding: const EdgeInsets.only(bottom: Sp.s3),
            child: _ItemCard(
                item: _items[i],
                n: i + 1,
                s: s,
                explain: _items[i].lost && _items[i].key != null && _p.items.any((x) => identical(x, _items[i]))
                    ? ExplainBox(
                        // a saved correction or the other language needs its own explanation
                        key: ValueKey('${_items[i].key}-${_lang ?? _p.explainLang}-${_items[i].marks}-${_items[i].answer}'),
                        paperId: _p.id,
                        itemKey: _items[i].key!,
                        subject: _p.subjectSlug,
                        lang: _lang ?? _p.explainLang)
                    : null,
                onRate: locked || _busy || _items[i].marked ? null : (right) => _rate(i, right),
                onEdit: locked || _busy ? null : () => _edit(i))),
      if (!locked) ...[
        BrandButton(
            label: s('pap.add_question'),
            icon: Icons.add_rounded,
            kind: BrandButtonKind.ghost,
            small: true,
            onPressed: _busy || _items.length >= 60 ? null : () => _edit(null)),
        const SizedBox(height: Sp.s3),
        if (!saved)
          BrandButton(
              label: s('pap.save'), icon: Icons.check_rounded, loading: _busy, onPressed: _items.isEmpty || _busy ? null : _save),
      ],
      if (saved && _items.any((i) => i.lost)) ...[
        const SizedBox(height: Sp.s3),
        BrandButton(
            label: s('pap.train'),
            icon: Icons.fitness_center_rounded,
            onPressed: () =>
                Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const TrainingScreen()))),
      ],
    ];
  }
}

class _ItemCard extends StatelessWidget {
  final PaperItem item;
  final int n;
  final S s;
  final VoidCallback? onEdit;
  final ValueChanged<bool>? onRate;
  final Widget? explain;
  const _ItemCard({required this.item, required this.n, required this.s, this.onEdit, this.onRate, this.explain});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final i = item;
    Widget line(String label, String text) => Padding(
          padding: const EdgeInsets.only(top: Sp.s2),
          child: RichMath(
            (st) => [
              TextSpan(text: '$label ', style: T.small(context).copyWith(fontWeight: FontWeight.w800, fontSize: (st.fontSize ?? 15) * 0.87)),
              if (directionOf(text, context) == TextDirection.ltr) const TextSpan(text: '\u2066'),
              ...textWithMath(text, st),
              if (directionOf(text, context) == TextDirection.ltr) const TextSpan(text: '\u2069'),
            ],
            style: T.body(context).copyWith(height: 1.6),
          ),
        );
    return GlassCard(
      padding: const EdgeInsets.all(Sp.s4),
      onTap: onEdit,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(
              child: QuestionText('${i.number ?? n}. ${i.question}',
                  textDirection: directionOf(i.question, context),
                  style: T.body(context).copyWith(fontWeight: FontWeight.w700, height: 1.5))),
          if (i.marked) ...[
            const SizedBox(width: Sp.s3),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration:
                  BoxDecoration(color: i.lost ? c.badBg : c.goodBg, borderRadius: BorderRadius.circular(Rd.pill)),
              child: Directionality(
                textDirection: TextDirection.ltr,
                child: Text('${markText(i.marks)}/${markText(i.maxMarks)}',
                    style: T.body(context).copyWith(fontWeight: FontWeight.w800, color: i.lost ? c.bad : c.good)),
              ),
            ),
          ],
        ]),
        line(s('pap.your_answer'), i.answer.isEmpty ? s('pap.blank') : i.answer),
        if (i.note.isNotEmpty) line(s('pap.teacher_note'), i.note),
        if (i.lost && i.feedback.isNotEmpty) line(s('pap.why'), i.feedback),
        const SizedBox(height: Sp.s3),
        Wrap(spacing: 6, runSpacing: 6, children: [
          if (i.check) TagPill(text: s('pap.check_this'), color: const Color(0xFFB45309), background: const Color(0x22F59E0B)),
          if (!i.marked) TagPill(text: s('pap.mark_missing'), color: c.ink500),
          if (i.lost && i.mistake != null)
            TagPill(text: s('mis.${i.mistake}'), color: c.bad, background: c.badBg),
          for (final t in i.topics) TagPill(text: t.name, color: c.ink700),
          if (i.topics.isEmpty) TagPill(text: s('pap.no_topic'), color: c.ink500),
        ]),
        if (onRate != null) ...[
          const SizedBox(height: Sp.s3),
          Wrap(spacing: 8, runSpacing: 8, children: [
            MasarkChip(label: s('pap.right'), icon: Icons.check_rounded, onTap: () => onRate!(true)),
            MasarkChip(label: s('pap.wrong'), icon: Icons.close_rounded, onTap: () => onRate!(false)),
          ]),
        ],
        if (explain != null) ...[const SizedBox(height: Sp.s3), explain!],
        if (onEdit != null)
          Padding(
            padding: const EdgeInsets.only(top: Sp.s2),
            child: Row(children: [
              Icon(Icons.edit_rounded, size: 15, color: c.accentStrong),
              const SizedBox(width: 4),
              Text(s('pap.edit'), style: T.tiny(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
            ]),
          ),
      ]),
    );
  }
}

double? _number(String v) {
  const ar = '٠١٢٣٤٥٦٧٨٩';
  final t = v.trim().split('').map((ch) => ar.contains(ch) ? '${ar.indexOf(ch)}' : (ch == '٫' || ch == ',' ? '.' : ch)).join();
  return double.tryParse(t);
}

/// Fix one question. Pops (item,), or (null,) to remove it.
class _EditSheet extends ConsumerStatefulWidget {
  final PaperItem item;
  final bool isNew;
  final String slug, paperId;
  const _EditSheet({required this.item, required this.isNew, required this.slug, required this.paperId});

  @override
  ConsumerState<_EditSheet> createState() => _EditSheetState();
}

class _EditSheetState extends ConsumerState<_EditSheet> {
  late final _q = TextEditingController(text: widget.item.question);
  late final _a = TextEditingController(text: widget.item.answer);
  late final _marks = TextEditingController(text: widget.item.marks == null ? '' : markText(widget.item.marks));
  late final _max = TextEditingController(text: widget.item.maxMarks == null ? '' : markText(widget.item.maxMarks));
  late List<TopicRef> _topics = widget.item.topics;
  String? _error;

  @override
  void dispose() {
    for (final x in [_q, _a, _marks, _max]) {
      x.dispose();
    }
    super.dispose();
  }

  void _done() {
    final s = ref.read(stringsProvider);
    final marks = _number(_marks.text);
    final outOfOne = _max.text.trim().isEmpty && marks != null && marks <= 1;
    final item = widget.item.edited(
        question: _q.text,
        answer: _a.text,
        marks: marks,
        maxMarks: outOfOne ? 1 : _number(_max.text),
        topics: _topics);
    if (_q.text.trim().isEmpty) return setState(() => _error = s('pap.need_question'));
    // the mark may stay empty, but what is typed has to make sense: a number, out of something
    final typed = _marks.text.trim().isNotEmpty, typedMax = _max.text.trim().isNotEmpty;
    if (!item.valid || (typed && !item.marked) || (typedMax && (item.maxMarks ?? 0) <= 0)) {
      return setState(() => _error = s('pap.bad_mark'));
    }
    Navigator.of(context).pop((item,));
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    const numeric = TextInputType.numberWithOptions(decimal: true);
    return SheetShell(
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        SheetHeader(icon: Icons.edit_note_rounded, title: s(widget.isNew ? 'pap.add_question' : 'pap.edit')),
        const SizedBox(height: Sp.s3),
        if (!widget.isNew) ...[
          _PhotoBeside(id: widget.paperId, page: widget.item.page, at: widget.item.at),
          const SizedBox(height: Sp.s3),
        ],
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(child: AppTextField(controller: _marks, label: '${s('pap.mark')} (${s('common.optional')})', keyboardType: numeric, ltr: true)),
          const SizedBox(width: Sp.s3),
          Expanded(child: AppTextField(controller: _max, label: s('pap.max'), keyboardType: numeric, ltr: true)),
        ]),
        AppTextField(controller: _q, label: s('pap.question'), maxLines: 3, maxLength: 600),
        AppTextField(controller: _a, label: s('pap.your_answer'), maxLines: 3, maxLength: 1500),
        Text(s('pap.topic'), style: T.small(context).copyWith(fontWeight: FontWeight.w800)),
        const SizedBox(height: Sp.s2),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final t in _topics) TagPill(text: t.name, color: c.ink700),
          MasarkChip(
              label: s(_topics.isEmpty ? 'pap.set_topic' : 'pap.change_topic'),
              icon: Icons.account_tree_rounded,
              onTap: () async {
                final picked = await pickTopics(context, slug: widget.slug, text: _q.text.trim(), initial: _topics);
                if (picked != null && mounted) setState(() => _topics = picked);
              }),
        ]),
        if (_error != null)
          Padding(
              padding: const EdgeInsets.only(top: Sp.s3),
              child: Text(_error!, style: T.small(context).copyWith(color: c.bad))),
        const SizedBox(height: Sp.s4),
        BrandButton(label: s('common.done'), icon: Icons.check_rounded, onPressed: _done),
        if (!widget.isNew) ...[
          const SizedBox(height: Sp.s2),
          TextButton(
              onPressed: () => Navigator.of(context).pop((null,)),
              child: Text(s('pap.remove_question'), style: TextStyle(color: c.bad, fontWeight: FontWeight.w700))),
        ],
      ]),
    );
  }
}

/// The part of the photo a question was read from, above its text: a copying mistake is seen at once. Can be moved and zoomed.
class _PhotoBeside extends ConsumerStatefulWidget {
  final String id;
  final int page;
  final double? at;
  const _PhotoBeside({required this.id, required this.page, this.at});

  @override
  ConsumerState<_PhotoBeside> createState() => _PhotoBesideState();
}

class _PhotoBesideState extends ConsumerState<_PhotoBeside> {
  static const _height = 210.0, _zoom = 1.6;
  TransformationController? _view;
  double? _shape; // height / width of the photo

  @override
  void dispose() {
    _view?.dispose();
    super.dispose();
  }

  Future<void> _measure(Uint8List bytes) async {
    try {
      final image = await decodeImageFromList(bytes);
      if (mounted) setState(() => _shape = image.height / image.width);
      image.dispose();
    } catch (_) {
      // not a picture: the text can be fixed without it
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final photo = ref.watch(paperPhotoProvider((widget.id, widget.page)));
    final bytes = photo.valueOrNull;
    if (photo.hasError) return const SizedBox.shrink(); // the photo is extra: the text can be fixed without it
    if (bytes != null && _shape == null) _measure(bytes);
    return ClipRRect(
      borderRadius: BorderRadius.circular(Rd.md),
      child: Container(
        height: _height,
        color: c.recessed,
        child: bytes == null || _shape == null
            ? Center(child: Text(s('common.loading'), style: T.small(context)))
            : LayoutBuilder(builder: (context, box) {
                final h = box.maxWidth * _shape! * _zoom;
                _view ??= TransformationController(Matrix4.identity()
                  ..translateByDouble(-box.maxWidth * (_zoom - 1) / 2,
                      -((widget.at ?? 0.15) * h - _height / 2).clamp(0.0, h > _height ? h - _height : 0.0).toDouble(), 0, 1)
                  ..scaleByDouble(_zoom, _zoom, 1, 1));
                return InteractiveViewer(
                  transformationController: _view,
                  constrained: false,
                  minScale: 1,
                  maxScale: 6,
                  child: Image.memory(bytes, width: box.maxWidth, fit: BoxFit.fitWidth),
                );
              }),
      ),
    );
  }
}

class _PhotoPage extends ConsumerWidget {
  final String id;
  final int page;
  const _PhotoPage({required this.id, required this.page});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(backgroundColor: Colors.black, foregroundColor: Colors.white, title: Text(s('pap.photo'))),
      body: ref.watch(paperPhotoProvider((id, page))).when(
            loading: () => const Center(child: CircularProgressIndicator(color: Colors.white)),
            error: (_, __) => Center(child: Text(s('common.error'), style: const TextStyle(color: Colors.white))),
            data: (b) => InteractiveViewer(maxScale: 6, child: Center(child: Image.memory(b))),
          ),
    );
  }
}
