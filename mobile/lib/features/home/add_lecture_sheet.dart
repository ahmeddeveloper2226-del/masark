import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/dates.dart';
import '../../state/providers.dart';
import '../../widgets/app_text_field.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/masark_chip.dart';

/// Add a lecture: used for an empty scheduled slot ("it was uploaded") and for any manual add.
/// Online lecture -> watch + homework. In-person lecture -> homework only.
Future<bool?> showAddLectureSheet(
  BuildContext context, {
  required String enrollmentId,
  required String subjectName,
  DateTime? initialDate,
  bool offline = false,
}) {
  return showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    builder: (_) => _AddLectureSheet(
      enrollmentId: enrollmentId,
      subjectName: subjectName,
      initialDate: initialDate ?? DateTime.now(),
      initialOffline: offline,
    ),
  );
}

class _AddLectureSheet extends ConsumerStatefulWidget {
  final String enrollmentId, subjectName;
  final DateTime initialDate;
  final bool initialOffline;
  const _AddLectureSheet({
    required this.enrollmentId,
    required this.subjectName,
    required this.initialDate,
    required this.initialOffline,
  });

  @override
  ConsumerState<_AddLectureSheet> createState() => _AddLectureSheetState();
}

class _AddLectureSheetState extends ConsumerState<_AddLectureSheet> {
  late bool _offline = widget.initialOffline;
  late DateTime _date = dateOnly(widget.initialDate);
  final _title = TextEditingController();
  final _url = TextEditingController();
  final _duration = TextEditingController();
  final _hwMin = TextEditingController();
  bool _saving = false;

  @override
  void dispose() {
    _title.dispose();
    _url.dispose();
    _duration.dispose();
    _hwMin.dispose();
    super.dispose();
  }

  Future<void> _pickDate() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: now.subtract(const Duration(days: 180)),
      lastDate: now.add(const Duration(days: 400)),
    );
    if (picked != null) setState(() => _date = dateOnly(picked));
  }

  Future<void> _save() async {
    final s = ref.read(stringsProvider);
    setState(() => _saving = true);
    try {
      await ref.read(actionsProvider).addLecture(
            widget.enrollmentId,
            offline: _offline,
            dateIso: toIso(_date),
            title: _title.text,
            url: _url.text,
            durationMin: int.tryParse(_duration.text.trim()),
            homeworkMin: int.tryParse(_hwMin.text.trim()),
          );
      if (!mounted) return;
      Navigator.of(context).pop(true);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s('lec.added'))));
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.network ? s('common.offline') : s('common.error'))));
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final digits = [FilteringTextInputFormatter.digitsOnly];

    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: Container(
        decoration: BoxDecoration(
          color: c.card,
          borderRadius: const BorderRadius.vertical(top: Radius.circular(Rd.lg)),
          border: Border.all(color: c.border),
        ),
        child: SafeArea(
          top: false,
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(Sp.s5, Sp.s3, Sp.s5, Sp.s5),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Center(
                  child: Container(
                    width: 44,
                    height: 5,
                    decoration: BoxDecoration(color: c.border, borderRadius: BorderRadius.circular(Rd.pill)),
                  ),
                ),
                const SizedBox(height: Sp.s4),
                Text(s('lec.sheet_title'), style: T.h2(context)),
                Text(widget.subjectName, style: T.muted(context)),
                const SizedBox(height: Sp.s4),
                Text(s('lec.type'), style: T.small(context)),
                const SizedBox(height: Sp.s2),
                Wrap(spacing: 8, children: [
                  MasarkChip(
                      label: s('home.slot_online'),
                      icon: Icons.play_circle_outline_rounded,
                      selected: !_offline,
                      onTap: () => setState(() => _offline = false)),
                  MasarkChip(
                      label: s('home.slot_offline'),
                      icon: Icons.school_outlined,
                      selected: _offline,
                      onTap: () => setState(() => _offline = true)),
                ]),
                if (_offline)
                  Padding(
                    padding: const EdgeInsets.only(top: Sp.s2),
                    child: Text(s('lec.offline_note'), style: T.small(context)),
                  ),
                const SizedBox(height: Sp.s4),
                Text(s('lec.date'), style: T.small(context)),
                const SizedBox(height: Sp.s2),
                Align(
                  alignment: AlignmentDirectional.centerStart,
                  child: MasarkChip(
                    label: relativeDay(toIso(_date), s),
                    icon: Icons.calendar_today_rounded,
                    onTap: _pickDate,
                  ),
                ),
                const SizedBox(height: Sp.s4),
                AppTextField(
                    controller: _title,
                    label: '${s('lec.title')} (${s('common.optional')})',
                    hint: s('lec.lesson_hint'),
                    maxLength: 120),
                if (!_offline) ...[
                  AppTextField(
                    controller: _url,
                    label: '${s('lec.link')} (${s('common.optional')})',
                    keyboardType: TextInputType.url,
                    ltr: true,
                    prefixIcon: Icons.link_rounded,
                  ),
                  AppTextField(
                    controller: _duration,
                    label: '${s('lec.duration')} (${s('common.optional')})',
                    keyboardType: TextInputType.number,
                    formatters: digits,
                    maxLength: 3,
                    ltr: true,
                  ),
                ],
                AppTextField(
                  controller: _hwMin,
                  label: '${s('lec.hw_min')} (${s('common.optional')})',
                  keyboardType: TextInputType.number,
                  formatters: digits,
                  maxLength: 3,
                  ltr: true,
                ),
                BrandButton(label: s('lec.add'), loading: _saving, onPressed: _saving ? null : _save),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
