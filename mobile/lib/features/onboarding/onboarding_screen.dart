import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/study_help.dart' show kExplainNames;
import '../../data/models/models.dart';
import '../../state/family_providers.dart';
import '../../state/providers.dart';
import '../../widgets/app_text_field.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/brand_logo.dart';
import '../../widgets/count_stepper.dart';
import '../../widgets/glass_card.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/weekday_picker.dart';

class OnboardingScreen extends ConsumerStatefulWidget {
  final SessionInfo session;
  const OnboardingScreen({super.key, required this.session});

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  static const int _steps = 4;
  final _formBasics = GlobalKey<FormState>();
  late final TextEditingController _name = TextEditingController(text: widget.session.name ?? '');
  final _age = TextEditingController();
  final _phone = TextEditingController();

  int _step = 0;
  String _level = 'secondary';
  int _year = 1;
  String? _explain; // how lessons are explained; null = like the app's language
  double _weekdayHours = 3;
  double _weekendHours = 5;
  Set<int> _offDays = {};
  // slug -> chosen upload weekdays + lectures already given / already finished
  final Map<String, _SubjectDraft> _subjects = {};
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _age.dispose();
    _phone.dispose();
    super.dispose();
  }

  void _next() {
    if (_step == 0 && !(_formBasics.currentState?.validate() ?? false)) return;
    if (_step < _steps - 1) {
      setState(() => _step++);
    } else {
      _finish();
    }
  }

  Future<void> _finish() async {
    final actions = ref.read(actionsProvider);
    final lang = ref.read(localeProvider);
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await actions.completeOnboarding({
        'full_name': _name.text.trim(),
        'age': int.parse(_age.text.trim()),
        'phone_number': _phone.text.trim(),
        'academic_level': _level,
        'academic_year': 'year_$_year',
        'availability': {
          'weekday_hours': _weekdayHours,
          'weekend_hours': _weekendHours,
          'off_days': _offDays.toList()..sort(),
        },
      });
      // language is saved on the account too, so reminder notifications use it
      try {
        await actions.updateProfile({'language': lang, 'explain_lang': _explain ?? lang});
      } catch (_) {}
      for (final e in _subjects.entries) {
        await actions.addSubject(
          slug: e.key,
          uploadDays: e.value.days.toList()..sort(),
          offlineDays: const [],
          existingLectures: e.value.existing,
          finishedLectures: e.value.finished,
        );
      }
      actions.finishOnboarding(); // the gate now opens the app
    } on ApiException catch (e) {
      final s = ref.read(stringsProvider);
      if (mounted) setState(() => _error = e.network ? s('common.offline') : s('common.error'));
    } catch (_) {
      final s = ref.read(stringsProvider);
      if (mounted) setState(() => _error = s('common.error'));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  String _hours(S s, double v) => s('onb.hours_value', {'n': v % 1 == 0 ? v.toInt().toString() : v.toStringAsFixed(1)});

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final lang = ref.watch(localeProvider);

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 520),
            child: Column(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s3, Sp.s4, 0),
                  child: Row(
                    children: [
                      const BrandLogo(size: BrandLogoSize.sm),
                      const SizedBox(width: Sp.s3),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(s('onb.title'), style: T.h2(context)),
                            Text(s('onb.step', {'current': '${_step + 1}', 'total': '$_steps'}), style: T.small(context)),
                          ],
                        ),
                      ),
                      MasarkChip(
                        label: lang == 'ar' ? 'English' : 'العربية',
                        onTap: () => ref.read(localeProvider.notifier).set(lang == 'ar' ? 'en' : 'ar'),
                      ),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s3, Sp.s4, Sp.s2),
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(Rd.pill),
                    child: TweenAnimationBuilder<double>(
                      tween: Tween(begin: 0, end: (_step + 1) / _steps),
                      duration: Motion.slow,
                      curve: Motion.easeOut,
                      builder: (context, v, _) => LinearProgressIndicator(
                        value: v,
                        minHeight: 8,
                        backgroundColor: c.recessed,
                        valueColor: AlwaysStoppedAnimation(c.accent),
                      ),
                    ),
                  ),
                ),
                Expanded(
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.all(Sp.s4),
                    child: GlassCard(
                      child: AnimatedSwitcher(
                        duration: Motion.base,
                        switchInCurve: Motion.easeOut,
                        child: KeyedSubtree(key: ValueKey(_step), child: _stepBody(s)),
                      ),
                    ),
                  ),
                ),
                if (_step == 0) // a parent who signed in as a student by mistake
                  TextButton(
                      onPressed: _saving ? null : () => ref.read(familyActionsProvider).switchSide(true),
                      child: Text(s('fam.im_parent'))),
                if (_error != null)
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: Sp.s4),
                    child: Text(_error!, style: T.small(context).copyWith(color: c.bad)),
                  ),
                Padding(
                  padding: const EdgeInsets.all(Sp.s4),
                  child: Row(
                    children: [
                      if (_step > 0) ...[
                        Expanded(
                          child: BrandButton(
                            label: s('common.back'),
                            kind: BrandButtonKind.ghost,
                            onPressed: _saving ? null : () => setState(() => _step--),
                          ),
                        ),
                        const SizedBox(width: Sp.s3),
                      ],
                      Expanded(
                        flex: 2,
                        child: BrandButton(
                          label: _step == _steps - 1 ? s('common.finish') : s('common.next'),
                          loading: _saving,
                          onPressed: _saving ? null : _next,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _stepBody(S s) {
    switch (_step) {
      case 0:
        return _basics(s);
      case 1:
        return _levelStep(s);
      case 2:
        return _availability(s);
      default:
        return _subjectsStep(s);
    }
  }

  Widget _basics(S s) {
    return Form(
      key: _formBasics,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          AppTextField(
            controller: _name,
            label: s('onb.full_name'),
            textInputAction: TextInputAction.next,
            prefixIcon: Icons.person_outline_rounded,
            validator: (v) => (v ?? '').trim().length < 2 ? s('onb.err.name') : null,
          ),
          AppTextField(
            controller: _age,
            label: s('onb.age'),
            keyboardType: TextInputType.number,
            textInputAction: TextInputAction.next,
            prefixIcon: Icons.cake_outlined,
            ltr: true,
            maxLength: 2,
            validator: (v) {
              final n = int.tryParse((v ?? '').trim());
              return (n == null || n < 8 || n > 25) ? s('onb.err.age') : null;
            },
          ),
          AppTextField(
            controller: _phone,
            label: s('onb.phone'),
            keyboardType: TextInputType.phone,
            textInputAction: TextInputAction.done,
            prefixIcon: Icons.phone_outlined,
            ltr: true,
            maxLength: 20,
            validator: (v) {
              final digits = (v ?? '').replaceAll(RegExp(r'[^0-9+]'), '');
              return digits.length < 8 ? s('onb.err.phone') : null;
            },
          ),
        ],
      ),
    );
  }

  Widget _levelStep(S s) {
    final style = _explain ?? ref.watch(localeProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(s('onb.level'), style: T.h3(context)),
        const SizedBox(height: Sp.s3),
        Wrap(spacing: 8, runSpacing: 8, children: [
          MasarkChip(label: s('onb.level.prep'), selected: _level == 'prep', onTap: () => setState(() => _level = 'prep')),
          MasarkChip(
              label: s('onb.level.secondary'),
              selected: _level == 'secondary',
              onTap: () => setState(() => _level = 'secondary')),
        ]),
        const SizedBox(height: Sp.s5),
        Text(s('onb.year'), style: T.h3(context)),
        const SizedBox(height: Sp.s3),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final y in [1, 2, 3])
            MasarkChip(label: s('onb.year.$y'), selected: _year == y, onTap: () => setState(() => _year = y)),
        ]),
        const SizedBox(height: Sp.s5),
        Text(s('style.title'), style: T.h3(context)),
        const SizedBox(height: Sp.s3),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final e in kExplainNames.entries)
            MasarkChip(label: e.value, selected: style == e.key, onTap: () => setState(() => _explain = e.key)),
        ]),
        const SizedBox(height: Sp.s2),
        Text(s('style.$style'), style: T.small(context)),
      ],
    );
  }

  Widget _availability(S s) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(s('onb.avail_title'), style: T.h3(context)),
        const SizedBox(height: Sp.s4),
        Row(children: [
          Expanded(child: Text(s('onb.weekday_hours'), style: T.small(context))),
          Text(_hours(s, _weekdayHours), style: T.h3(context)),
        ]),
        Slider(
          value: _weekdayHours,
          min: 0,
          max: 12,
          divisions: 24,
          onChanged: (v) => setState(() => _weekdayHours = v),
        ),
        const SizedBox(height: Sp.s2),
        Row(children: [
          Expanded(child: Text(s('onb.weekend_hours'), style: T.small(context))),
          Text(_hours(s, _weekendHours), style: T.h3(context)),
        ]),
        Slider(
          value: _weekendHours,
          min: 0,
          max: 12,
          divisions: 24,
          onChanged: (v) => setState(() => _weekendHours = v),
        ),
        const SizedBox(height: Sp.s4),
        Text(s('onb.off_days'), style: T.small(context)),
        const SizedBox(height: Sp.s3),
        WeekdayPicker(selected: _offDays, s: s, onChanged: (v) => setState(() => _offDays = v)),
      ],
    );
  }

  Widget _subjectsStep(S s) {
    final c = context.c;
    final lang = ref.watch(localeProvider);
    final catalog = ref.watch(catalogProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(s('onb.subjects_title'), style: T.h3(context)),
        const SizedBox(height: Sp.s2),
        Text(s('onb.subjects_hint'), style: T.muted(context)),
        const SizedBox(height: Sp.s4),
        catalog.when(
          loading: () => const Center(child: Padding(padding: EdgeInsets.all(Sp.s5), child: CircularProgressIndicator())),
          error: (_, __) => Column(children: [
            Text(s('common.error'), style: T.muted(context)),
            const SizedBox(height: Sp.s3),
            BrandButton(label: s('common.retry'), block: false, onPressed: () => ref.invalidate(catalogProvider)),
          ]),
          data: (items) => Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Wrap(spacing: 8, runSpacing: 8, children: [
                for (final it in items)
                  MasarkChip(
                    label: it.name(lang),
                    dot: Color(hexToArgb(it.color)),
                    selected: _subjects.containsKey(it.slug),
                    onTap: () => setState(() {
                      if (_subjects.containsKey(it.slug)) {
                        _subjects.remove(it.slug);
                      } else {
                        _subjects[it.slug] = _SubjectDraft();
                      }
                    }),
                  ),
              ]),
              const SizedBox(height: Sp.s4),
              for (final it in items.where((e) => _subjects.containsKey(e.slug)))
                Container(
                  margin: const EdgeInsets.only(bottom: Sp.s3),
                  padding: const EdgeInsets.all(Sp.s4),
                  decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.md)),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(it.name(lang), style: T.h3(context)),
                      const SizedBox(height: Sp.s1),
                      Text(s('subj.upload_days'), style: T.small(context)),
                      const SizedBox(height: Sp.s3),
                      WeekdayPicker(
                        selected: _subjects[it.slug]?.days ?? {},
                        s: s,
                        onChanged: (v) => setState(() => _subjects[it.slug]?.days = v),
                      ),
                      const SizedBox(height: Sp.s4),
                      CountStepper(
                        label: s('subj.existing'),
                        hint: s('subj.existing_hint'),
                        value: _subjects[it.slug]?.existing ?? 0,
                        onChanged: (v) => setState(() {
                          final d = _subjects[it.slug]!;
                          d.existing = v;
                          if (d.finished > v) d.finished = v;
                        }),
                      ),
                      AnimatedSize(
                        duration: Motion.base,
                        curve: Motion.easeOut,
                        child: (_subjects[it.slug]?.existing ?? 0) == 0
                            ? const SizedBox(width: double.infinity)
                            : Padding(
                                padding: const EdgeInsets.only(top: Sp.s3),
                                child: CountStepper(
                                  label: s('subj.finished'),
                                  hint: s('subj.finished_hint'),
                                  value: _subjects[it.slug]!.finished,
                                  max: _subjects[it.slug]!.existing,
                                  onChanged: (v) => setState(() => _subjects[it.slug]!.finished = v),
                                ),
                              ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

/// One subject picked during onboarding.
class _SubjectDraft {
  Set<int> days = {};
  int existing = 0; // lectures already given
  int finished = 0; // of those, fully done (watched + homework)
}
