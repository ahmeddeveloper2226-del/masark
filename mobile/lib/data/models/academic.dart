/// The student's academic record (GET /students/me/academic) and who may see it (GET /me/access).
library;

String _s(dynamic v, [String d = '']) => v == null ? d : '$v';
double _d(dynamic v) => v is num ? v.toDouble() : 0;
int _i(dynamic v) => v is num ? v.toInt() : 0;
DateTime? _t(dynamic v) => v is String ? DateTime.tryParse(v)?.toLocal() : null;
List<Map<String, dynamic>> _l(dynamic v) =>
    (v as List? ?? const []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();

class TopicStep {
  final String status;
  final double estimate;
  final DateTime? at;
  const TopicStep(this.status, this.estimate, this.at);
}

class TopicState {
  final String id, name, subjectName, color, status, confidence;
  final double estimate; // 0..1
  final int count;
  final bool teacherVerified;
  final List<TopicStep> history;
  const TopicState({
    required this.id,
    required this.name,
    this.subjectName = '',
    this.color = '#14B8A2',
    this.status = 'ok',
    this.confidence = 'low',
    this.estimate = 0,
    this.count = 0,
    this.teacherVerified = false,
    this.history = const [],
  });

  factory TopicState.fromJson(Map<String, dynamic> j) => TopicState(
        id: _s(j['topic_id']),
        name: _s(j['name']),
        subjectName: _s(j['subject_name']),
        color: _s(j['color'], '#14B8A2'),
        status: _s(j['status'], 'ok'),
        confidence: _s(j['confidence'], 'low'),
        estimate: _d(j['estimate']),
        count: _i(j['count']),
        teacherVerified: j['teacher_verified'] == true,
        history: _l(j['history']).map((h) => TopicStep(_s(h['status']), _d(h['estimate']), _t(h['at']))).toList(),
      );
}

class SubjectLevel {
  final String name, color;
  final double level;
  final int topics, needsWork;
  const SubjectLevel({required this.name, required this.color, this.level = 0, this.topics = 0, this.needsWork = 0});
  factory SubjectLevel.fromJson(Map<String, dynamic> j) => SubjectLevel(
        name: _s(j['subject_name']),
        color: _s(j['color'], '#14B8A2'),
        level: _d(j['level']),
        topics: _i(j['topics']),
        needsWork: _i(j['needs_work']),
      );
}

class AssessmentSummary {
  final String kind, source, title, subjectName;
  final double? score, marks, maxMarks;
  final DateTime? at;
  const AssessmentSummary(
      {required this.kind,
      required this.source,
      required this.title,
      this.subjectName = '',
      this.score,
      this.marks,
      this.maxMarks,
      this.at});
  factory AssessmentSummary.fromJson(Map<String, dynamic> j) => AssessmentSummary(
        kind: _s(j['kind']),
        source: _s(j['source']),
        title: _s(j['title']),
        subjectName: _s(j['subject_name']),
        score: j['score'] is num ? _d(j['score']) : null,
        marks: j['marks'] is num ? _d(j['marks']) : null,
        maxMarks: j['max_marks'] is num ? _d(j['max_marks']) : null,
        at: _t(j['at']),
      );

  /// "7/10" for a marked paper, "70%" otherwise.
  String get result {
    String n(double v) => v % 1 == 0 ? '${v.toInt()}' : v.toStringAsFixed(1);
    if (marks != null && maxMarks != null) return '${n(marks!)}/${n(maxMarks!)}';
    return score == null ? '—' : '${(score! * 100).round()}%';
  }
}

class AcademicProfile {
  final List<SubjectLevel> subjects;
  final List<TopicState> needsWork, resolved;
  final List<AssessmentSummary> recent;
  const AcademicProfile(
      {this.subjects = const [], this.needsWork = const [], this.resolved = const [], this.recent = const []});
  factory AcademicProfile.fromJson(Map<String, dynamic> j) => AcademicProfile(
        subjects: _l(j['subjects']).map(SubjectLevel.fromJson).toList(),
        needsWork: _l(j['needs_work']).map(TopicState.fromJson).toList(),
        resolved: _l(j['resolved']).map(TopicState.fromJson).toList(),
        recent: _l(j['recent']).map(AssessmentSummary.fromJson).toList(),
      );
  bool get isEmpty => recent.isEmpty && subjects.isEmpty;
}

// ------------------------------------------------------------------ topic tree
class CurriculumTopic {
  final String id, name;
  const CurriculumTopic(this.id, this.name);
}

class CurriculumUnit {
  final String name;
  final List<CurriculumTopic> topics;
  const CurriculumUnit(this.name, this.topics);
}

class CurriculumTree {
  final List<CurriculumUnit> units;
  final List<String> suggested;
  final int max;
  const CurriculumTree({this.units = const [], this.suggested = const [], this.max = 5});
  factory CurriculumTree.fromJson(Map<String, dynamic> j) => CurriculumTree(
        units: _l(j['units'])
            .map((u) => CurriculumUnit(
                _s(u['name']), _l(u['topics']).map((t) => CurriculumTopic(_s(t['id']), _s(t['name']))).toList()))
            .toList(),
        suggested: (j['suggested'] as List? ?? const []).map((e) => '$e').toList(),
        max: j['max_per_lecture'] is num ? _i(j['max_per_lecture']) : 5,
      );
}

// ------------------------------------------------------------------ access
class AccessPerson {
  final String uid, name, role;
  final List<String> scopes;
  final bool fromClass; // a class teacher: sees only the subject of the class
  const AccessPerson(this.uid, this.name, this.role, this.scopes, {this.fromClass = false});
}

class AccessVisit {
  final String name, action;
  final DateTime? at;
  const AccessVisit(this.name, this.action, this.at);
}

class AccessInfo {
  final List<AccessPerson> people;
  final List<AccessVisit> visits;
  const AccessInfo({this.people = const [], this.visits = const []});
  factory AccessInfo.fromJson(Map<String, dynamic> j) => AccessInfo(
        people: _l(j['people'])
            .map((p) => AccessPerson(_s(p['uid']), _s(p['name']), _s(p['role']),
                (p['scopes'] as List? ?? const []).map((e) => '$e').toList(),
                fromClass: (p['subjects'] as List? ?? const []).isNotEmpty))
            .toList(),
        visits: _l(j['visits']).map((v) => AccessVisit(_s(v['name']), _s(v['action']), _t(v['at']))).toList(),
      );
}
