// Plain data classes mirroring the backend responses (see backend docs/openapi.json).
// Hand-written parsing keeps the app free of code generation.

int _i(dynamic v, [int d = 0]) => v is num ? v.toInt() : d;
double _d(dynamic v, [double d = 0]) => v is num ? v.toDouble() : d;
String _s(dynamic v, [String d = '']) => v is String ? v : d;
bool _b(dynamic v, [bool d = false]) => v is bool ? v : d;
List<int> _ints(dynamic v) => v is List ? v.whereType<num>().map((e) => e.toInt()).toList() : <int>[];

/// GET /app/config
class RemoteConfig {
  final String minAndroid, minIos, latestAndroid, latestIos, storeAndroid, storeIos;
  final bool maintenance;
  final String maintenanceMessage;

  const RemoteConfig({
    this.minAndroid = '0.0.0',
    this.minIos = '0.0.0',
    this.latestAndroid = '0.0.0',
    this.latestIos = '0.0.0',
    this.storeAndroid = '',
    this.storeIos = '',
    this.maintenance = false,
    this.maintenanceMessage = '',
  });

  factory RemoteConfig.fromJson(Map<String, dynamic> j) {
    Map<String, dynamic> m(String k) => (j[k] is Map) ? Map<String, dynamic>.from(j[k] as Map) : <String, dynamic>{};
    final min = m('min_app_version'), latest = m('latest_app_version'), store = m('store_url');
    return RemoteConfig(
      minAndroid: _s(min['android'], '0.0.0'),
      minIos: _s(min['ios'], '0.0.0'),
      latestAndroid: _s(latest['android'], '0.0.0'),
      latestIos: _s(latest['ios'], '0.0.0'),
      storeAndroid: _s(store['android']),
      storeIos: _s(store['ios']),
      maintenance: _b(j['maintenance']),
      maintenanceMessage: _s(j['maintenance_message']),
    );
  }
}

/// POST /auth/session
class SessionInfo {
  final String uid;
  final String? email, name, photoUrl, provider;
  final bool onboardingCompleted;
  final String role; // student | parent | teacher ("" = not chosen yet)
  final String language, theme;

  bool get isViewer => role == 'parent' || role == 'teacher';

  const SessionInfo({
    required this.uid,
    this.email,
    this.name,
    this.photoUrl,
    this.provider,
    required this.onboardingCompleted,
    this.role = '',
    this.language = 'ar',
    this.theme = 'light',
  });

  factory SessionInfo.fromJson(Map<String, dynamic> j) => SessionInfo(
        uid: _s(j['uid']),
        email: j['email'] as String?,
        name: j['name'] as String?,
        photoUrl: j['photo_url'] as String?,
        provider: j['provider'] as String?,
        onboardingCompleted: _b(j['onboarding_completed']),
        role: _s(j['role']),
        language: _s(j['language'], 'ar'),
        theme: _s(j['theme'], 'light'),
      );
}

/// GET /users/me
class Profile {
  final String fullName, language, explainLang, reminderTime, timezone;
  final String? email, photoUrl, planMorningTime;
  final bool notificationsEnabled;
  final double weekdayHours, weekendHours;
  final List<int> offDays;

  const Profile({
    this.fullName = '',
    this.language = 'ar',
    this.explainLang = 'ar',
    this.reminderTime = '18:00',
    this.timezone = 'Africa/Cairo',
    this.email,
    this.photoUrl,
    this.planMorningTime,
    this.notificationsEnabled = true,
    this.weekdayHours = 3,
    this.weekendHours = 5,
    this.offDays = const [],
  });

  factory Profile.fromJson(Map<String, dynamic> j) {
    final av = j['availability'] is Map ? Map<String, dynamic>.from(j['availability'] as Map) : <String, dynamic>{};
    return Profile(
      fullName: _s(j['full_name']),
      language: _s(j['language'], 'ar'),
      explainLang: _s(j['explain_lang'], 'ar'),
      reminderTime: _s(j['reminder_time'], '18:00'),
      timezone: _s(j['timezone'], 'Africa/Cairo'),
      email: j['email'] as String?,
      photoUrl: j['photo_url'] as String?,
      planMorningTime: j['plan_morning_time'] as String?,
      notificationsEnabled: _b(j['notifications_enabled'], true),
      weekdayHours: _d(av['weekday_hours'], 3),
      weekendHours: _d(av['weekend_hours'], 5),
      offDays: _ints(av['off_days']),
    );
  }

  String get firstName {
    final parts = fullName.trim().split(RegExp(r'\s+'));
    return parts.isEmpty || parts.first.isEmpty ? '' : parts.first;
  }
}

/// One subject of the student (GET /subjects)
class Subject {
  final String id, name, slug, color;
  final List<int> uploadDays, offlineDays;
  final String? examDate;
  final int total, completed;

  const Subject({
    required this.id,
    required this.name,
    required this.slug,
    required this.color,
    this.uploadDays = const [],
    this.offlineDays = const [],
    this.examDate,
    this.total = 0,
    this.completed = 0,
  });

  factory Subject.fromJson(Map<String, dynamic> j) => Subject(
        id: _s(j['id']),
        name: _s(j['subject_name']),
        slug: _s(j['subject_slug']),
        color: _s(j['color_accent'], '#14B8A2'),
        uploadDays: _ints(j['upload_days']),
        offlineDays: _ints(j['offline_days']),
        examDate: j['exam_date'] as String?,
        total: _i(j['total_lectures']),
        completed: _i(j['completed_lectures']),
      );
}

/// A built-in subject (GET /subjects/catalog)
class CatalogSubject {
  final String slug, nameAr, nameEn, color, icon;
  final String? tool;
  const CatalogSubject({
    required this.slug,
    required this.nameAr,
    required this.nameEn,
    required this.color,
    required this.icon,
    this.tool,
  });

  factory CatalogSubject.fromJson(Map<String, dynamic> j) => CatalogSubject(
        slug: _s(j['subject_slug']),
        nameAr: _s(j['name_ar']),
        nameEn: _s(j['name_en']),
        color: _s(j['color_accent'], '#14B8A2'),
        icon: _s(j['icon']),
        tool: j['tool'] as String?,
      );

  String name(String lang) => lang == 'en' ? nameEn : nameAr;
}

class Lecture {
  final String id, enrollmentId, subjectSlug, title; // title: "Lecture 3 · lesson"
  final String? lessonName; // what the student typed (null = just the number)
  final bool offline;
  final int number;
  final String? lectureDate, url, homeworkDue;
  final int? durationMin, homeworkMin;
  final bool? watchDone; // null for offline lectures
  final bool homeworkDone, isCompleted, isOverdue;
  final String homeworkStatus; // todo doing stuck done checked
  final double? homeworkScore; // 0..1, from a marked homework paper
  final bool hasNotes, hasExplain;
  final DateTime? completedAt; // local time the lecture became fully done (for the Home insights)
  final List<TopicRef> topics; // what it is about in the curriculum tree

  const Lecture({
    required this.id,
    required this.enrollmentId,
    this.subjectSlug = '',
    required this.title,
    this.lessonName,
    this.offline = false,
    this.number = 0,
    this.lectureDate,
    this.url,
    this.homeworkDue,
    this.durationMin,
    this.homeworkMin,
    this.watchDone,
    this.homeworkDone = false,
    this.homeworkStatus = 'todo',
    this.homeworkScore,
    this.isCompleted = false,
    this.isOverdue = false,
    this.hasNotes = false,
    this.hasExplain = false,
    this.completedAt,
    this.topics = const [],
  });

  factory Lecture.fromJson(Map<String, dynamic> j) => Lecture(
        id: _s(j['id']),
        enrollmentId: _s(j['enrollment_id']),
        subjectSlug: _s(j['subject_slug']),
        title: _s(j['title']),
        lessonName: j['lesson_name'] as String?,
        offline: _s(j['type']) == 'offline',
        number: _i(j['number']),
        lectureDate: j['lecture_date'] as String?,
        url: j['url'] as String?,
        homeworkDue: j['homework_due'] as String?,
        durationMin: j['duration_min'] as int?,
        homeworkMin: j['homework_min'] as int?,
        watchDone: j['watch_done'] as bool?,
        homeworkDone: _b(j['homework_done']),
        homeworkStatus: _s(j['homework_status'], _b(j['homework_done']) ? 'done' : 'todo'),
        homeworkScore: (j['homework_score'] as num?)?.toDouble(),
        isCompleted: _b(j['is_completed']),
        isOverdue: _b(j['is_overdue']),
        hasNotes: _b(j['has_notes']),
        hasExplain: _b(j['has_explain']),
        completedAt: j['completed_at'] is String ? DateTime.tryParse(j['completed_at'] as String)?.toLocal() : null,
        topics: (j['topics'] as List? ?? const [])
            .whereType<Map>()
            .map((t) => TopicRef(_s(t['id']), _s(t['name'])))
            .toList(),
      );
}

class TopicRef {
  final String id, name;
  const TopicRef(this.id, this.name);
}

/// One thing still to do (GET /home/today): a watch or a homework task.
class TodayTask {
  final String enrollmentId, lectureId, subjectName, subjectSlug, color, lectureTitle, kind;
  final int lectureNumber;
  final String? due;
  final bool overdue;

  const TodayTask({
    required this.enrollmentId,
    required this.lectureId,
    required this.subjectName,
    required this.subjectSlug,
    required this.color,
    required this.lectureTitle,
    required this.kind,
    this.lectureNumber = 0,
    this.due,
    this.overdue = false,
  });

  factory TodayTask.fromJson(Map<String, dynamic> j) => TodayTask(
        enrollmentId: _s(j['enrollment_id']),
        lectureId: _s(j['lecture_id']),
        subjectName: _s(j['subject_name']),
        subjectSlug: _s(j['subject_slug']),
        color: _s(j['color_accent'], '#14B8A2'),
        lectureTitle: _s(j['lecture_title']),
        kind: _s(j['kind'], 'homework'),
        lectureNumber: _i(j['lecture_number']),
        due: j['due'] as String?,
        overdue: _b(j['overdue']),
      );

  bool get isWatch => kind == 'watch';
  String get key => '$lectureId:$kind';
}

class TodayData {
  final List<TodayTask> tasks;
  final int pendingSlots, watchLeft, homeworkLeft, overdue;
  const TodayData({
    this.tasks = const [],
    this.pendingSlots = 0,
    this.watchLeft = 0,
    this.homeworkLeft = 0,
    this.overdue = 0,
  });

  factory TodayData.fromJson(Map<String, dynamic> j) => TodayData(
        tasks: (j['tasks'] is List)
            ? (j['tasks'] as List).map((e) => TodayTask.fromJson(Map<String, dynamic>.from(e as Map))).toList()
            : const [],
        pendingSlots: _i(j['pending_slots']),
        watchLeft: _i(j['watch_left']),
        homeworkLeft: _i(j['homework_left']),
        overdue: _i(j['overdue']),
      );

  int get left => tasks.length;
}

/// A scheduled lecture day with no lecture yet (GET /slots/pending)
class PendingSlot {
  final String enrollmentId, subjectName, subjectSlug, color, date, type;
  final bool isToday;
  const PendingSlot({
    required this.enrollmentId,
    required this.subjectName,
    required this.subjectSlug,
    required this.color,
    required this.date,
    required this.type,
    this.isToday = false,
  });

  factory PendingSlot.fromJson(Map<String, dynamic> j) => PendingSlot(
        enrollmentId: _s(j['enrollment_id']),
        subjectName: _s(j['subject_name']),
        subjectSlug: _s(j['subject_slug']),
        color: _s(j['color_accent'], '#14B8A2'),
        date: _s(j['date']),
        type: _s(j['type'], 'online'),
        isToday: _b(j['is_today']),
      );

  bool get offline => type == 'offline';
}

class SubjectProgress {
  final String slug, name, color;
  final int total, completed, remaining;
  final double percent;
  const SubjectProgress({
    required this.slug,
    required this.name,
    required this.color,
    this.total = 0,
    this.completed = 0,
    this.remaining = 0,
    this.percent = 0,
  });

  factory SubjectProgress.fromJson(Map<String, dynamic> j) => SubjectProgress(
        slug: _s(j['subject_slug']),
        name: _s(j['subject_name']),
        color: _s(j['color_accent'], '#14B8A2'),
        total: _i(j['total']),
        completed: _i(j['completed']),
        remaining: _i(j['remaining']),
        percent: _d(j['percent']),
      );
}

class Progress {
  final int total, completed, remaining;
  final double percent;
  final List<SubjectProgress> subjects;
  const Progress({this.total = 0, this.completed = 0, this.remaining = 0, this.percent = 0, this.subjects = const []});

  factory Progress.fromJson(Map<String, dynamic> j) => Progress(
        total: _i(j['total']),
        completed: _i(j['completed']),
        remaining: _i(j['remaining']),
        percent: _d(j['percent']),
        subjects: _maps(j['subjects']).map(SubjectProgress.fromJson).toList(),
      );
}

List<Map<String, dynamic>> _maps(dynamic v) =>
    v is List ? v.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList() : <Map<String, dynamic>>[];

// --------------------------------------------------------------------------- weekly study plan
/// One plan task: watch a lecture OR do its homework, on one day.
class PlanTask {
  final String id, day, subjectSlug, subjectName, kind;
  final String? enrollmentId, lectureId, lectureTitle, reason, topicId;
  final int minutes;
  final bool isDone, late;

  const PlanTask({
    required this.id,
    required this.day,
    required this.subjectSlug,
    required this.subjectName,
    this.kind = 'homework',
    this.enrollmentId,
    this.lectureId,
    this.lectureTitle,
    this.reason,
    this.topicId,
    this.minutes = 0,
    this.isDone = false,
    this.late = false,
  });

  factory PlanTask.fromJson(Map<String, dynamic> j) => PlanTask(
        id: _s(j['id']),
        day: _s(j['day']).length >= 10 ? _s(j['day']).substring(0, 10) : _s(j['day']),
        subjectSlug: _s(j['subject_slug']),
        subjectName: _s(j['subject_name']),
        kind: _s(j['kind'], 'homework'),
        enrollmentId: j['enrollment_id'] as String?,
        lectureId: j['lecture_id'] as String?,
        lectureTitle: j['lecture_title'] as String?,
        reason: j['reason'] as String?,
        topicId: j['topic_id'] as String?,
        minutes: _i(j['estimated_minutes']),
        isDone: _b(j['is_done']),
        late: _b(j['late']),
      );

  PlanTask copyWith({bool? isDone}) => PlanTask(
        id: id,
        day: day,
        subjectSlug: subjectSlug,
        subjectName: subjectName,
        kind: kind,
        enrollmentId: enrollmentId,
        lectureId: lectureId,
        lectureTitle: lectureTitle,
        reason: reason,
        topicId: topicId,
        minutes: minutes,
        isDone: isDone ?? this.isDone,
        late: late,
      );

  bool get isWatch => kind == 'watch';

  /// A training session or re-check on [topicId], not work on a lecture.
  bool get isPractice => topicId != null && (kind == 'training' || kind == 'recheck');
}

class BiText {
  final String ar, en;
  const BiText(this.ar, this.en);
  factory BiText.fromJson(Map<String, dynamic> j) => BiText(_s(j['ar']), _s(j['en']));
  String of(String lang) => lang == 'en' ? (en.isEmpty ? ar : en) : (ar.isEmpty ? en : ar);
}

class PlanWarning {
  final String code;
  final BiText text;
  const PlanWarning(this.code, this.text);
  factory PlanWarning.fromJson(Map<String, dynamic> j) => PlanWarning(_s(j['code']), BiText.fromJson(j));
}

class UnscheduledItem {
  final String subjectName, lectureTitle, kind;
  final int minutes;
  final String? due;
  const UnscheduledItem({required this.subjectName, required this.lectureTitle, required this.kind, this.minutes = 0, this.due});
  factory UnscheduledItem.fromJson(Map<String, dynamic> j) => UnscheduledItem(
        subjectName: _s(j['subject_name']),
        lectureTitle: _s(j['lecture_title']),
        kind: _s(j['kind'], 'homework'),
        minutes: _i(j['estimated_minutes']),
        due: j['due'] as String?,
      );
}

class StudyPlan {
  final String weekStart, weekEnd, modelUsed, generatedBy;
  final List<PlanTask> tasks;
  final BiText summary;
  final Map<String, BiText> dayNotes;
  final List<PlanWarning> warnings;
  final List<UnscheduledItem> unscheduled;
  final int overloadMinutes;

  const StudyPlan({
    required this.weekStart,
    required this.weekEnd,
    this.modelUsed = '',
    this.generatedBy = 'code',
    this.tasks = const [],
    this.summary = const BiText('', ''),
    this.dayNotes = const {},
    this.warnings = const [],
    this.unscheduled = const [],
    this.overloadMinutes = 0,
  });

  factory StudyPlan.fromJson(Map<String, dynamic> j) {
    final notes = <String, BiText>{};
    if (j['day_notes'] is Map) {
      (j['day_notes'] as Map).forEach((k, v) {
        final key = '$k';
        if (v is Map) notes[key.length > 10 ? key.substring(0, 10) : key] = BiText.fromJson(Map<String, dynamic>.from(v));
      });
    }
    return StudyPlan(
      weekStart: _s(j['week_start']),
      weekEnd: _s(j['week_end']),
      modelUsed: _s(j['model_used']),
      generatedBy: _s(j['generated_by'], 'code'),
      tasks: _maps(j['tasks']).map(PlanTask.fromJson).toList(),
      summary: BiText(_s(j['summary_ar']), _s(j['summary_en'])),
      dayNotes: notes,
      warnings: _maps(j['warnings']).map(PlanWarning.fromJson).toList(),
      unscheduled: _maps(j['unscheduled']).map(UnscheduledItem.fromJson).toList(),
      overloadMinutes: _i(j['overload_minutes']),
    );
  }

  StudyPlan withTask(PlanTask t) => StudyPlan(
        weekStart: weekStart,
        weekEnd: weekEnd,
        modelUsed: modelUsed,
        generatedBy: generatedBy,
        tasks: [for (final x in tasks) x.id == t.id ? t : x],
        summary: summary,
        dayNotes: dayNotes,
        warnings: warnings,
        unscheduled: unscheduled,
        overloadMinutes: overloadMinutes,
      );

  /// Days that have tasks, in order ("YYYY-MM-DD").
  List<String> get days => (tasks.map((t) => t.day).toSet().toList()..sort());
  List<PlanTask> tasksOn(String day) => tasks.where((t) => t.day == day).toList();
  int get doneCount => tasks.where((t) => t.isDone).length;
  int get minutesLeft => tasks.where((t) => !t.isDone).fold(0, (a, t) => a + t.minutes);
}

// --------------------------------------------------------------------------- AI chats
class ChatMsg {
  final String role; // "user" | "model"
  final String content;
  final String? action; // "plan" -> show the plan button under this reply
  const ChatMsg(this.role, this.content, {this.action});
  bool get fromUser => role == 'user';
  factory ChatMsg.fromJson(Map<String, dynamic> j) => ChatMsg(_s(j['role'], 'model'), _s(j['content']));
}

class ChatHistory {
  final List<ChatMsg> messages;
  final List<String> suggestions;
  const ChatHistory({this.messages = const [], this.suggestions = const []});
  factory ChatHistory.fromJson(Map<String, dynamic> j) => ChatHistory(
        messages: _maps(j['messages']).map(ChatMsg.fromJson).toList(),
        suggestions: (j['suggestions'] is List) ? (j['suggestions'] as List).whereType<String>().toList() : const [],
      );
}

class LectureNotes {
  final String notes, rules;
  const LectureNotes({this.notes = '', this.rules = ''});
  factory LectureNotes.fromJson(Map<String, dynamic> j) => LectureNotes(notes: _s(j['notes']), rules: _s(j['rules']));
}

/// "Test your understanding": the quiz built from the student's own explanation.
class QuizInfo {
  final String phase; // "quiz" | "done"
  final int total, index;
  final double score;
  const QuizInfo({this.phase = 'quiz', this.total = 0, this.index = 0, this.score = 0});

  factory QuizInfo.fromJson(Map<String, dynamic> j) => QuizInfo(
        phase: _s(j['phase'], 'quiz'),
        total: (j['questions'] is List) ? (j['questions'] as List).length : 0,
        index: _i(j['index']),
        score: _d(j['score']),
      );

  bool get running => phase == 'quiz' && index < total;
  bool get done => phase == 'done';
}

class ExplainState {
  final List<ChatMsg> messages;
  final String summary;
  final QuizInfo? quiz;
  const ExplainState({this.messages = const [], this.summary = '', this.quiz});
  factory ExplainState.fromJson(Map<String, dynamic> j) => ExplainState(
        messages: _maps(j['messages']).map(ChatMsg.fromJson).toList(),
        summary: _s(j['summary']),
        quiz: j['quiz'] is Map ? QuizInfo.fromJson(Map<String, dynamic>.from(j['quiz'] as Map)) : null,
      );
}

/// One reply in the explain chat (+ the quiz state when the test is running).
class ExplainReply {
  final String reply;
  final QuizInfo? quiz;
  /// The answer finished a passed test and the backend marked the lecture done.
  final bool lectureCompleted;
  const ExplainReply(this.reply, this.quiz, {this.lectureCompleted = false});
  factory ExplainReply.fromJson(Map<String, dynamic> j) => ExplainReply(
        _s(j['reply']),
        j['quiz'] is Map ? QuizInfo.fromJson(Map<String, dynamic>.from(j['quiz'] as Map)) : null,
        lectureCompleted: j['lecture_completed'] == true,
      );
}

// --------------------------------------------------------------------------- calendar
class CalendarWeek {
  final int index;
  final String start, end;
  final Map<String, List<Lecture>> subjects; // subject slug -> lectures that week
  const CalendarWeek({required this.index, required this.start, required this.end, this.subjects = const {}});

  factory CalendarWeek.fromJson(Map<String, dynamic> j) {
    final subs = <String, List<Lecture>>{};
    if (j['subjects'] is Map) {
      (j['subjects'] as Map).forEach((k, v) {
        subs['$k'] = _maps(v).map(Lecture.fromJson).toList();
      });
    }
    return CalendarWeek(index: _i(j['week_index']), start: _s(j['start_date']), end: _s(j['end_date']), subjects: subs);
  }

  int get lectureCount => subjects.values.fold(0, (a, l) => a + l.length);
}

class CalendarMonth {
  final String key, labelAr, labelEn;
  final List<CalendarWeek> weeks;
  final int total, completed;
  const CalendarMonth({
    required this.key,
    required this.labelAr,
    required this.labelEn,
    this.weeks = const [],
    this.total = 0,
    this.completed = 0,
  });

  factory CalendarMonth.fromJson(Map<String, dynamic> j) => CalendarMonth(
        key: _s(j['month_key']),
        labelAr: _s(j['label_ar']),
        labelEn: _s(j['label_en']),
        weeks: _maps(j['weeks']).map(CalendarWeek.fromJson).toList(),
        total: _i(j['total_lectures']),
        completed: _i(j['completed_lectures']),
      );

  String label(String lang) => lang == 'en' ? labelEn : labelAr;
}

/// "#14B8A2" -> an opaque ARGB int for Color(...)
int hexToArgb(String hex, {int fallback = 0xFF14B8A2}) {
  var h = hex.replaceAll('#', '');
  if (h.length == 6) h = 'FF$h';
  return int.tryParse(h, radix: 16) ?? fallback;
}
