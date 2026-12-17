/// Homework statuses, marked papers, training sessions and the timeline (backend: routes/study_help.py).
library;

import 'models.dart' show TopicRef;

String _s(dynamic v, [String d = '']) => v == null ? d : '$v';
double? _dn(dynamic v) => v is num ? v.toDouble() : null;
int _i(dynamic v) => v is num ? v.toInt() : 0;
List<Map<String, dynamic>> _l(dynamic v) =>
    (v as List? ?? const []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();

/// 2.0 -> "2", 2.5 -> "2.5", null -> "?"
String markText(double? v) => v == null ? '?' : (v % 1 == 0 ? '${v.toInt()}' : '$v');

// ------------------------------------------------------------------ homework
class HomeworkItem {
  final String enrollmentId, lectureId, title, subjectName, color, status; // todo doing stuck done checked
  final bool late;
  final String? due;
  final double? score;
  const HomeworkItem(
      {required this.enrollmentId,
      required this.lectureId,
      required this.title,
      this.subjectName = '',
      this.color = '#14B8A2',
      this.status = 'todo',
      this.late = false,
      this.due,
      this.score});
  factory HomeworkItem.fromJson(Map<String, dynamic> j) => HomeworkItem(
        enrollmentId: _s(j['enrollment_id']),
        lectureId: _s(j['lecture_id']),
        title: _s(j['lecture_title']),
        subjectName: _s(j['subject_name']),
        color: _s(j['color'], '#14B8A2'),
        status: _s(j['status'], 'todo'),
        late: j['late'] == true,
        due: j['due'] as String?,
        score: _dn(j['score']),
      );
}

class Homework {
  final List<HomeworkItem> open, done;
  const Homework({this.open = const [], this.done = const []});
  factory Homework.fromJson(Map<String, dynamic> j) => Homework(
      open: _l(j['open']).map(HomeworkItem.fromJson).toList(), done: _l(j['done']).map(HomeworkItem.fromJson).toList());
}

// ------------------------------------------------------------------ papers
class PaperItem {
  final String? key, number, mistake;
  final String question, answer, note, feedback;
  final double? marks, maxMarks;
  final int page;
  final double? at; // how far down the photo its sign stands, 0..1
  final bool check; // the two readings differed: look at it
  final List<TopicRef> topics;
  const PaperItem(
      {this.key,
      this.number,
      this.mistake,
      this.question = '',
      this.answer = '',
      this.note = '',
      this.feedback = '',
      this.marks,
      this.maxMarks,
      this.page = 0,
      this.at,
      this.check = false,
      this.topics = const []});
  factory PaperItem.fromJson(Map<String, dynamic> j) => PaperItem(
        key: j['key'] as String?,
        number: j['number'] == null ? null : _s(j['number']),
        mistake: j['mistake'] as String?,
        question: _s(j['question']),
        answer: _s(j['answer']),
        note: _s(j['note']),
        feedback: _s(j['feedback']),
        marks: _dn(j['marks']),
        maxMarks: _dn(j['max_marks']),
        page: _i(j['page']),
        at: _dn(j['at']),
        check: j['check'] == true,
        topics: _l(j['topics']).map((t) => TopicRef(_s(t['id']), _s(t['name']))).toList(),
      );

  PaperItem withTopics(List<TopicRef> topics) =>
      edited(question: question, answer: answer, marks: marks, maxMarks: maxMarks, topics: topics);

  PaperItem edited(
          {required String question,
          required String answer,
          required double? marks,
          required double? maxMarks,
          List<TopicRef>? topics}) =>
      PaperItem(
          key: key,
          number: number,
          mistake: mistake,
          note: note,
          feedback: feedback,
          page: page,
          at: at,
          question: question,
          answer: answer,
          marks: marks,
          maxMarks: maxMarks,
          topics: topics ?? this.topics);

  /// Marks are optional: a question without one is saved but counts nowhere.
  bool get marked => marks != null && (maxMarks ?? 0) > 0;
  bool get valid => question.trim().isNotEmpty && (!marked || marks! <= maxMarks!);
  bool get lost => marked && marks! < maxMarks!;

  Map<String, dynamic> toJson() => {
        if (key != null) 'key': key,
        if (number != null) 'number': number,
        'question': question.trim(),
        'answer': answer.trim(),
        'marks': marks,
        'max_marks': maxMarks,
        'topic_ids': [for (final t in topics) t.id],
        if (mistake != null) 'mistake': mistake,
      };
}

/// How school work is explained: language schools (subject words in English), Arabic schools, English.
const kExplainNames = {'ar': 'عربي + English', 'ar_pure': 'عربي', 'en': 'English'};

/// One lost question explained in detail, in the language the student chose.
class Explanation {
  final String wrong, idea, answer, remember;
  final List<String> how, steps; // how = how to do each operation, from zero
  const Explanation(
      {this.wrong = '', this.idea = '', this.answer = '', this.remember = '', this.how = const [], this.steps = const []});
  factory Explanation.fromJson(Map<String, dynamic> j) => Explanation(
        wrong: _s(j['wrong']),
        idea: _s(j['idea']),
        answer: _s(j['answer']),
        remember: _s(j['remember']),
        how: (j['how'] as List? ?? const []).map((e) => '$e').toList(),
        steps: (j['steps'] as List? ?? const []).map((e) => '$e').toList(),
      );
}

/// One new question like a lost one, to try right after its explanation.
class SimilarQuestion {
  final String id, question, hint, solution;
  final String? verdict;
  final int tries;
  final bool done;
  const SimilarQuestion(
      {required this.id, required this.question, this.hint = '', this.solution = '', this.verdict, this.tries = 0, this.done = false});
  factory SimilarQuestion.fromJson(Map<String, dynamic> j) => SimilarQuestion(
        id: _s(j['id']),
        question: _s(j['question']),
        hint: _s(j['hint']),
        solution: _s(j['solution']),
        verdict: j['verdict'] as String?,
        tries: _i(j['tries']),
        done: j['done'] == true,
      );
  bool get right => verdict == 'correct';
}

/// A subject whose exam is at most two weeks away.
class ExamSubject {
  final String enrollmentId, subjectName, color, next; // mistakes | topics | mock | rest: what helps most now
  final int daysLeft, mistakesLeft, mistakesFixed, mockQuestions, mockMinutes;
  final bool mockOpen;
  final List<double> mockResults; // newest first
  final List<WorkTopic> topics;
  const ExamSubject(
      {required this.enrollmentId,
      required this.subjectName,
      this.color = '#14B8A2',
      this.next = 'mistakes',
      this.daysLeft = 0,
      this.mistakesLeft = 0,
      this.mistakesFixed = 0,
      this.mockQuestions = 8,
      this.mockMinutes = 40,
      this.mockOpen = false,
      this.mockResults = const [],
      this.topics = const []});
  factory ExamSubject.fromJson(Map<String, dynamic> j) {
    final mistakes = Map<String, dynamic>.from(j['mistakes'] as Map? ?? const {});
    final mock = Map<String, dynamic>.from(j['mock'] as Map? ?? const {});
    return ExamSubject(
      enrollmentId: _s(j['enrollment_id']),
      subjectName: _s(j['subject_name']),
      color: _s(j['color'], '#14B8A2'),
      next: _s(j['next'], 'mistakes'),
      daysLeft: _i(j['days_left']),
      mistakesLeft: _i(mistakes['left']),
      mistakesFixed: _i(mistakes['fixed']),
      mockQuestions: _i(mock['questions']),
      mockMinutes: _i(mock['minutes']),
      mockOpen: mock['open'] == true,
      mockResults: [for (final r in _l(mock['results'])) _dn(r['score']) ?? 0],
      topics: _l(j['topics']).map(WorkTopic.fromJson).toList(),
    );
  }
}

/// A company whose corrected papers can arrive by themselves (Sahahly), and whether I said yes.
class PartnerLink {
  final String id, name;
  final bool connected;
  final DateTime? since;
  final int results;
  final List<PartnerInvite> invites;
  const PartnerLink(
      {required this.id, required this.name, this.connected = false, this.since, this.results = 0, this.invites = const []});
  factory PartnerLink.fromJson(Map<String, dynamic> j) => PartnerLink(
        id: _s(j['id']),
        name: _s(j['name']),
        connected: j['connected'] == true,
        since: j['since'] is String ? DateTime.tryParse(j['since'] as String)?.toLocal() : null,
        results: _i(j['results']),
        invites: _l(j['invites']).map((x) => PartnerInvite(_s(x['id']), _s(x['teacher']), _s(x['class']))).toList(),
      );
}

/// My teacher connected the class and asks me.
class PartnerInvite {
  final String id, teacher, className;
  const PartnerInvite(this.id, this.teacher, this.className);
}

class Paper {
  final String? source; // sahahly: it came by itself, reviewed there; null = I photographed it
  final String enrollmentId;
  final String? lectureId; // null = not connected to a lecture
  final String explainLang; // a key of kExplainNames
  final String id, status, kind, title, subjectSlug, subjectName, lectureTitle, at; // reading review confirmed failed
  final String? error, verified;
  final bool waiting; // the AI's daily limit is used up: it is read later, by itself
  final int pages;
  final double? marks, maxMarks, readTotal, readMaxTotal;
  final List<PaperItem> items;
  const Paper(
      {required this.id,
      required this.status,
      this.source,
      this.enrollmentId = '',
      this.lectureId,
      this.explainLang = 'ar',
      this.kind = 'exam',
      this.title = '',
      this.subjectSlug = '',
      this.subjectName = '',
      this.lectureTitle = '',
      this.at = '',
      this.error,
      this.verified,
      this.waiting = false,
      this.pages = 1,
      this.marks,
      this.maxMarks,
      this.readTotal,
      this.readMaxTotal,
      this.items = const []});
  factory Paper.fromJson(Map<String, dynamic> j) => Paper(
        id: _s(j['id']),
        status: _s(j['status']),
        source: j['source'] as String?,
        enrollmentId: _s(j['enrollment_id']),
        lectureId: j['lecture_id'] as String?,
        explainLang: _s(j['explain_lang'], 'ar'),
        kind: _s(j['kind'], 'exam'),
        title: _s(j['title']),
        subjectSlug: _s(j['subject_slug']),
        subjectName: _s(j['subject_name']),
        lectureTitle: _s(j['lecture_title']),
        at: _s(j['at']),
        waiting: j['waiting'] == true,
        error: j['error'] as String?,
        verified: j['verified'] as String?,
        pages: _i(j['pages']),
        marks: _dn(j['marks']),
        maxMarks: _dn(j['max_marks']),
        readTotal: _dn(j['read_total']),
        readMaxTotal: _dn(j['read_max_total']),
        items: _l(j['items']).map(PaperItem.fromJson).toList(),
      );
}

// ------------------------------------------------------------------ training
class WorkTopic {
  final String id, name, subjectName, color, status;
  final double estimate;
  final String? due; // re-checks only
  final bool ready;
  final int missed; // questions answered wrong lately
  const WorkTopic(
      {required this.id,
      required this.name,
      this.subjectName = '',
      this.color = '#14B8A2',
      this.status = 'weak',
      this.estimate = 0,
      this.due,
      this.ready = false,
      this.missed = 0});
  factory WorkTopic.fromJson(Map<String, dynamic> j) => WorkTopic(
        id: _s(j['topic_id']),
        name: _s(j['name']),
        subjectName: _s(j['subject_name']),
        color: _s(j['color'], '#14B8A2'),
        status: _s(j['status'], 'weak'),
        estimate: _dn(j['estimate']) ?? 0,
        due: j['due'] as String?,
        ready: j['ready'] == true,
        missed: _i(j['missed']),
      );
}

class TrainingQuestion {
  final String question, hint;
  final String? answer, verdict, feedback, modelAnswer;
  const TrainingQuestion(
      {required this.question, this.hint = '', this.answer, this.verdict, this.feedback, this.modelAnswer});
  factory TrainingQuestion.fromJson(Map<String, dynamic> j) => TrainingQuestion(
        question: _s(j['question']),
        hint: _s(j['hint']),
        answer: j['answer'] as String?,
        verdict: j['verdict'] as String?,
        feedback: j['feedback'] as String?,
        modelAnswer: j['model_answer'] as String?,
      );
}

/// One small part of a lesson from zero. `simpler`: the same once more in another way, when the student asked for it.
class LessonPart {
  final String title, text, ask, answer, simpler;
  const LessonPart({required this.title, required this.text, this.ask = '', this.answer = '', this.simpler = ''});
  factory LessonPart.fromJson(Map<String, dynamic> j) =>
      LessonPart(title: _s(j['title']), text: _s(j['text']), ask: _s(j['ask']), answer: _s(j['answer']), simpler: _s(j['simpler']));
}

class TrainingSession {
  final List<LessonPart> parts; // the lesson part by part; empty for short lessons (`lesson`)
  final String lessonState, questionsState; // writing | ready | failed
  final String id, kind, status, topicId, topicName, subjectSlug, subjectName, lesson, before; // training | recheck
  final String? after, recheckOn;
  final double score;
  final int total, answered, points;
  final List<TrainingQuestion> questions;
  const TrainingSession(
      {required this.id,
      required this.kind,
      required this.status,
      required this.topicId,
      required this.topicName,
      this.subjectSlug = '',
      this.subjectName = '',
      this.lesson = '',
      this.before = 'weak',
      this.after,
      this.recheckOn,
      this.score = 0,
      this.total = 0,
      this.answered = 0,
      this.points = 0,
      this.parts = const [],
      this.lessonState = 'ready',
      this.questionsState = 'ready',
      this.questions = const []});
  factory TrainingSession.fromJson(Map<String, dynamic> j) => TrainingSession(
        id: _s(j['id']),
        kind: _s(j['kind'], 'training'),
        status: _s(j['status'], 'open'),
        topicId: _s(j['topic_id']),
        topicName: _s(j['topic_name']),
        subjectSlug: _s(j['subject_slug']),
        subjectName: _s(j['subject_name']),
        lesson: _s(j['lesson']),
        before: _s(j['before'], 'weak'),
        after: j['after'] as String?,
        recheckOn: j['recheck_on'] as String?,
        score: _dn(j['score']) ?? 0,
        total: _i(j['total']),
        answered: _i(j['answered']),
        points: _i(j['points']),
        questions: _l(j['questions']).map(TrainingQuestion.fromJson).toList(),
        parts: _l(j['parts']).map(LessonPart.fromJson).toList(),
        lessonState: _s(j['lesson_state'], 'ready'),
        questionsState: _s(j['questions_state'], 'ready'),
      );
  bool get lessonWriting => lessonState == 'writing';
  bool get writing => lessonWriting || questionsState == 'writing';

  /// The same session with one part explained again.
  TrainingSession withSimpler(int part, String text) => TrainingSession(
      id: id, kind: kind, status: status, topicId: topicId, topicName: topicName, subjectSlug: subjectSlug, subjectName: subjectName,
      lesson: lesson, before: before, after: after, recheckOn: recheckOn, score: score, total: total, answered: answered, points: points,
      questions: questions, lessonState: lessonState, questionsState: questionsState,
      parts: [
        for (final (i, p) in parts.indexed)
          i == part ? LessonPart(title: p.title, text: p.text, ask: p.ask, answer: p.answer, simpler: text) : p
      ]);
  bool get isMock => kind == 'mock';
  bool get isRecheck => kind == 'recheck' || isMock; // no help, corrected at the end
  bool get done => status == 'done';
}

class TrainingAgenda {
  final List<WorkTopic> rechecks, weak;
  final List<TrainingSession> open, recent;
  const TrainingAgenda({this.rechecks = const [], this.weak = const [], this.open = const [], this.recent = const []});
  factory TrainingAgenda.fromJson(Map<String, dynamic> j) => TrainingAgenda(
        rechecks: _l(j['rechecks']).map(WorkTopic.fromJson).toList(),
        weak: _l(j['weak']).map(WorkTopic.fromJson).toList(),
        open: _l(j['open']).map(TrainingSession.fromJson).toList(),
        recent: _l(j['recent']).map(TrainingSession.fromJson).toList(),
      );
  bool get isEmpty => rechecks.isEmpty && weak.isEmpty && open.isEmpty && recent.isEmpty;
}

// ------------------------------------------------------------------ timeline
class TimelineEvent {
  final String type, title, subjectName; // result | topic | lecture
  final String? kind, status;
  final double? score;
  final DateTime? at;
  const TimelineEvent(
      {required this.type, required this.title, this.subjectName = '', this.kind, this.status, this.score, this.at});
  factory TimelineEvent.fromJson(Map<String, dynamic> j) => TimelineEvent(
        type: _s(j['type']),
        title: _s(j['title']),
        subjectName: _s(j['subject_name']),
        kind: j['kind'] as String?,
        status: j['status'] as String?,
        score: _dn(j['score']),
        at: j['at'] is String ? DateTime.tryParse(j['at'] as String)?.toLocal() : null,
      );
}
