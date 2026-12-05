import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../data/models/models.dart';
import '../../state/providers.dart';
import '../../widgets/app_text_field.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/count_stepper.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/weekday_picker.dart';

/// Add a subject (pick from the catalog or type your own) and set its weekly schedule.
/// With [editing] set it only edits the schedule and exam date of an existing subject.
class AddSubjectScreen extends ConsumerStatefulWidget {
  final Subject? editing;
  const AddSubjectScreen({super.key, this.editing});

  @override
  ConsumerState<AddSubjectScreen> createState() => _AddSubjectScreenState();
}

class _AddSubjectScreenState extends ConsumerState<AddSubjectScreen> {
  final _custom = TextEditingController();
  String? _slug; // chosen catalog subject
  late Set<int> _upload = {...?widget.editing?.uploadDays};
  late Set<int> _offline = {...?widget.editing?.offlineDays};
  DateTime? _exam;
  int _existing = 0; // lectures already given before adding the subject
  int _finished = 0; // of those, fully done
  bool _saving = false;

  bool get _editing => widget.editing != null;

  @override
  void initState() {
    super.initState();
    _exam = parseDay(widget.editing?.examDate);
  }

  @override
  void dispose() {
    _custom.dispose();
    super.dispose();
  }

  Future<void> _pickExam() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _exam ?? now.add(const Duration(days: 30)),
      firstDate: now,
      lastDate: now.add(const Duration(days: 400)),
    );
    if (picked != null) setState(() => _exam = dateOnly(picked));
  }

  Future<void> _save() async {
    final s = ref.read(stringsProvider);
    final actions = ref.read(actionsProvider);
    if (!_editing && _slug == null && _custom.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('subj.pick_one'))));
      return;
    }
    setState(() => _saving = true);
    try {
      if (_editing) {
        await actions.updateSubject(widget.editing!.id, {
          'upload_days': _upload.toList()..sort(),
          'offline_days': _offline.toList()..sort(),
          'exam_date': _exam == null ? null : toIso(_exam!),
        });
      } else {
        await actions.addSubject(
          slug: _slug,
          name: _slug == null ? _custom.text : null,
          uploadDays: _upload.toList()..sort(),
          offlineDays: _offline.toList()..sort(),
          examDateIso: _exam == null ? null : toIso(_exam!),
          existingLectures: _existing,
          finishedLectures: _finished,
        );
      }
      if (!mounted) return;
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('subj.saved'))));
    } on ApiException catch (e) {
      if (mounted) {
        final msg = e.status == 409 ? s('subj.exists') : (e.network ? s('common.offline') : s('common.error'));
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final lang = ref.watch(localeProvider);
    final catalog = ref.watch(catalogProvider);
    final taken = (ref.watch(subjectsProvider).valueOrNull ?? const <Subject>[]).map((e) => e.slug).toSet();

    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(Sp.s2, Sp.s2, Sp.s4, 0),
              child: Row(children: [
                IconButton(
                  icon: Icon(Icons.arrow_back_rounded, color: c.ink900),
                  onPressed: () => Navigator.of(context).pop(),
                ),
                Expanded(child: Text(_editing ? widget.editing!.name : s('subj.add'), style: T.h2(context))),
              ]),
            ),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(Sp.s4),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (!_editing)
                      GlassCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(s('subj.pick'), style: T.h3(context)),
                            const SizedBox(height: Sp.s3),
                            catalog.when(
                              loading: () => const Center(child: CircularProgressIndicator()),
                              error: (_, __) => BrandButton(
                                  label: s('common.retry'), block: false, onPressed: () => ref.invalidate(catalogProvider)),
                              data: (items) => Wrap(spacing: 8, runSpacing: 8, children: [
                                for (final it in items)
                                  MasarkChip(
                                    label: it.name(lang),
                                    dot: Color(hexToArgb(it.color)),
                                    selected: _slug == it.slug,
                                    onTap: taken.contains(it.slug)
                                        ? null
                                        : () => setState(() {
                                              _slug = _slug == it.slug ? null : it.slug;
                                              if (_slug != null) _custom.clear();
                                            }),
                                  ),
                              ]),
                            ),
                            const SizedBox(height: Sp.s5),
                            Text(s('subj.custom'), style: T.h3(context)),
                            const SizedBox(height: Sp.s3),
                            AppTextField(
                              controller: _custom,
                              hint: s('subj.custom_hint'),
                              maxLength: 60,
                              onChanged: (v) {
                                if (v.isNotEmpty && _slug != null) setState(() => _slug = null);
                              },
                            ),
                          ],
                        ),
                      ),
                    const SizedBox(height: Sp.s4),
                    GlassCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(s('subj.upload_days'), style: T.h3(context)),
                          const SizedBox(height: 2),
                          Text(s('subj.upload_hint'), style: T.small(context)),
                          const SizedBox(height: Sp.s3),
                          WeekdayPicker(selected: _upload, s: s, onChanged: (v) => setState(() => _upload = v)),
                          const SizedBox(height: Sp.s5),
                          Text(s('subj.offline_days'), style: T.h3(context)),
                          const SizedBox(height: 2),
                          Text(s('subj.offline_hint'), style: T.small(context)),
                          const SizedBox(height: Sp.s3),
                          WeekdayPicker(selected: _offline, s: s, onChanged: (v) => setState(() => _offline = v)),
                        ],
                      ),
                    ),
                    if (!_editing) ...[
                      const SizedBox(height: Sp.s4),
                      GlassCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Text(s('subj.progress_so_far'), style: T.h3(context)),
                            const SizedBox(height: Sp.s3),
                            CountStepper(
                              label: s('subj.existing'),
                              hint: s('subj.existing_hint'),
                              value: _existing,
                              onChanged: (v) => setState(() {
                                _existing = v;
                                if (_finished > v) _finished = v;
                              }),
                            ),
                            AnimatedSize(
                              duration: Motion.base,
                              curve: Motion.easeOut,
                              child: _existing == 0
                                  ? const SizedBox(width: double.infinity)
                                  : Padding(
                                      padding: const EdgeInsets.only(top: Sp.s4),
                                      child: CountStepper(
                                        label: s('subj.finished'),
                                        hint: s('subj.finished_hint'),
                                        value: _finished,
                                        max: _existing,
                                        onChanged: (v) => setState(() => _finished = v),
                                      ),
                                    ),
                            ),
                          ],
                        ),
                      ),
                    ],
                    const SizedBox(height: Sp.s4),
                    GlassCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('${s('subj.exam_date')} (${s('common.optional')})', style: T.h3(context)),
                          const SizedBox(height: 2),
                          Text(s('subj.exam_hint'), style: T.small(context)),
                          const SizedBox(height: Sp.s3),
                          Wrap(spacing: 8, runSpacing: 8, children: [
                            MasarkChip(
                              label: _exam == null ? s('subj.no_exam') : relativeDay(toIso(_exam!), s),
                              icon: Icons.event_rounded,
                              selected: _exam != null,
                              onTap: _pickExam,
                            ),
                            if (_exam != null)
                              MasarkChip(label: s('common.delete'), icon: Icons.close_rounded, onTap: () => setState(() => _exam = null)),
                          ]),
                        ],
                      ),
                    ),
                    const SizedBox(height: Sp.s5),
                    BrandButton(label: s('subj.save'), loading: _saving, onPressed: _saving ? null : _save),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
