import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/classes.dart';
import '../../data/models/study_help.dart' show markText;
import '../../state/class_providers.dart';
import '../../state/providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart';
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/math_text.dart';
import '../../widgets/voice_button.dart';
import '../papers/explain_box.dart';
import 'classes_screen.dart' show whenText;

/// One homework or exam: answer it (typed, spoken, or photos of the notebook), hand it in, and later see
/// the teacher's marks. Answers are saved while working; an exam's clock runs on the server.
class WorkScreen extends ConsumerStatefulWidget {
  final String id, title;
  const WorkScreen({super.key, required this.id, required this.title});

  @override
  ConsumerState<WorkScreen> createState() => _WorkScreenState();
}

class _WorkScreenState extends ConsumerState<WorkScreen> with WidgetsBindingObserver {
  Work? _w;
  String? _error;
  bool _busy = false, _photoBusy = false, _saveFailed = false;
  int _photos = 0;
  final Map<String, TextEditingController> _texts = {}; // typed answers
  final Map<String, String> _picked = {}; // choices
  final Set<String> _changed = {};
  Timer? _save, _clock;
  Duration _ahead = Duration.zero; // the phone's clock minus the server's
  Duration? _left;
  late final ClassActions _actions; // also used while the page closes

  @override
  void initState() {
    super.initState();
    _actions = ref.read(classActionsProvider);
    WidgetsBinding.instance.addObserver(this);
    _load();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _clock?.cancel();
    if (_save?.isActive ?? false) {
      _save!.cancel();
      _flush();
    }
    for (final t in _texts.values) {
      t.dispose();
    }
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused && _changed.isNotEmpty) _flush();
  }

  void _show(Work w) {
    _w = w;
    _photos = w.photos;
    if (w.now != null) _ahead = DateTime.now().difference(w.now!);
    for (final q in w.questions) {
      if (q.type == 'choice' || q.type == 'truefalse') {
        _picked.putIfAbsent(q.id, () => q.answer);
      } else {
        _texts.putIfAbsent(q.id, () => TextEditingController(text: q.answer)..addListener(() => _touch(q.id)));
      }
    }
    _clock?.cancel();
    _left = null;
    if (w.item.endsAt != null && w.item.state == 'doing') {
      _tick();
      _clock = Timer.periodic(const Duration(seconds: 1), (_) => _tick());
    }
  }

  void _tick() {
    if (!mounted) return;
    final left = _w!.item.endsAt!.difference(DateTime.now().subtract(_ahead));
    setState(() => _left = left.isNegative ? Duration.zero : left);
    if (left.inSeconds <= 0) {
      _clock?.cancel();
      _submit(timeUp: true);
    }
  }

  Future<void> _load() async {
    if (_error != null) setState(() => _error = null);
    try {
      final w = await _actions.work(widget.id);
      if (mounted) setState(() => _show(w));
    } catch (e) {
      if (mounted) setState(() => _error = chatErrorKey(e));
    }
  }

  String _answer(WorkQuestion q) => _texts[q.id]?.text ?? _picked[q.id] ?? '';

  final Map<String, String> _known = {}; // what the server has, so moving the cursor is not a change
  void _touch(String id) {
    final now = _texts[id]!.text;
    if (now == (_known[id] ?? _w?.questions.firstWhere((q) => q.id == id).answer)) return;
    _changed.add(id);
    _later();
  }

  void _later() {
    _save?.cancel();
    _save = Timer(const Duration(milliseconds: 1500), _flush);
  }

  Future<bool> _flush() async {
    _save?.cancel();
    final w = _w;
    if (w == null || _changed.isEmpty) return true;
    final ids = {..._changed};
    final answers = {for (final q in w.questions) if (ids.contains(q.id)) q.id: _answer(q)};
    _changed.removeAll(ids);
    _known.addAll(answers);
    try {
      await _actions.save(widget.id, answers);
      if (mounted && _saveFailed) setState(() => _saveFailed = false);
      return true;
    } catch (_) {
      _changed.addAll(ids); // kept on the phone and sent with the next change
      if (mounted) {
        setState(() => _saveFailed = true);
        _save = Timer(const Duration(seconds: 8), _flush);
      }
      return false;
    }
  }

  void _say(String text) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));

  Future<void> _start() async {
    final s = ref.read(stringsProvider);
    setState(() => _busy = true);
    try {
      final w = await _actions.start(widget.id);
      if (mounted) setState(() => _show(w));
    } catch (e) {
      if (mounted) _say(s(chatErrorKey(e)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _photo(ImageSource from) async {
    final s = ref.read(stringsProvider);
    try {
      final x = await ImagePicker().pickImage(source: from, maxWidth: 2200, maxHeight: 2200, imageQuality: 88);
      if (x == null || !mounted) return;
      setState(() => _photoBusy = true);
      final n = await _actions.addPhoto(widget.id, x.path);
      if (mounted) setState(() => _photos = n);
    } catch (e) {
      if (mounted) _say(s(e is ApiException ? chatErrorKey(e) : 'common.error'));
    } finally {
      if (mounted) setState(() => _photoBusy = false);
    }
  }

  Future<void> _submit({bool timeUp = false}) async {
    final s = ref.read(stringsProvider), w = _w!;
    if (_busy) return;
    FocusScope.of(context).unfocus();
    if (!timeUp && w.isFile && _photos == 0) return _say(s('cls.need_photos'));
    if (!timeUp) {
      final empty = w.questions.where((q) => _answer(q).trim().isEmpty).length;
      final ok = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text(s('cls.hand_in')),
          content: Text(empty > 0 && _photos == 0 ? s('cls.hand_in_empty', {'n': '$empty'}) : s('cls.hand_in_q')),
          actions: [
            TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
            TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('cls.hand_in'))),
          ],
        ),
      );
      if (ok != true || !mounted) return;
    }
    setState(() => _busy = true);
    try {
      if (!await _flush() && !timeUp) throw const ApiException('offline', network: true);
      final done = await _actions.submit(widget.id);
      HapticFeedback.mediumImpact();
      if (!mounted) return;
      _clock?.cancel();
      setState(() => _show(done));
      if (timeUp) _say(s('cls.time_up'));
    } catch (e) {
      if (!mounted) return;
      if (timeUp) {
        await _load(); // the server hands in what was saved by itself
      } else {
        _say(s(chatErrorKey(e)));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final w = _w;
    final left = _left;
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
              Expanded(child: Text(widget.title, style: T.h2(context), maxLines: 2, overflow: TextOverflow.ellipsis)),
              if (left != null)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                  decoration: BoxDecoration(
                      color: left.inMinutes < 5 ? c.badBg : c.recessed, borderRadius: BorderRadius.circular(Rd.pill)),
                  child: Directionality(
                    textDirection: TextDirection.ltr,
                    child: Text(_mmss(left),
                        style: T.h3(context).copyWith(
                            color: left.inMinutes < 5 ? c.bad : c.ink900,
                            fontFeatures: const [FontFeature.tabularFigures()])),
                  ),
                ),
            ]),
          ),
          Expanded(
            child: _error != null
                ? ListView(padding: const EdgeInsets.all(Sp.s4), children: [
                    StateCard(
                        icon: Icons.cloud_off_rounded,
                        title: s('home.load_error'),
                        text: s(_error!),
                        actionLabel: s('common.retry'),
                        onAction: _load),
                  ])
                : w == null
                    ? Center(child: CircularProgressIndicator(strokeWidth: 2.6, color: c.accent))
                    : ListView(
                        padding: const EdgeInsets.all(Sp.s4),
                        children: w.item.state == 'returned'
                            ? _returned(w, s, c)
                            : w.item.open && w.questions.isNotEmpty
                                ? _answering(w, s, c)
                                : _info(w, s, c)),
          ),
        ]),
      ),
    );
  }

  static String _mmss(Duration d) {
    final h = d.inHours, m = d.inMinutes % 60, x = d.inSeconds % 60;
    String two(int n) => n.toString().padLeft(2, '0');
    return h > 0 ? '$h:${two(m)}:${two(x)}' : '${two(m)}:${two(x)}';
  }

  /// Not started, waiting, handed in, or missed.
  List<Widget> _info(Work w, S s, MasarkColors c) {
    final i = w.item;
    final (IconData icon, String title, String text) = switch (i.state) {
      'submitted' => (Icons.mark_email_read_outlined, s('cls.sent_t'), s('cls.sent_text')),
      'missed' => (Icons.event_busy_rounded, s('cls.missed_t'), s('cls.missed_text')),
      'waiting' => (Icons.schedule_rounded, s('cls.wait_t'), s('cls.starts', {'d': i.startsAt == null ? '' : whenText(i.startsAt!, s)})),
      _ => (Icons.timer_outlined, s('cls.ready_t'), i.minutes == null ? s('cls.ready_text') : s('cls.ready_min', {'n': '${i.minutes}'})),
    };
    return [
      StateCard(icon: icon, title: title, text: text),
      const SizedBox(height: Sp.s3),
      GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('${i.subjectName} · ${w.teacher}', style: T.body(context)),
          Text('${i.count > 0 ? s('cls.count', {'n': '${i.count}'}) : s('cls.file')} · ${s('cls.marks', {'n': markText(i.total)})}', style: T.small(context)),
          if (i.dueAt != null) Text(s('cls.due', {'d': whenText(i.dueAt!, s)}), style: T.small(context)),
          if (w.note.isNotEmpty) ...[const SizedBox(height: Sp.s2), Text(w.note, style: T.body(context).copyWith(height: 1.6))],
        ]),
      ),
      if (i.open) ...[
        const SizedBox(height: Sp.s4),
        BrandButton(label: s('cls.start_exam'), icon: Icons.play_arrow_rounded, loading: _busy, onPressed: _busy ? null : _start),
      ],
    ];
  }

  /// What the teacher uploaded; opens in the phone's own PDF reader or gallery.
  Widget _files(Work w, S s, MasarkColors c) => Padding(
        padding: const EdgeInsets.only(bottom: Sp.s4),
        child: GlassCard(
          padding: const EdgeInsets.all(Sp.s4),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(s('cls.files_t'), style: T.h3(context)),
            if (w.isFile && w.item.open) Text(s('cls.file_text'), style: T.small(context).copyWith(height: 1.6)),
            for (final f in w.files)
              Material(type: MaterialType.transparency, child: ListTile(
                contentPadding: EdgeInsets.zero,
                leading: Icon(f.isPdf ? Icons.picture_as_pdf_outlined : Icons.image_outlined, color: c.accentStrong),
                title: Text(f.name, textDirection: directionOf(f.name, context), maxLines: 2, overflow: TextOverflow.ellipsis, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
                trailing: Icon(Icons.open_in_new_rounded, size: 20, color: c.ink500, semanticLabel: s('cls.file_open')),
                onTap: () async {
                  final ok = await launchUrl(Uri.parse(ApiClient.fileUrl(f.url)), mode: LaunchMode.externalApplication).catchError((_) => false);
                  if (!ok && mounted) _say(s('common.error'));
                },
              )),
          ]),
        ),
      );

  List<Widget> _answering(Work w, S s, MasarkColors c) => [
        Text(
            [
              s('cls.marks', {'n': markText(w.item.total)}),
              if (w.item.dueAt != null && _left == null) s('cls.due', {'d': whenText(w.item.dueAt!, s)}),
            ].join(' · '),
            style: T.small(context).copyWith(color: w.item.late ? c.bad : null, fontWeight: FontWeight.w700)),
        if (w.note.isNotEmpty) Padding(padding: const EdgeInsets.only(top: Sp.s2), child: Text(w.note, style: T.body(context).copyWith(height: 1.6))),
        const SizedBox(height: Sp.s3),
        if (w.files.isNotEmpty) _files(w, s, c),
        if (!w.isFile) for (final (i, q) in w.questions.indexed) _question(i + 1, q, w, s, c),
        GlassCard(
          padding: const EdgeInsets.all(Sp.s4),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(s(w.isFile ? 'cls.solution_t' : 'cls.photos_t'), style: T.h3(context)),
            Text(w.isFile ? s('cls.solution_text', {'n': '${w.maxPhotos}'}) : s('cls.photos_text'), style: T.small(context).copyWith(height: 1.6)),
            const SizedBox(height: Sp.s3),
            Wrap(spacing: Sp.s2, runSpacing: Sp.s2, crossAxisAlignment: WrapCrossAlignment.center, children: [
              for (final (icon, label, from) in [
                (Icons.photo_camera_outlined, 'cls.camera', ImageSource.camera),
                (Icons.photo_library_outlined, 'cls.gallery', ImageSource.gallery)
              ])
                BrandButton(
                    label: s(label),
                    icon: icon,
                    small: true,
                    block: false,
                    kind: BrandButtonKind.outline,
                    loading: _photoBusy,
                    onPressed: _photoBusy || _photos >= w.maxPhotos ? null : () => _photo(from)),
              if (_photos > 0) ...[
                TagPill(text: s('cls.photos_n', {'n': '$_photos'}), color: c.good, background: c.goodBg),
                TextButton(
                    onPressed: _photoBusy
                        ? null
                        : () async {
                            try {
                              await _actions.clearPhotos(widget.id);
                              if (mounted) setState(() => _photos = 0);
                            } catch (e) {
                              if (mounted) _say(s(chatErrorKey(e)));
                            }
                          },
                    child: Text(s('cls.photos_clear'))),
              ],
            ]),
          ]),
        ),
        const SizedBox(height: Sp.s3),
        Text(s(_saveFailed ? 'cls.not_saved' : 'cls.saves'),
            textAlign: TextAlign.center, style: T.small(context).copyWith(color: _saveFailed ? c.bad : null)),
        const SizedBox(height: Sp.s3),
        BrandButton(label: s('cls.hand_in'), icon: Icons.send_rounded, loading: _busy, onPressed: _busy || _photoBusy ? null : _submit),
      ];

  Widget _question(int n, WorkQuestion q, Work w, S s, MasarkColors c) {
    final dir = directionOf(q.q, context);
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s4),
      child: GlassCard(
        padding: const EdgeInsets.all(Sp.s4),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            Expanded(child: Text(s('rev.question', {'i': '$n', 'n': '${w.questions.length}'}), style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800))),
            Text(s('cls.marks', {'n': markText(q.marks)}), style: T.small(context)),
          ]),
          const SizedBox(height: Sp.s2),
          MathText(q.q, textDirection: dir, style: T.h3(context).copyWith(height: 1.6)),
          const SizedBox(height: Sp.s3),
          if (q.type == 'choice' || q.type == 'truefalse')
            for (final v in q.type == 'choice' ? q.choices : const ['true', 'false'])
              _option(q, v, q.type == 'choice' ? v : s('cls.$v'), q.type == 'choice' ? directionOf(v, context) : null, c)
          else
            Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
              Expanded(
                child: TextField(
                    controller: _texts[q.id],
                    minLines: q.type == 'long' ? 4 : 2,
                    maxLines: 12,
                    maxLength: 3000,
                    decoration: InputDecoration(hintText: s('cls.answer_hint'), counterText: '')),
              ),
              const SizedBox(width: Sp.s2),
              VoiceButton(controller: _texts[q.id]!, subjectName: w.item.subjectName),
            ]),
        ]),
      ),
    );
  }

  Widget _option(WorkQuestion q, String value, String label, TextDirection? dir, MasarkColors c) {
    final on = _picked[q.id] == value;
    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s2),
      child: Semantics(
        inMutuallyExclusiveGroup: true,
        checked: on,
        child: Material(
          color: on ? c.recessed : Colors.transparent,
          shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(Rd.md), side: BorderSide(color: on ? c.accent : c.border, width: on ? 2 : 1)),
          child: InkWell(
            borderRadius: BorderRadius.circular(Rd.md),
            onTap: () {
              HapticFeedback.selectionClick();
              setState(() => _picked[q.id] = on ? '' : value);
              _changed.add(q.id);
              _later();
            },
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: Sp.s3, vertical: 13),
              child: Row(children: [
                Icon(on ? Icons.radio_button_checked_rounded : Icons.radio_button_off_rounded, color: on ? c.accentStrong : c.ink500, size: 21),
                const SizedBox(width: Sp.s3),
                Expanded(child: MathText(label, textDirection: dir, style: T.body(context).copyWith(fontWeight: on ? FontWeight.w800 : FontWeight.w600, height: 1.5))),
              ]),
            ),
          ),
        ),
      ),
    );
  }

  List<Widget> _returned(Work w, S s, MasarkColors c) {
    Widget line(String label, String text, {Color? color}) => Padding(
          padding: const EdgeInsets.only(top: Sp.s3),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(label, style: T.small(context).copyWith(fontWeight: FontWeight.w800)),
            const SizedBox(height: 2),
            Directionality(textDirection: directionOf(text, context), child: RichAiText(text, color: color, board: true)),
          ]),
        );
    String said(WorkQuestion q, String v) => q.type == 'truefalse' && (v == 'true' || v == 'false') ? s('cls.$v') : v;
    return [
      GlassCard(
        padding: const EdgeInsets.all(Sp.s5),
        child: Column(children: [
          Directionality(
              textDirection: TextDirection.ltr,
              child: Text('${markText(w.item.marks)}/${markText(w.item.total)}', style: T.h1(context).copyWith(fontSize: 38))),
          Text(s('cls.marked_by', {'t': w.teacher}), style: T.small(context)),
          if (w.comment.isNotEmpty) ...[
            const SizedBox(height: Sp.s3),
            Text(w.comment, textDirection: directionOf(w.comment, context), textAlign: TextAlign.center, style: T.body(context).copyWith(height: 1.7)),
          ],
        ]),
      ),
      const SizedBox(height: Sp.s4),
      if (w.files.isNotEmpty) _files(w, s, c),
      if (w.isFile && w.questions.first.feedback.isNotEmpty)
        GlassCard(padding: const EdgeInsets.fromLTRB(Sp.s4, 0, Sp.s4, Sp.s4), child: line(s('cls.teacher_note'), w.questions.first.feedback)),
      if (!w.isFile) for (final (i, q) in w.questions.indexed)
        Padding(
          padding: const EdgeInsets.only(bottom: Sp.s4),
          child: GlassCard(
            padding: const EdgeInsets.all(Sp.s4),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Expanded(child: MathText('${i + 1}. ${q.q}', textDirection: directionOf(q.q, context), style: T.h3(context).copyWith(height: 1.6))),
                const SizedBox(width: Sp.s2),
                TagPill(
                    text: '${markText(q.got)}/${markText(q.marks)}', color: q.lost ? c.bad : c.good, background: q.lost ? c.badBg : c.goodBg),
              ]),
              line(s('pap.your_answer'), q.answer.isEmpty ? s('cls.no_answer') : said(q, q.answer)),
              if (q.lost) line(s('tr.model'), said(q, q.right)),
              if (q.feedback.isNotEmpty) line(s('cls.teacher_note'), q.feedback),
              if (q.lost) ...[
                const SizedBox(height: Sp.s3),
                ExplainBox(paperId: 'work:${w.item.id}', itemKey: q.id, lang: w.explainLang),
              ],
            ]),
          ),
        ),
    ];
  }
}
