// Pure-Dart unit tests (no Firebase, no emulator). Run:  flutter test
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/l10n/string_data.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/core/utils/calc_engine.dart';
import 'package:masark/core/utils/dates.dart';
import 'package:masark/core/utils/version.dart';
import 'package:masark/data/models/models.dart';
import 'package:masark/features/home/insights.dart';
import 'package:masark/widgets/subject_group.dart';

void main() {
  group('translations', () {
    test('Arabic and English have exactly the same keys', () {
      expect(kArabic.keys.toSet(), kEnglish.keys.toSet());
    });

    test('no value is empty', () {
      for (final e in {...kArabic.entries, ...kEnglish.entries}) {
        expect(e.value.trim().isNotEmpty, true, reason: e.key);
      }
    });

    test('placeholders are filled and identical in both languages', () {
      final ph = RegExp(r'\{(\w+)\}');
      for (final k in kEnglish.keys) {
        final en = ph.allMatches(kEnglish[k]!).map((m) => m.group(1)).toSet();
        final ar = ph.allMatches(kArabic[k]!).map((m) => m.group(1)).toSet();
        expect(ar, en, reason: k);
      }
      const en = S('en'), ar = S('ar');
      expect(en('home.greeting', {'name': 'Ali'}), 'Hi Ali');
      expect(ar('onb.step', {'current': '2', 'total': '4'}), 'خطوة 2 من 4');
    });

    test('unknown key falls back to the key itself', () {
      const en = S('en');
      expect(en('does.not.exist'), 'does.not.exist');
    });

    test('weekdays: 0 = Monday, Saturday-first order', () {
      const en = S('en'), ar = S('ar');
      expect(en.dayShort(0), 'Mon');
      expect(en.dayLong(6), 'Sunday');
      expect(ar.dayShort(5), 'سبت');
      expect(kWeekOrder.first, 5); // Saturday
      expect(kWeekOrder.toSet().length, 7);
    });
  });

  group('versions', () {
    test('compareVersions', () {
      expect(compareVersions('1.0.0', '1.0.1') < 0, true);
      expect(compareVersions('1.2', '1.2.0'), 0);
      expect(compareVersions('2.0.0+5', '1.9.9') > 0, true);
      expect(compareVersions('1.10.0', '1.9.0') > 0, true);
    });
  });

  group('dates', () {
    final now = DateTime(2026, 12, 2); // Wednesday
    const en = S('en');

    test('parse and format', () {
      expect(parseDay('2026-12-02'), DateTime(2026, 12, 2));
      expect(parseDay('nope'), null);
      expect(toIso(DateTime(2026, 1, 5)), '2026-01-05');
    });

    test('relativeDay', () {
      expect(relativeDay('2026-12-02', en, now: now), 'Today');
      expect(relativeDay('2026-12-01', en, now: now), 'Yesterday');
      expect(relativeDay('2026-12-03', en, now: now), 'Tomorrow');
      expect(relativeDay('2026-12-07', en, now: now), 'Monday 7/12');
    });

    test('dueText', () {
      expect(dueText('2026-12-02', false, en, now: now), 'Due today');
      expect(dueText('2026-12-03', false, en, now: now), 'Due tomorrow');
      expect(dueText('2026-12-04', false, en, now: now), 'Due Friday 4/12');
      expect(dueText('2026-12-01', true, en, now: now), '1 day overdue');
      expect(dueText('2026-11-30', true, en, now: now), '2 days overdue');
      expect(dueText(null, false, en, now: now), '');
    });
  });

  group('models', () {
    test('hexToArgb', () {
      expect(hexToArgb('#14B8A2'), 0xFF14B8A2);
      expect(hexToArgb('zz'), 0xFF14B8A2);
    });

    test('TodayData parses tasks and counts', () {
      final d = TodayData.fromJson({
        'tasks': [
          {
            'enrollment_id': 'e1', 'lecture_id': 'l1', 'subject_name': 'Physics', 'subject_slug': 'physics',
            'color_accent': '#0EA5E9', 'lecture_title': 'Lecture 3', 'lecture_number': 3, 'kind': 'watch',
            'due': '2026-12-03', 'overdue': false,
          },
          {
            'enrollment_id': 'e1', 'lecture_id': 'l1', 'subject_name': 'Physics', 'subject_slug': 'physics',
            'color_accent': '#0EA5E9', 'lecture_title': 'Lecture 3', 'lecture_number': 3, 'kind': 'homework',
            'due': '2026-12-03', 'overdue': true,
          },
        ],
        'pending_slots': 2, 'watch_left': 1, 'homework_left': 1, 'overdue': 1,
      });
      expect(d.left, 2);
      expect(d.tasks.first.isWatch, true);
      expect(d.tasks.last.key, 'l1:homework');
      expect(d.pendingSlots, 2);
    });

    test('Lecture: offline has no watch task', () {
      final l = Lecture.fromJson({
        'id': 'l9', 'enrollment_id': 'e1', 'title': 'Offline lecture 2', 'type': 'offline', 'number': 2,
        'watch_done': null, 'homework_done': false, 'is_completed': false,
      });
      expect(l.offline, true);
      expect(l.watchDone, null);
    });

    test('models tolerate missing fields', () {
      expect(Profile.fromJson({}).reminderTime, '18:00');
      expect(Profile.fromJson({'full_name': 'Ali Hassan'}).firstName, 'Ali');
      expect(Subject.fromJson({}).uploadDays, isEmpty);
      expect(RemoteConfig.fromJson({}).maintenance, false);
      expect(Progress.fromJson({'percent': 42}).percent, 42.0);
    });

    test('StudyPlan parses tasks, notes, warnings and ticks', () {
      final p = StudyPlan.fromJson({
        'week_start': '2026-11-28', 'week_end': '2026-12-04', 'generated_by': 'ai+code',
        'summary_ar': 'أسبوع خفيف', 'summary_en': 'A light week',
        'tasks': [
          {'id': '2026-11-28_0', 'day': '2026-12-02', 'subject_slug': 'physics', 'subject_name': 'Physics',
           'kind': 'watch', 'estimated_minutes': 45, 'is_done': false, 'reason': 'overdue'},
          {'id': '2026-11-28_1', 'day': '2026-12-03', 'subject_slug': 'math', 'subject_name': 'Math',
           'kind': 'homework', 'estimated_minutes': 30, 'is_done': true},
        ],
        'day_notes': {'2026-12-02': {'ar': 'ابدأ بالفيزياء', 'en': 'Start with physics'}},
        'warnings': [{'code': 'overload', 'ar': 'x', 'en': 'y'}],
      });
      expect(p.days, ['2026-12-02', '2026-12-03']);
      expect(p.doneCount, 1);
      expect(p.minutesLeft, 45);
      expect(p.summary.of('en'), 'A light week');
      expect(p.dayNotes['2026-12-02']!.of('ar'), 'ابدأ بالفيزياء');
      expect(p.warnings.single.text.of('en'), 'y');
      final ticked = p.withTask(p.tasks.first.copyWith(isDone: true));
      expect(ticked.doneCount, 2);
      expect(ticked.minutesLeft, 0);
    });
  });

  group('calculator', () {
    double ev(String e, {bool deg = true}) => CalcEngine(degrees: deg).evaluate(e);

    test('precedence, powers and implicit multiplication', () {
      expect(ev('2+3×4'), 14);
      expect(ev('2^3^2'), 512);
      expect(ev('−2^2'), -4);
      expect(ev('2(3+4)'), 14);
      expect(ev('(1+2'), 3); // a missing ")" is fine
      expect(formatCalc(ev('2π')), formatCalc(6.283185307179586));
    });

    test('functions in degrees and radians', () {
      expect(ev('sin(30)'), closeTo(0.5, 1e-12));
      expect(ev('sin(180)'), 0);
      expect(ev('cos(π)', deg: false), closeTo(-1, 1e-12));
      expect(ev('log(1000)'), closeTo(3, 1e-12));
      expect(ev('√16+5!'), 124);
      expect(ev('50%'), 0.5);
    });

    test('errors', () {
      expect(() => ev('1÷0'), throwsA(isA<CalcError>()));
      expect(() => ev('√(−1)'), throwsA(isA<CalcError>()));
      expect(() => ev('2+'), throwsA(isA<CalcError>()));
      expect(() => ev('tan(90)'), throwsA(isA<CalcError>()));
    });

    test('formatting and the quadratic solver', () {
      expect(formatCalc(0.1 + 0.2), '0.3');
      expect(formatCalc(12), '12');
      expect(solveQuadratic(1, -3, 2), ['2', '1']);
      expect(solveQuadratic(1, 2, 1), ['-1']);
      expect(solveQuadratic(1, 0, 1), ['1i', '-1i']);
    });
  });

  group('home insights', () {
    // Wednesday 2 Dec 2026, 18:00; the week (Saturday-first) started Sat 28 Nov
    final now = DateTime(2026, 12, 2, 18);
    Lecture done(String day, {String? due}) => Lecture(
          id: day,
          enrollmentId: 'e',
          title: 'L',
          isCompleted: true,
          homeworkDue: due,
          completedAt: DateTime.parse('${day}T10:00:00'),
        );

    test('streak, this week vs last week, on-time rate', () {
      final ins = StudyInsights.compute([
        done('2026-12-02', due: '2026-12-03'), // today, on time
        done('2026-12-01', due: '2026-11-30'), // yesterday, late
        done('2026-11-30'),
        done('2026-11-28'), // Saturday: this week, but the streak broke on Sunday 29
        done('2026-11-25', due: '2026-11-26'), // last week, on time
        const Lecture(id: 'x', enrollmentId: 'e', title: 'open'), // not done: ignored
      ], now);
      expect(ins.streak, 3); // Mon 30, Tue 1, Wed 2
      expect(ins.thisWeek, 4);
      expect(ins.lastWeek, 1);
      expect(ins.onTimeRate, closeTo(2 / 3, 1e-9));
      expect(ins.daily.length, StudyInsights.window);
      expect(ins.daily.last, 1);
      expect(ins.total, 5);
    });

    test('a day without study yet today keeps yesterday\'s streak; nothing judged -> null', () {
      final ins = StudyInsights.compute([done('2026-12-01'), done('2026-11-30')], now);
      expect(ins.streak, 2);
      expect(ins.onTimeRate, isNull);
    });
  });

  test('fmtMinutes', () {
    expect(fmtMinutes(45, const S('en')), '45m');
    expect(fmtMinutes(135, const S('en')), '2h 15m');
    expect(fmtMinutes(120, const S('en')), '2h');
    expect(fmtMinutes(90, const S('ar')), '1 س 30 د');
  });

  group('grouping by subject', () {
    test('one group per subject, in first-seen (urgency) order, items keep their order', () {
      final tasks = [
        ('math', 'L3 watch'), ('physics', 'L1 hw'), ('math', 'L3 hw'), ('bio', 'L2'), ('physics', 'L2 watch'),
      ];
      final groups = groupBySubject(tasks, (t) => t.$1);
      expect(groups.map((g) => g.first.$1).toList(), ['math', 'physics', 'bio']);
      expect(groups[0].map((t) => t.$2).toList(), ['L3 watch', 'L3 hw']);
      expect(groups[1].map((t) => t.$2).toList(), ['L1 hw', 'L2 watch']);
      expect(groupBySubject(const <String>[], (s) => s), isEmpty);
    });

    test('Today tasks group by enrollment', () {
      final d = TodayData.fromJson({
        'tasks': [
          for (final (e, l, k) in [('e1', 'l1', 'watch'), ('e2', 'l7', 'homework'), ('e1', 'l1', 'homework')])
            {'enrollment_id': e, 'lecture_id': l, 'subject_name': e, 'subject_slug': e, 'color_accent': '#0EA5E9',
             'lecture_title': l, 'lecture_number': 1, 'kind': k, 'due': null, 'overdue': false},
        ],
      });
      final groups = groupBySubject(d.tasks, (t) => t.enrollmentId);
      expect(groups.length, 2);
      expect(groups.first.map((t) => t.key).toList(), ['l1:watch', 'l1:homework']);
    });
  });

  test('ExplainReply: a passed test reports the lecture as completed', () {
    final r = ExplainReply.fromJson({'reply': 'done', 'lecture_completed': true,
      'quiz': {'phase': 'done', 'questions': ['a', 'b'], 'index': 2, 'score': 2, 'results': []}});
    expect(r.lectureCompleted, true);
    expect(ExplainReply.fromJson({'reply': 'x'}).lectureCompleted, false);
  });
}
