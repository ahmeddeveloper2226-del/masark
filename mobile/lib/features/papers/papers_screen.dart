import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../data/models/study_help.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/app_text_field.dart';
import '../../widgets/async_page.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart' show chatErrorKey;
import '../../widgets/common.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import 'paper_screen.dart';

const kMaxPages = 4; // the server's PAPER_MAX_PAGES

/// Marked exams and homework the student photographed.
class PapersScreen extends ConsumerWidget {
  const PapersScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    void open(Widget page) => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));
    return AsyncPage<List<Paper>>(
      title: s('pap.title'),
      subtitle: s('pap.sub'),
      value: ref.watch(papersProvider),
      reload: () => ref.invalidate(papersProvider),
      action:
          BrandButton(label: s('pap.add'), icon: Icons.add_a_photo_rounded, onPressed: () => open(const AddPaperScreen())),
      builder: (list) => list.isEmpty
          ? [StateCard(icon: Icons.document_scanner_rounded, title: s('pap.none'), text: s('pap.none_text'))]
          : [
              for (final p in list)
                Padding(
                  padding: const EdgeInsets.only(bottom: Sp.s3),
                  child: GlassCard(
                    padding: const EdgeInsets.all(Sp.s4),
                    onTap: () => open(PaperScreen(paper: p)),
                    child: Row(children: [
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(p.title.isEmpty ? '${s('aca.kind_${p.kind}')} · ${p.subjectName}' : p.title,
                              style: T.h3(context)),
                          const SizedBox(height: 2),
                          Text([p.subjectName, if (p.at.isNotEmpty) relativeDay(p.at, s)].join(' · '),
                              style: T.tiny(context)),
                          const SizedBox(height: Sp.s2),
                          PaperStatus(paper: p, s: s),
                        ]),
                      ),
                      if (p.status == 'confirmed')
                        Directionality(
                            textDirection: TextDirection.ltr,
                            child: Text('${markText(p.marks)}/${markText(p.maxMarks)}', style: T.h2(context))),
                    ]),
                  ),
                ),
            ],
    );
  }
}

class PaperStatus extends StatelessWidget {
  final Paper paper;
  final S s;
  const PaperStatus({super.key, required this.paper, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final (key, fg, bg) = switch (paper.status) {
      'reading' => ('pap.st_reading', c.accentStrong, c.recessed),
      'review' => ('pap.st_review', const Color(0xFFB45309), const Color(0x22F59E0B)),
      'failed' => ('pap.st_failed', c.bad, c.badBg),
      _ => (paper.verified == 'teacher' ? 'pap.st_teacher' : 'pap.st_confirmed', c.good, c.goodBg),
    };
    return TagPill(text: s(key), color: fg, background: bg);
  }
}

/// Photos + subject + exam or homework -> sent to be read.
class AddPaperScreen extends ConsumerStatefulWidget {
  final String? enrollmentId, lectureId; // opened from a lecture: its homework
  final String? lectureTitle;
  const AddPaperScreen({super.key, this.enrollmentId, this.lectureId, this.lectureTitle});

  @override
  ConsumerState<AddPaperScreen> createState() => _AddPaperScreenState();
}

class _AddPaperScreenState extends ConsumerState<AddPaperScreen> {
  final _picker = ImagePicker();
  final _title = TextEditingController();
  final List<String> _photos = [];
  late String? _subject = widget.enrollmentId;
  late String _kind = widget.lectureId == null ? 'exam' : 'homework';
  late String? _lecture = widget.lectureId;
  DateTime _date = DateTime.now();
  double? _progress;

  @override
  void dispose() {
    _title.dispose();
    super.dispose();
  }

  void _say(String text) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));

  Future<void> _add({required bool camera}) async {
    final s = ref.read(stringsProvider);
    final room = kMaxPages - _photos.length;
    try {
      // sharp enough to read handwriting
      final picked = camera || room == 1
          ? [
              await _picker.pickImage(
                  source: camera ? ImageSource.camera : ImageSource.gallery, maxWidth: 2200, maxHeight: 2200, imageQuality: 88)
            ].whereType<XFile>().toList()
          : await _picker.pickMultiImage(maxWidth: 2200, maxHeight: 2200, imageQuality: 88, limit: room);
      if (mounted) setState(() => _photos.addAll([for (final x in picked.take(room)) x.path]));
    } catch (_) {
      if (mounted) _say(s('common.error'));
    }
  }

  Future<void> _send() async {
    final s = ref.read(stringsProvider);
    if (_photos.isEmpty) return _say(s('pap.need_photo'));
    if (_subject == null) return _say(s('pap.need_subject'));
    final nav = Navigator.of(context);
    setState(() => _progress = 0);
    try {
      final p = await ref.read(studyHelpProvider).addPaper(
          photos: _photos,
          enrollmentId: _subject!,
          kind: _kind,
          title: _title.text.trim(),
          lectureId: _kind == 'homework' ? _lecture : null,
          at: toIso(_date),
          onProgress: (v) {
            if (mounted) setState(() => _progress = v);
          });
      nav.pushReplacement(MaterialPageRoute<void>(builder: (_) => PaperScreen(paper: p)));
    } catch (e) {
      if (mounted) {
        setState(() => _progress = null);
        _say(s(chatErrorKey(e)));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final subjects = ref.watch(subjectsProvider).valueOrNull ?? const <Subject>[];
    final lectures = _subject == null || _kind != 'homework'
        ? const <Lecture>[]
        : ref.watch(subjectLecturesProvider(_subject!)).valueOrNull ?? const <Lecture>[];
    final busy = _progress != null;
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6), children: [
          Row(children: [
            IconButton(
                tooltip: s('common.back'),
                icon: Icon(Icons.arrow_back_rounded, color: c.ink900),
                onPressed: () => Navigator.of(context).pop()),
            Expanded(child: Text(s('pap.add'), style: T.h1(context))),
          ]),
          Text(s('pap.tips'), style: T.muted(context).copyWith(height: 1.6)),
          const SizedBox(height: Sp.s4),
          if (_photos.isNotEmpty)
            SizedBox(
              height: 130,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: _photos.length,
                separatorBuilder: (_, __) => const SizedBox(width: Sp.s2),
                itemBuilder: (_, i) => Stack(children: [
                  ClipRRect(
                      borderRadius: BorderRadius.circular(Rd.md),
                      child: Image.file(File(_photos[i]), width: 100, height: 130, fit: BoxFit.cover, cacheWidth: 300)),
                  PositionedDirectional(
                    top: 0,
                    end: 0,
                    child: IconButton.filled(
                        tooltip: s('common.delete'),
                        style: IconButton.styleFrom(backgroundColor: Colors.black54),
                        iconSize: 16,
                        onPressed: busy ? null : () => setState(() => _photos.removeAt(i)),
                        icon: const Icon(Icons.close_rounded, color: Colors.white)),
                  ),
                ]),
              ),
            ),
          if (_photos.length < kMaxPages) ...[
            const SizedBox(height: Sp.s3),
            Row(children: [
              Expanded(
                  child: BrandButton(
                      label: s('pap.camera'),
                      icon: Icons.photo_camera_rounded,
                      kind: BrandButtonKind.ghost,
                      small: true,
                      onPressed: busy ? null : () => _add(camera: true))),
              const SizedBox(width: Sp.s2),
              Expanded(
                  child: BrandButton(
                      label: s('com.add_photos'),
                      icon: Icons.photo_library_rounded,
                      kind: BrandButtonKind.ghost,
                      small: true,
                      onPressed: busy ? null : () => _add(camera: false))),
            ]),
          ],
          SectionTitle(s('pap.subject')),
          if (subjects.isEmpty) Text(s('pap.no_subjects'), style: T.muted(context)),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final x in subjects)
              MasarkChip(
                  label: x.name,
                  dot: Color(hexToArgb(x.color)),
                  selected: _subject == x.id,
                  onTap: () => setState(() {
                        if (_subject != x.id) _lecture = null;
                        _subject = x.id;
                      })),
          ]),
          SectionTitle(s('pap.kind')),
          Wrap(spacing: 8, children: [
            for (final k in const ['exam', 'homework'])
              MasarkChip(label: s('aca.kind_$k'), selected: _kind == k, onTap: () => setState(() => _kind = k)),
          ]),
          if (lectures.isNotEmpty) ...[
            SectionTitle(s('pap.lecture')),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final l in ([...lectures]..sort((a, b) => b.number.compareTo(a.number))).take(8))
                MasarkChip(
                    label: l.title,
                    selected: _lecture == l.id,
                    onTap: () => setState(() => _lecture = _lecture == l.id ? null : l.id)),
            ]),
          ],
          const SizedBox(height: Sp.s4),
          AppTextField(
              controller: _title,
              label: '${s('pap.name')} (${s('common.optional')})',
              hint: s('pap.name_hint'),
              maxLength: 120),
          Align(
            alignment: AlignmentDirectional.centerStart,
            child: MasarkChip(
              label: '${s('pap.date')}: ${relativeDay(toIso(_date), s)}',
              icon: Icons.event_rounded,
              onTap: () async {
                final now = DateTime.now();
                final d = await showDatePicker(
                    context: context,
                    initialDate: _date,
                    firstDate: now.subtract(const Duration(days: 700)),
                    lastDate: now);
                if (d != null && mounted) setState(() => _date = d);
              },
            ),
          ),
          const SizedBox(height: Sp.s5),
          if (busy) ...[
            LinearProgressIndicator(
                value: _progress! >= 1 ? null : _progress, color: c.accent, backgroundColor: c.recessed),
            const SizedBox(height: Sp.s3),
          ],
          BrandButton(label: s('pap.read'), icon: Icons.document_scanner_rounded, loading: busy, onPressed: busy ? null : _send),
          const SizedBox(height: Sp.s3),
          Text(s('pap.privacy'), style: T.tiny(context), textAlign: TextAlign.center),
        ]),
      ),
    );
  }
}
