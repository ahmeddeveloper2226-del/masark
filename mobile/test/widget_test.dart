// Pure-Dart unit tests (no Firebase, no emulator). Run:  flutter test
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/api/offline_store.dart';
import 'package:masark/data/models/academic.dart';
import 'package:masark/data/models/social.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:masark/core/l10n/string_data.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/core/utils/calc_engine.dart';
import 'package:masark/core/utils/dates.dart';
import 'package:masark/core/utils/version.dart';
import 'package:masark/data/models/models.dart';
import 'package:masark/features/home/insights.dart';
import 'package:masark/features/subjects/topic_picker.dart';
import 'package:masark/widgets/subject_group.dart';

void main() {
  group('academic record', () {
    test('every status, kind and source the server can send has a name', () {
      for (final k in [
        for (final x in ['recurring', 'weak', 'improving', 'ok', 'resolved', 'strong']) 'aca.st_$x',
        for (final x in ['understanding_test', 'review', 'practice', 'exam', 'homework', 'reassessment', 'training'])
          'aca.kind_$x',
        for (final x in ['masark_test', 'masark_review', 'masark_practice', 'student_upload', 'self_rating', 'teacher',
          'sahahly']) 'aca.src_$x',
        for (final x in ['progress', 'results', 'plan']) 'acc.scope_$x',
        'acc.act_linked', 'acc.act_ended',
      ]) {
        expect(kEnglish.containsKey(k), true, reason: k);
      }
    });

    test('profile parsing', () {
      final p = AcademicProfile.fromJson({
        'subjects': [{'subject_name': 'Physics', 'level': 0.42, 'topics': 3, 'needs_work': 1}],
        'needs_work': [{'topic_id': 'a', 'name': 'Ohm', 'status': 'weak', 'estimate': 0.4, 'count': 3,
          'history': [{'status': 'weak', 'estimate': 0.4, 'at': '2026-12-01T10:00:00+00:00'}]}],
        'recent': [
          {'id': '1', 'kind': 'exam', 'source': 'teacher', 'title': 'P1', 'marks': 7, 'max_marks': 10, 'score': 0.7},
          {'id': '2', 'kind': 'review', 'source': 'masark_review', 'title': 'L1', 'score': 0.5},
        ],
      });
      expect(p.needsWork.single.history.single.status, 'weak');
      expect(p.recent.map((r) => r.result), ['7/10', '50%']);
      expect(AcademicProfile.fromJson(const {}).isEmpty, true);
    });

    test('topic search treats alef and ta marbuta variants as the same letter', () {
      expect(foldForSearch('الأُسس'), foldForSearch('الاسس'));
      expect(foldForSearch('الدائرة'), foldForSearch('الدائره'));
    });
  });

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

  group('offline mode', () {
    Future<OfflineStore> store() async {
      SharedPreferences.setMockInitialValues({});
      return OfflineStore(await SharedPreferences.getInstance(), () => 'u1');
    }

    test('a tick made offline is queued and shown at once in every saved list', () async {
      final box = await store();
      box.save('/home/today', {
        'tasks': [
          {'lecture_id': 'l1', 'kind': 'watch', 'overdue': true},
          {'lecture_id': 'l1', 'kind': 'homework', 'overdue': false},
          {'lecture_id': 'l2', 'kind': 'homework', 'overdue': true},
        ],
        'watch_left': 1, 'homework_left': 2, 'overdue': 2,
      });
      box.save('/subjects/e1/lectures', [
        {'id': 'l1', 'watch_done': false, 'homework_done': false, 'is_completed': false},
      ]);
      box.save('/study-plan/current', {
        'tasks': [
          {'id': 't1', 'enrollment_id': 'e1', 'lecture_id': 'l1', 'kind': 'watch', 'is_done': false},
        ],
      });
      expect(OfflineStore.canQueue('PATCH', '/subjects/e1/lectures/l1'), true);
      expect(OfflineStore.canQueue('POST', '/community/posts'), false);

      box.enqueue('PATCH', '/subjects/e1/lectures/l1', body: {'watch_done': true});
      final today = box.read('/home/today') as Map;
      expect((today['tasks'] as List).length, 2);
      expect(today['watch_left'], 0);
      expect(today['overdue'], 1);
      expect((box.read('/subjects/e1/lectures') as List).first['watch_done'], true);
      expect(((box.read('/study-plan/current') as Map)['tasks'] as List).first['is_done'], true);

      // ticking the plan task for homework marks the lecture done everywhere
      box.save('/study-plan/current', {
        'tasks': [
          {'id': 't2', 'enrollment_id': 'e1', 'lecture_id': 'l1', 'kind': 'homework', 'is_done': false},
        ],
      });
      box.enqueue('PATCH', '/study-plan/tasks/t2', query: {'is_done': true});
      expect((box.read('/subjects/e1/lectures') as List).first['is_completed'], true);
      expect(box.outbox.length, 2);
      box.dropFirst();
      expect(box.outbox.single['path'], '/study-plan/tasks/t2');
    });

    test('saved answers are per account', () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      OfflineStore(prefs, () => 'a').save('/subjects', [1]);
      expect(OfflineStore(prefs, () => 'b').read('/subjects'), isNull);
      expect(OfflineStore.keyFor('/x', {'b': 2, 'a': 1}), '/x?a=1&b=2');
    });
  });

  group('learning & community models', () {
    test('catch-up plan', () {
      final cu = CatchUp.fromJson({
        'behind': true, 'overdue_items': 4, 'overdue_minutes': 200,
        'plan': {
          'start': '2026-12-02', 'done_items': 1, 'total_items': 4, 'fits': false,
          'days': [
            {'date': '2026-12-02', 'minutes': 60, 'items': [
              {'enrollment_id': 'e', 'lecture_id': 'l', 'kind': 'watch', 'minutes': 40, 'done': true},
            ]},
          ],
        },
      });
      expect(cu.behind, true);
      expect(cu.plan!.progress, 0.25);
      expect(cu.plan!.fits, false);
      expect(cu.plan!.days.single.items.single.isWatch, true);
    });

    test('post, badges and optimistic copies', () {
      final p = CommunityPost.fromJson({
        'id': 'p1', 'kind': 'explanation', 'lesson': 'Ohm',
        'attachments': [
          {'id': 'a', 'type': 'image', 'url': '/api/v1/community/files/a'},
          {'id': 'b', 'type': 'pdf', 'name': 'x.pdf', 'size': 2048},
        ],
        'author': {'uid': 'u', 'name': 'Ali M.', 'tier': 'star'},
        'helpful_count': 2, 'badges': [{'type': 'weekly_winner', 'week': '2026-11-28'}],
        'created_at': '2026-12-02T10:00:00Z',
      });
      expect(p.isQuestion, false);
      expect(p.images.single.id, 'a');
      expect(p.pdfs.single.name, 'x.pdf');
      expect(p.weeklyWinner, true);
      expect(p.author.tier, 'star');
      final liked = p.copyWith(iFoundHelpful: true, helpfulCount: 3);
      expect(liked.helpfulCount, 3);
      expect(liked.lesson, 'Ohm');
    });

    test('points & tiers', () {
      final ps = PointsSummary.fromJson({
        'total': 150, 'week_points': 20, 'rank_in_grade': 3,
        'tier': {'key': 'explorer', 'index': 1, 'min': 100, 'next_min': 300, 'progress': 0.25},
      });
      expect(ps.tier.key, 'explorer');
      expect(ps.tier.nextMin, 300);
      expect(ps.rankInGrade, 3);
      expect(kTierKeys.length, 7);
      expect(GradeResult.fromJson({'verdict': 'partial'}).score, 0.5);
    });
  });

  test('reviews today: due list + lectures waiting for notes; lesson names', () {
    final t = ReviewsToday.fromJson({
      'due': [{'enrollment_id': 'e', 'lecture_id': 'l', 'lecture_title': 'Lecture 3 · Ohm'}],
      'needs_material': 2,
    });
    expect(t.due.single.lectureTitle, 'Lecture 3 · Ohm');
    expect(t.needsMaterial, 2);
    expect(ReviewsToday.fromJson(const []).due, isEmpty); // older server answered a plain list
    final lec = Lecture.fromJson({'id': 'l', 'title': 'Lecture 3 · Ohm', 'lesson_name': 'Ohm', 'number': 3});
    expect(lec.lessonName, 'Ohm');
    expect(Lecture.fromJson({'id': 'l', 'title': 'Lecture 3'}).lessonName, isNull);
  });
}
