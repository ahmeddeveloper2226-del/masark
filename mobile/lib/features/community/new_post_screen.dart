import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/api/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/social.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/pill_tabs.dart';
import '../../widgets/subject_icon.dart';

class _Pending {
  final String path, name;
  final bool isPdf;
  double progress = 0;
  Attachment? done;
  bool failed = false;
  _Pending(this.path, this.name, this.isPdf);
}

/// Share a summary or an explanation of a lesson: text, photos of the paper, or a PDF.
/// Files upload as soon as they are picked, so publishing is instant.
class NewPostScreen extends ConsumerStatefulWidget {
  const NewPostScreen({super.key});

  @override
  ConsumerState<NewPostScreen> createState() => _NewPostScreenState();
}

class _NewPostScreenState extends ConsumerState<NewPostScreen> {
  int _kind = 0; // 0 summary, 1 explanation
  String? _subject;
  final _lesson = TextEditingController();
  final _text = TextEditingController();
  final List<_Pending> _files = [];
  bool _publishing = false;
  final _picker = ImagePicker();

  @override
  void initState() {
    super.initState();
    // start on the student's own first subject
    final mine = ref.read(subjectsProvider).valueOrNull ?? const [];
    if (mine.isNotEmpty) _subject = mine.first.slug;
  }

  @override
  void dispose() {
    _lesson.dispose();
    _text.dispose();
    super.dispose();
  }

  void _toast(String t) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t)));

  Future<void> _upload(_Pending p) async {
    final s = ref.read(stringsProvider);
    try {
      final a = await ref.read(socialProvider).upload(p.path, p.name, onProgress: (v) {
        if (mounted) setState(() => p.progress = v);
      });
      if (mounted) setState(() => p.done = a);
    } catch (e) {
      if (!mounted) return;
      setState(() => p.failed = true);
      _toast(e is ApiException && e.message != 'error' && !e.network ? e.message : s('com.upload_failed'));
    }
  }

  void _add(List<_Pending> items) {
    final room = 8 - _files.length;
    final take = items.take(room).toList();
    setState(() => _files.addAll(take));
    for (final p in take) {
      _upload(p);
    }
  }

  Future<void> _pickPhotos() async {
    final xs = await _picker.pickMultiImage(maxWidth: 1800, imageQuality: 82, limit: 8);
    _add([for (final x in xs) _Pending(x.path, x.name, false)]);
  }

  Future<void> _camera() async {
    final x = await _picker.pickImage(source: ImageSource.camera, maxWidth: 1800, imageQuality: 82);
    if (x != null) _add([_Pending(x.path, x.name, false)]);
  }

  static const _pdfChannel = MethodChannel('masark/files'); // MainActivity.kt: the system PDF picker

  Future<void> _pdf() async {
    try {
      final r = await _pdfChannel.invokeMapMethod<String, dynamic>('pickPdf');
      if (r != null && r['path'] is String) _add([_Pending(r['path'] as String, (r['name'] as String?) ?? 'file.pdf', true)]);
    } catch (_) {
      _toast(ref.read(stringsProvider)('com.upload_failed'));
    }
  }

  bool get _uploading => _files.any((f) => f.done == null && !f.failed);

  Future<void> _publish() async {
    final s = ref.read(stringsProvider);
    if (_subject == null) return _toast(s('com.need_subject'));
    if (_lesson.text.trim().length < 2) return _toast(s('com.need_lesson'));
    final ids = [for (final f in _files) if (f.done != null) f.done!.id];
    if (_text.text.trim().length < 30 && ids.isEmpty) return _toast(s('com.need_content'));
    setState(() => _publishing = true);
    try {
      final post = await ref.read(socialProvider).createPost(
            subjectSlug: _subject!,
            lesson: _lesson.text.trim(),
            kind: _kind == 0 ? 'summary' : 'explanation',
            text: _text.text.trim(),
            attachmentIds: ids,
          );
      HapticFeedback.heavyImpact();
      if (mounted) Navigator.of(context).pop(post);
    } on ApiException catch (e) {
      _toast(e.network ? s('common.offline') : (e.message == 'error' ? s('common.error') : e.message));
    } finally {
      if (mounted) setState(() => _publishing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final catalog = ref.watch(communitySubjectsProvider).valueOrNull ?? const <CommunitySubject>[];
    final mine = {for (final x in ref.watch(subjectsProvider).valueOrNull ?? const []) x.slug};
    final ordered = [...catalog.where((x) => mine.contains(x.slug)), ...catalog.where((x) => !mine.contains(x.slug))];

    return Scaffold(
      body: SafeArea(
        child: Column(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s2, Sp.s2, Sp.s4, Sp.s2),
            child: Row(children: [
              IconButton(icon: Icon(Icons.close_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
              Expanded(child: Text(s('com.new_title'), style: T.h2(context))),
              BrandButton(
                label: _uploading ? s('com.uploading') : s('com.publish'),
                icon: Icons.send_rounded,
                small: true,
                block: false,
                loading: _publishing,
                onPressed: _uploading ? null : _publish,
              ),
            ]),
          ),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6),
              children: [
                PillTabs(
                  labels: [s('com.summary'), s('com.explanation')],
                  index: _kind,
                  onChanged: (i) => setState(() => _kind = i),
                ),
                const SizedBox(height: Sp.s5),
                Text(s('com.subject'), style: T.h3(context)),
                const SizedBox(height: Sp.s2),
                SizedBox(
                  height: 92,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    itemCount: ordered.length,
                    separatorBuilder: (_, __) => const SizedBox(width: 10),
                    itemBuilder: (_, i) {
                      final sub = ordered[i];
                      final col = Color(int.parse('FF${sub.color.replaceAll('#', '')}', radix: 16));
                      final sel = sub.slug == _subject;
                      return GestureDetector(
                        onTap: () {
                          HapticFeedback.selectionClick();
                          setState(() => _subject = sub.slug);
                        },
                        child: AnimatedContainer(
                          duration: Motion.base,
                          curve: Motion.easeOut,
                          width: 86,
                          decoration: BoxDecoration(
                            color: sel ? col : col.withAlpha(30),
                            borderRadius: BorderRadius.circular(22),
                            border: Border.all(color: sel ? Colors.white.withAlpha(150) : Colors.transparent, width: 2),
                          ),
                          padding: const EdgeInsets.all(8),
                          child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                            SubjectIcon(sub.slug, size: 28, color: sel ? Colors.white : col),
                            const SizedBox(height: 6),
                            Text(sub.name,
                                maxLines: 2,
                                textAlign: TextAlign.center,
                                overflow: TextOverflow.ellipsis,
                                style: T.tiny(context).copyWith(
                                    color: sel ? Colors.white : c.ink900, fontWeight: FontWeight.w800, height: 1.2)),
                          ]),
                        ),
                      );
                    },
                  ),
                ),
                const SizedBox(height: Sp.s5),
                Text(s('com.lesson'), style: T.h3(context)),
                const SizedBox(height: Sp.s2),
                TextField(
                  controller: _lesson,
                  maxLength: 120,
                  textInputAction: TextInputAction.next,
                  decoration: InputDecoration(hintText: s('com.lesson_hint'), counterText: ''),
                ),
                const SizedBox(height: Sp.s4),
                Text(s('com.text'), style: T.h3(context)),
                const SizedBox(height: Sp.s2),
                TextField(
                  controller: _text,
                  minLines: 6,
                  maxLines: 18,
                  maxLength: 8000,
                  decoration: InputDecoration(hintText: s('com.text_hint'), counterText: ''),
                ),
                const SizedBox(height: Sp.s4),
                Row(children: [
                  Expanded(child: _AddButton(icon: Icons.photo_library_rounded, label: s('com.add_photos'), onTap: _pickPhotos)),
                  const SizedBox(width: Sp.s2),
                  Expanded(child: _AddButton(icon: Icons.photo_camera_rounded, label: s('com.add_camera'), onTap: _camera)),
                  const SizedBox(width: Sp.s2),
                  Expanded(child: _AddButton(icon: Icons.picture_as_pdf_rounded, label: s('com.add_pdf'), onTap: _pdf)),
                ]),
                if (_files.isNotEmpty) ...[
                  const SizedBox(height: Sp.s3),
                  GridView.count(
                    crossAxisCount: 3,
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    mainAxisSpacing: 8,
                    crossAxisSpacing: 8,
                    children: [
                      for (final f in _files)
                        _FileThumb(
                          file: f,
                          onRemove: () => setState(() => _files.remove(f)),
                          onRetry: () {
                            setState(() {
                              f.failed = false;
                              f.progress = 0;
                            });
                            _upload(f);
                          },
                        ),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ]),
      ),
    );
  }
}

class _AddButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  const _AddButton({required this.icon, required this.label, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Material(
      color: c.recessed,
      borderRadius: BorderRadius.circular(16),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 12),
          child: Column(children: [
            Icon(icon, color: c.accentStrong),
            const SizedBox(height: 4),
            Text(label, style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w800)),
          ]),
        ),
      ),
    );
  }
}

class _FileThumb extends StatelessWidget {
  final _Pending file;
  final VoidCallback onRemove, onRetry;
  const _FileThumb({required this.file, required this.onRemove, required this.onRetry});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return ClipRRect(
      borderRadius: BorderRadius.circular(14),
      child: Stack(fit: StackFit.expand, children: [
        if (file.isPdf)
          Container(
            color: c.recessed,
            padding: const EdgeInsets.all(8),
            child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
              const Icon(Icons.picture_as_pdf_rounded, color: Color(0xFFE5484D), size: 34),
              const SizedBox(height: 4),
              Text(file.name, maxLines: 2, overflow: TextOverflow.ellipsis, textAlign: TextAlign.center,
                  style: T.tiny(context)),
            ]),
          )
        else
          Image.file(File(file.path), fit: BoxFit.cover, cacheWidth: 400),
        if (file.done == null && !file.failed)
          Container(
            color: Colors.black.withAlpha(110),
            alignment: Alignment.center,
            child: SizedBox(
              width: 34,
              height: 34,
              child: CircularProgressIndicator(
                  value: file.progress > 0 ? file.progress : null, strokeWidth: 3, color: Colors.white),
            ),
          ),
        if (file.failed)
          GestureDetector(
            onTap: onRetry,
            child: Container(
              color: Colors.black.withAlpha(140),
              alignment: Alignment.center,
              child: const Icon(Icons.refresh_rounded, color: Colors.white, size: 30),
            ),
          ),
        PositionedDirectional(
          top: 4,
          end: 4,
          child: GestureDetector(
            onTap: onRemove,
            child: Container(
              width: 24,
              height: 24,
              decoration: const BoxDecoration(color: Colors.black54, shape: BoxShape.circle),
              child: const Icon(Icons.close_rounded, color: Colors.white, size: 16),
            ),
          ),
        ),
        if (file.done != null)
          const PositionedDirectional(
            bottom: 4,
            start: 4,
            child: Icon(Icons.check_circle_rounded, color: Color(0xFF4ADE80), size: 20),
          ),
      ]),
    );
  }
}
