/// What a parent sees: GET /family, /family/{student} and /family/{student}/report.
/// A part the child did not share is null.
library;

String _s(dynamic v, [String d = '']) => v == null ? d : '$v';
double? _dn(dynamic v) => v is num ? v.toDouble() : null;
int? _in(dynamic v) => v is num ? v.toInt() : null;
bool _b(dynamic v) => v == true;
DateTime? _t(dynamic v) => v is String ? DateTime.tryParse(v)?.toLocal() : null;
List<Map<String, dynamic>> _l(dynamic v) =>
    (v as List? ?? const []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
List<X>? _ln<X>(dynamic v, X Function(Map<String, dynamic>) f) => v == null ? null : _l(v).map(f).toList();
List<String> _texts(dynamic v) => (v as List? ?? const []).map((e) => '$e').toList();

/// One child on the first page. [state]: good | watch | attention | new.
class ChildCard {
  final String uid, name, grade, state;
  final List<String> reasons, scopes;
  final double? average, change;
  final int? unfinished, weak;
  const ChildCard({
    required this.uid,
    required this.name,
    this.grade = '',
    this.state = 'new',
    this.reasons = const [],
    this.scopes = const ['progress', 'results', 'plan'],
    this.average,
    this.change,
    this.unfinished,
    this.weak,
  });

  factory ChildCard.fromJson(Map<String, dynamic> j) => ChildCard(
        uid: _s(j['uid']),
        name: _s(j['name']),
        grade: _s(j['grade']),
        state: _s(j['state'], 'new'),
        reasons: _texts(j['reasons']),
        scopes: _texts(j['scopes']),
        average: _dn(j['average']),
        change: _dn(j['change']),
        unfinished: _in(j['unfinished']),
        weak: _in(j['weak']),
      );
}

/// Something new about a child. [tone]: bad | good | info. [period] + [on]: the report it is about.
class FamilyAlert {
  final String id, student, name, kind, tone, text;
  final bool seen;
  final DateTime? at;
  final String? period, on;
  const FamilyAlert({
    required this.id,
    required this.student,
    required this.name,
    required this.kind,
    required this.text,
    this.tone = 'info',
    this.seen = true,
    this.at,
    this.period,
    this.on,
  });

  factory FamilyAlert.fromJson(Map<String, dynamic> j) {
    final report = j['report'] is Map ? Map<String, dynamic>.from(j['report'] as Map) : null;
    return FamilyAlert(
      id: _s(j['id']),
      student: _s(j['student']),
      name: _s(j['name']),
      kind: _s(j['kind']),
      tone: _s(j['tone'], 'info'),
      text: _s(j['text']),
      seen: _b(j['seen']),
      at: _t(j['at']),
      period: report?['period'] as String?,
      on: report?['on'] as String?,
    );
  }
}

class FamilyHome {
  final String name;
  final List<ChildCard> children;
  final List<FamilyAlert> alerts;
  final int unseen;
  final Map<String, bool> settings; // missed | changes | reports
  const FamilyHome({
    this.name = '',
    this.children = const [],
    this.alerts = const [],
    this.unseen = 0,
    this.settings = const {'missed': true, 'changes': true, 'reports': true},
  });

  factory FamilyHome.fromJson(Map<String, dynamic> j) => FamilyHome(
        name: _s(j['name']),
        children: _l(j['children']).map(ChildCard.fromJson).toList(),
        alerts: _l(j['alerts']).map(FamilyAlert.fromJson).toList(),
        unseen: _in(j['unseen']) ?? 0,
        settings: (j['settings'] as Map? ?? const {}).map((k, v) => MapEntry('$k', v == true)),
      );
}

/// [type]: lecture | homework | exam | session | final.
class FamilyTask {
  final String type, title, subject, day;
  final bool fromTeacher;
  const FamilyTask({required this.type, required this.title, required this.subject, this.day = '', this.fromTeacher = false});

  factory FamilyTask.fromJson(Map<String, dynamic> j) => FamilyTask(
        type: _s(j['type'], 'homework'),
        title: _s(j['title']),
        subject: _s(j['subject_name']),
        day: _s(j['due'] ?? j['day']),
        fromTeacher: _b(j['from_teacher']),
      );
}

/// Did training on a topic help? [outcome]: fixed | better | same | waiting (for a test).
class Trained {
  final String name, subject, outcome;
  final double? before, now;
  final String? testOn;
  final int sessions;
  const Trained({required this.name, required this.subject, required this.outcome, this.before, this.now, this.testOn, this.sessions = 1});

  factory Trained.fromJson(Map<String, dynamic> j) => Trained(
        name: _s(j['name']),
        subject: _s(j['subject_name']),
        outcome: _s(j['outcome'], 'waiting'),
        before: _dn(j['before']),
        now: _dn(j['now']),
        testOn: j['test_on'] as String?,
        sessions: _in(j['sessions']) ?? 1,
      );
}

class WeekAverage {
  final String week;
  final double? average;
  const WeekAverage(this.week, this.average);
}

class ChildNow {
  final ChildCard card;
  final List<FamilyTask> late, upcoming;
  final List<WeekAverage>? weeks;
  final List<Trained>? training;
  const ChildNow({required this.card, this.late = const [], this.upcoming = const [], this.weeks, this.training});

  factory ChildNow.fromJson(Map<String, dynamic> j) => ChildNow(
        card: ChildCard.fromJson(j),
        late: _l(j['late']).map(FamilyTask.fromJson).toList(),
        upcoming: _l(j['upcoming']).map(FamilyTask.fromJson).toList(),
        weeks: _ln(j['weeks'], (w) => WeekAverage(_s(w['week']), _dn(w['average']))),
        training: _ln(j['training'], Trained.fromJson),
      );
}

class ReportTopic {
  final String name, subject, status;
  const ReportTopic(this.name, this.subject, [this.status = '']);
  factory ReportTopic.fromJson(Map<String, dynamic> j) => ReportTopic(_s(j['name']), _s(j['subject_name']), _s(j['status']));
}

class ReportResult {
  final String title, kind, subject;
  final DateTime? at;
  final double? score, marks, maxMarks;
  const ReportResult({required this.title, required this.kind, required this.subject, this.at, this.score, this.marks, this.maxMarks});
  factory ReportResult.fromJson(Map<String, dynamic> j) => ReportResult(
        title: _s(j['title']),
        kind: _s(j['kind']),
        subject: _s(j['subject_name']),
        at: _t(j['at']),
        score: _dn(j['score']),
        marks: _dn(j['marks']),
        maxMarks: _dn(j['max_marks']),
      );
}

/// A question that cost marks.
class LostQuestion {
  final String question, subject;
  final String? topic;
  final double lost;
  final double? outOf;
  const LostQuestion(this.question, this.subject, {this.topic, this.lost = 0, this.outOf});
  factory LostQuestion.fromJson(Map<String, dynamic> j) => LostQuestion(_s(j['question']), _s(j['subject_name']),
      topic: j['topic'] as String?, lost: _dn(j['lost']) ?? 0, outOf: _dn(j['out_of']));
}

class ReportSubject {
  final String name;
  final double now;
  final double? old;
  const ReportSubject(this.name, this.now, [this.old]);
}

/// One week or month of one child.
class FamilyReport {
  final String start, end;
  final bool running;
  final int days;
  final int? lectures, handed, sessions;
  final double? average, before;
  final List<String> advice;
  final List<FamilyTask>? missed, lateHomework;
  final List<ReportSubject> subjects;
  final List<ReportResult>? results;
  final List<ReportTopic>? newWeak, fixed, open;
  final List<Trained>? training;
  final List<(String, int)> mistakes; // why marks were lost, and how often
  final List<LostQuestion> hardest;
  final List<WeekAverage> history; // this period and the five before it
  const FamilyReport({
    this.mistakes = const [],
    this.hardest = const [],
    this.history = const [],
    required this.start,
    required this.end,
    this.running = false,
    this.days = 0,
    this.lectures,
    this.handed,
    this.sessions,
    this.average,
    this.before,
    this.advice = const [],
    this.missed,
    this.lateHomework,
    this.subjects = const [],
    this.results,
    this.newWeak,
    this.fixed,
    this.open,
    this.training,
  });

  bool get empty => days == 0 && [missed, lateHomework, open].every((x) => x == null || x.isEmpty);

  factory FamilyReport.fromJson(Map<String, dynamic> j) => FamilyReport(
        mistakes: _l(j['mistakes']).map((x) => (_s(x['mistake']), _in(x['count']) ?? 0)).toList(),
        hardest: _l(j['hardest']).map(LostQuestion.fromJson).toList(),
        history: _l(j['history']).map((x) => WeekAverage(_s(x['start']), _dn(x['average']))).toList(),
        start: _s(j['start']),
        end: _s(j['end']),
        running: _b(j['running']),
        days: _in(j['days']) ?? 0,
        lectures: _in(j['lectures']),
        handed: _in(j['handed']),
        sessions: _in(j['sessions']),
        average: _dn(j['average']),
        before: _dn(j['before']),
        advice: _texts(j['advice']),
        missed: _ln(j['missed'], FamilyTask.fromJson),
        lateHomework: _ln(j['late_homework'], FamilyTask.fromJson),
        subjects: _l(j['subjects']).map((x) => ReportSubject(_s(x['subject_name']), _dn(x['now']) ?? 0, _dn(x['old']))).toList(),
        results: _ln(j['results'], ReportResult.fromJson),
        newWeak: _ln(j['new_weak'], ReportTopic.fromJson),
        fixed: _ln(j['fixed'], ReportTopic.fromJson),
        open: _ln(j['open'], ReportTopic.fromJson),
        training: _ln(j['training'], Trained.fromJson),
      );
}
