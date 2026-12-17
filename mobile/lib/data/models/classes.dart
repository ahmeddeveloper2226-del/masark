/// A student's classes: what teachers give them (backend: routes/my_classes.py).
library;

String _s(dynamic v, [String d = '']) => v == null ? d : '$v';
double? _dn(dynamic v) => v is num ? v.toDouble() : null;
int _i(dynamic v) => v is num ? v.toInt() : 0;
DateTime? _t(dynamic v) => v is String ? DateTime.tryParse(v)?.toLocal() : null;
List<Map<String, dynamic>> _l(dynamic v) =>
    (v as List? ?? const []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();

class ClassInfo {
  final String id, name, subjectName, color, teacher, grade;
  final String? group;
  final int unread;
  final bool joined;
  const ClassInfo(
      {required this.id,
      required this.name,
      this.subjectName = '',
      this.color = '#14B8A2',
      this.teacher = '',
      this.grade = '',
      this.group,
      this.unread = 0,
      this.joined = false});
  factory ClassInfo.fromJson(Map<String, dynamic> j) => ClassInfo(
        id: _s(j['id']),
        name: _s(j['name']),
        subjectName: _s(j['subject_name']),
        color: _s(j['color'], '#14B8A2'),
        teacher: _s(j['teacher']),
        grade: _s(j['grade']),
        group: j['group'] as String?,
        unread: _i(j['unread']),
        joined: j['joined'] == true,
      );
}

/// A homework or an exam in a list. state: waiting | todo | doing | missed | submitted | returned
class WorkItem {
  final String id, kind, title, classId, state, subjectName, color;
  final int count;
  final int? minutes;
  final DateTime? startsAt, dueAt, endsAt;
  final double? total, marks;
  final bool late, hasFiles;
  const WorkItem(
      {required this.id,
      required this.kind,
      required this.title,
      this.classId = '',
      this.state = 'todo',
      this.subjectName = '',
      this.color = '#14B8A2',
      this.count = 0,
      this.minutes,
      this.startsAt,
      this.dueAt,
      this.endsAt,
      this.total,
      this.marks,
      this.late = false,
      this.hasFiles = false});
  factory WorkItem.fromJson(Map<String, dynamic> j) => WorkItem(
        id: _s(j['id']),
        kind: _s(j['kind'], 'homework'),
        title: _s(j['title']),
        classId: _s(j['class_id']),
        state: _s(j['state'], 'todo'),
        subjectName: _s(j['subject_name']),
        color: _s(j['color'], '#14B8A2'),
        count: _i(j['count']),
        minutes: j['minutes'] is num ? _i(j['minutes']) : null,
        startsAt: _t(j['starts_at']),
        dueAt: _t(j['due_at']),
        endsAt: _t(j['ends_at']),
        total: _dn(j['total']),
        marks: _dn(j['marks']),
        late: j['late'] == true,
        hasFiles: j['has_files'] == true,
      );
  bool get isExam => kind == 'exam';
  bool get open => state == 'todo' || state == 'doing';
}

class WorkQuestion {
  final String id, type, q, answer, feedback, right, scheme; // choice | truefalse | short | long | file (the sheet itself)
  final List<String> choices;
  final double marks;
  final double? got;
  const WorkQuestion(
      {required this.id,
      required this.type,
      required this.q,
      this.answer = '',
      this.feedback = '',
      this.right = '',
      this.scheme = '',
      this.choices = const [],
      this.marks = 1,
      this.got});
  factory WorkQuestion.fromJson(Map<String, dynamic> j) => WorkQuestion(
        id: _s(j['id']),
        type: _s(j['type'], 'short'),
        q: _s(j['q']),
        answer: _s(j['answer']),
        feedback: _s(j['feedback']),
        right: _s(j['right']),
        scheme: _s(j['scheme']),
        choices: (j['choices'] as List? ?? const []).map((e) => '$e').toList(),
        marks: _dn(j['marks']) ?? 1,
        got: _dn(j['got']),
      );
  bool get lost => got != null && got! < marks;
}

/// A PDF or a photo the teacher sent with the homework.
class WorkFile {
  final String name, url;
  final bool isPdf;
  const WorkFile(this.name, this.url, {this.isPdf = true});
  factory WorkFile.fromJson(Map<String, dynamic> j) => WorkFile(_s(j['name']), _s(j['url']), isPdf: _s(j['type']) == 'pdf');
}

class Work {
  final WorkItem item;
  final String note, teacher, comment, explainLang;
  final int photos, maxPhotos;
  final List<WorkFile> files;
  final DateTime? now; // the server's clock, so a phone with a wrong time can't lose or win minutes
  final List<WorkQuestion> questions;
  const Work(
      {required this.item,
      this.note = '',
      this.teacher = '',
      this.comment = '',
      this.explainLang = 'ar',
      this.photos = 0,
      this.maxPhotos = 6,
      this.files = const [],
      this.now,
      this.questions = const []});
  factory Work.fromJson(Map<String, dynamic> j) => Work(
        item: WorkItem.fromJson(j),
        note: _s(j['note']),
        teacher: _s(j['teacher']),
        comment: _s(j['comment']),
        explainLang: _s(j['explain_lang'], 'ar'),
        photos: _i(j['photos']),
        maxPhotos: j['max_photos'] is num ? _i(j['max_photos']) : 6,
        files: _l(j['files']).map(WorkFile.fromJson).toList(),
        now: _t(j['now']),
        questions: _l(j['questions']).map(WorkQuestion.fromJson).toList(),
      );

  /// The file itself is the homework: solved on paper, handed in as photos, marked by the teacher.
  bool get isFile => questions.length == 1 && questions.first.type == 'file';
}

/// The assistants of a class: who they are, when they answer and where.
class ClassSupport {
  final String contact;
  final List<String> assistants;
  final List<({int day, String from, String to})> hours; // day: 0 = Monday
  const ClassSupport({this.contact = '', this.assistants = const [], this.hours = const []});
  factory ClassSupport.fromJson(Map<String, dynamic> j) => ClassSupport(
        contact: _s(j['contact']),
        assistants: (j['assistants'] as List? ?? const []).map((e) => '$e').toList(),
        hours: [for (final h in _l(j['office_hours'])) (day: _i(h['day']), from: _s(h['from']), to: _s(h['to']))],
      );
}

/// A session the teacher set up. type: explain | practice | test; state: waiting | open | closed
class AiTask {
  final String id, type, topicId, topicName, objective, color, classId, state, status; // status: none | open | done
  final String school; // set up by the school, not the teacher
  final DateTime? startsAt, dueAt;
  final double? score;
  const AiTask(
      {required this.id,
      required this.type,
      this.topicId = '',
      this.topicName = '',
      this.objective = '',
      this.color = '#14B8A2',
      this.classId = '',
      this.state = 'open',
      this.status = 'none',
      this.school = '',
      this.startsAt,
      this.dueAt,
      this.score});
  factory AiTask.fromJson(Map<String, dynamic> j) => AiTask(
        id: _s(j['id']),
        type: _s(j['type'], 'explain'),
        topicId: _s(j['topic_id']),
        topicName: _s(j['topic_name']),
        objective: _s(j['objective']),
        color: _s(j['color'], '#14B8A2'),
        classId: _s(j['class_id']),
        state: _s(j['state'], 'open'),
        status: _s(j['status'], 'none'),
        school: _s(j['school']),
        startsAt: _t(j['starts_at']),
        dueAt: _t(j['due_at']),
        score: _dn(j['score']),
      );
  bool get open => status == 'open' || (status == 'none' && state == 'open');
}

class ClassMessage {
  final String text;
  final bool mine;
  final DateTime? at;
  const ClassMessage(this.text, {this.mine = false, this.at});
  factory ClassMessage.fromJson(Map<String, dynamic> j) =>
      ClassMessage(_s(j['text']), mine: j['from'] == 'student', at: _t(j['at']));
}

class MyClasses {
  final List<ClassInfo> classes;
  final List<WorkItem> work;
  final List<AiTask> sessions;
  const MyClasses({this.classes = const [], this.work = const [], this.sessions = const []});
  factory MyClasses.fromJson(Map<String, dynamic> j) => MyClasses(
        classes: _l(j['classes']).map(ClassInfo.fromJson).toList(),
        work: _l(j['work']).map(WorkItem.fromJson).toList(),
        sessions: _l(j['sessions']).map(AiTask.fromJson).toList(),
      );
  List<WorkItem> get workNow => [for (final w in work) if (w.open) w];
  List<AiTask> get sessionsNow => [for (final t in sessions) if (t.open) t];
  int get unread => classes.fold(0, (n, c) => n + c.unread);
}

class OneClass {
  final ClassInfo info;
  final List<WorkItem> work;
  final List<AiTask> sessions;
  final List<ClassMessage> messages;
  final List<ClassSupport> support;
  const OneClass({required this.info, this.work = const [], this.sessions = const [], this.messages = const [], this.support = const []});
  factory OneClass.fromJson(Map<String, dynamic> j) => OneClass(
        info: ClassInfo.fromJson(j),
        work: _l(j['work']).map(WorkItem.fromJson).toList(),
        sessions: _l(j['sessions']).map(AiTask.fromJson).toList(),
        messages: _l(j['messages']).map(ClassMessage.fromJson).toList(),
        support: _l(j['support']).map(ClassSupport.fromJson).toList(),
      );
}

class ReportLine {
  final String name, status;
  final double? now, first;
  const ReportLine(this.name, this.status, this.now, this.first);
}

/// A report a teacher wrote and shared with the student.
class TeacherReport {
  final String teacher, className, subjectName, comment;
  final DateTime? at;
  final double? level, recent, change;
  final int given, missing;
  final List<ReportLine> topics;
  final List<(String, int)> mistakes;
  const TeacherReport(
      {this.teacher = '',
      this.className = '',
      this.subjectName = '',
      this.comment = '',
      this.at,
      this.level,
      this.recent,
      this.change,
      this.given = 0,
      this.missing = 0,
      this.topics = const [],
      this.mistakes = const []});
  factory TeacherReport.fromJson(Map<String, dynamic> j) {
    final d = Map<String, dynamic>.from(j['data'] as Map? ?? const {});
    return TeacherReport(
      teacher: _s(j['teacher_name']),
      className: _s(j['class_name']),
      subjectName: _s(j['subject_name']),
      comment: _s(j['comment']),
      at: _t(j['at']),
      level: _dn(d['level']),
      recent: _dn(d['recent']),
      change: _dn(d['change']),
      given: _i(d['given']),
      missing: _i(d['missing']),
      topics: [for (final t in _l(d['topics'])) ReportLine(_s(t['name']), _s(t['status'], 'ok'), _dn(t['estimate']), _dn(t['first']))],
      mistakes: [for (final m in _l(d['mistakes'])) (_s(m['mistake']), _i(m['count']))],
    );
  }
}
