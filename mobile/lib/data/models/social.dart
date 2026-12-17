// Models for points & ranks, spaced review, weak spots, the catch-up plan and the community.
// Every factory tolerates missing fields (older servers, partial answers).

int _i(dynamic v, [int d = 0]) => v is num ? v.toInt() : d;
double _d(dynamic v, [double d = 0]) => v is num ? v.toDouble() : d;
String _s(dynamic v, [String d = '']) => v is String ? v : d;
bool _b(dynamic v, [bool d = false]) => v is bool ? v : d;
List<Map<String, dynamic>> _maps(dynamic v) =>
    v is List ? v.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList() : const [];
DateTime? _date(dynamic v) => v is String ? DateTime.tryParse(v)?.toLocal() : null;

// --------------------------------------------------------------------------- points & ranks
/// Ranks by all-time points: seed, explorer, achiever, star, expert, master, legend.
const kTierKeys = ['seed', 'explorer', 'achiever', 'star', 'expert', 'master', 'legend'];

class Tier {
  final String key;
  final int index, min;
  final int? nextMin;
  final double progress;
  const Tier({this.key = 'seed', this.index = 0, this.min = 0, this.nextMin, this.progress = 0});
  factory Tier.fromJson(Map<String, dynamic> j) => Tier(
        key: _s(j['key'], 'seed'),
        index: _i(j['index']),
        min: _i(j['min']),
        nextMin: j['next_min'] is num ? (j['next_min'] as num).toInt() : null,
        progress: _d(j['progress']),
      );
}

/// One badge: [level] 0 (not yet) .. 3 (gold); [next] = how many are needed for the next level.
class PointBadge {
  final String key;
  final int level, count;
  final int? next;
  const PointBadge(this.key, {this.level = 0, this.count = 0, this.next});
  factory PointBadge.fromJson(Map<String, dynamic> j) =>
      PointBadge(_s(j['key']), level: _i(j['level']), count: _i(j['count']), next: j['next'] is num ? (j['next'] as num).toInt() : null);
}

/// What a student gave the others in the community.
class Contributions {
  final int posts, helpful, answers, picked, wins;
  const Contributions({this.posts = 0, this.helpful = 0, this.answers = 0, this.picked = 0, this.wins = 0});
  factory Contributions.fromJson(Map<String, dynamic> j) => Contributions(
      posts: _i(j['posts']), helpful: _i(j['helpful']), answers: _i(j['answers']), picked: _i(j['picked']), wins: _i(j['wins']));
}

/// Something Masark told the user.
class InboxItem {
  final String id, kind, group, title, body, route;
  final bool seen;
  final DateTime? at;
  const InboxItem(
      {required this.id, this.kind = '', this.group = '', this.title = '', this.body = '', this.route = '', this.seen = true, this.at});
  factory InboxItem.fromJson(Map<String, dynamic> j) => InboxItem(
        id: _s(j['id']),
        kind: _s(j['kind']),
        group: _s(j['group']),
        title: _s(j['title']),
        body: _s(j['body']),
        route: _s(j['route']),
        seen: _b(j['seen'], true),
        at: _date(j['at']),
      );
}

class Inbox {
  final List<InboxItem> items;
  final int unseen;
  const Inbox({this.items = const [], this.unseen = 0});
  factory Inbox.fromJson(Map<String, dynamic> j) =>
      Inbox(items: _maps(j['items']).map(InboxItem.fromJson).toList(), unseen: _i(j['unseen']));
}

/// A topic of a subject that has posts.
class TopicSpace {
  final String id, name, unit;
  final int posts, open;
  const TopicSpace({required this.id, this.name = '', this.unit = '', this.posts = 0, this.open = 0});
  factory TopicSpace.fromJson(Map<String, dynamic> j) => TopicSpace(
      id: _s(j['topic_id']), name: _s(j['name']), unit: _s(j['unit']), posts: _i(j['posts']), open: _i(j['open']));
}

class PointsSummary {
  final double total, weekPoints;
  final int studyDays, studyGoal;
  final List<PointBadge> badges;
  final Tier tier;
  final int? rankInGrade;
  final int gradeCount;
  final bool hidden;
  const PointsSummary({this.studyDays = 0, this.studyGoal = 5, this.badges = const [], this.total = 0, this.weekPoints = 0, this.tier = const Tier(), this.rankInGrade,
      this.gradeCount = 0, this.hidden = false});
  factory PointsSummary.fromJson(Map<String, dynamic> j) => PointsSummary(
        studyDays: _i(j['study_days']),
        studyGoal: _i(j['study_goal'], 5),
        badges: _maps(j['badges']).map(PointBadge.fromJson).toList(),
        total: _d(j['total']),
        weekPoints: _d(j['week_points']),
        tier: j['tier'] is Map ? Tier.fromJson(Map<String, dynamic>.from(j['tier'] as Map)) : const Tier(),
        rankInGrade: j['rank_in_grade'] is num ? (j['rank_in_grade'] as num).toInt() : null,
        gradeCount: _i(j['grade_count']),
        hidden: _b(j['hidden']),
      );
}

class LeaderEntry {
  final int rank;
  final String uid, name, tier;
  final String? photoUrl;
  final double score;
  final bool isMe;
  const LeaderEntry(
      {required this.rank, required this.uid, required this.name, this.tier = 'seed', this.photoUrl,
      this.score = 0, this.isMe = false});
  factory LeaderEntry.fromJson(Map<String, dynamic> j) => LeaderEntry(
        rank: _i(j['rank']),
        uid: _s(j['uid']),
        name: _s(j['name'], 'Student'),
        tier: _s(j['tier'], 'seed'),
        photoUrl: j['photo_url'] as String?,
        score: _d(j['score']),
        isMe: _b(j['is_me']),
      );
}

class Leaderboard {
  final List<LeaderEntry> entries;
  final LeaderEntry? me;
  final int count;
  const Leaderboard({this.entries = const [], this.me, this.count = 0});
  factory Leaderboard.fromJson(Map<String, dynamic> j) => Leaderboard(
        entries: _maps(j['entries']).map(LeaderEntry.fromJson).toList(),
        me: j['me'] is Map ? LeaderEntry.fromJson(Map<String, dynamic>.from(j['me'] as Map)) : null,
        count: _i(j['count']),
      );
}

// --------------------------------------------------------------------------- spaced review
class ReviewDue {
  final String enrollmentId, lectureId, lectureTitle, subjectSlug, subjectName, color, due;
  final int overdueDays, step;
  final double? lastScore;
  final bool hasMaterial;
  const ReviewDue({
    required this.enrollmentId,
    required this.lectureId,
    required this.lectureTitle,
    this.subjectSlug = '',
    this.subjectName = '',
    this.color = '#14B8A2',
    this.due = '',
    this.overdueDays = 0,
    this.step = 0,
    this.lastScore,
    this.hasMaterial = false,
  });
  factory ReviewDue.fromJson(Map<String, dynamic> j) => ReviewDue(
        enrollmentId: _s(j['enrollment_id']),
        lectureId: _s(j['lecture_id']),
        lectureTitle: _s(j['lecture_title']),
        subjectSlug: _s(j['subject_slug']),
        subjectName: _s(j['subject_name']),
        color: _s(j['color_accent'], '#14B8A2'),
        due: _s(j['due']),
        overdueDays: _i(j['overdue_days']),
        step: _i(j['step']),
        lastScore: j['last_score'] is num ? (j['last_score'] as num).toDouble() : null,
        hasMaterial: _b(j['has_material']),
      );
}

/// Today's reviews + how many finished lectures cannot be reviewed yet (no notes / no test).
class ReviewsToday {
  final List<ReviewDue> due;
  final int needsMaterial;
  const ReviewsToday({this.due = const [], this.needsMaterial = 0});
  factory ReviewsToday.fromJson(dynamic j) {
    if (j is List) return ReviewsToday(due: _maps(j).map(ReviewDue.fromJson).toList()); // older server
    final m = j is Map ? Map<String, dynamic>.from(j) : <String, dynamic>{};
    return ReviewsToday(
        due: _maps(m['due']).map(ReviewDue.fromJson).toList(), needsMaterial: _i(m['needs_material']));
  }
}

class ReviewResult {
  final String nextDue;
  final int intervalDays, points;
  const ReviewResult({this.nextDue = '', this.intervalDays = 1, this.points = 0});
  factory ReviewResult.fromJson(Map<String, dynamic> j) =>
      ReviewResult(nextDue: _s(j['next_due']), intervalDays: _i(j['interval_days'], 1), points: _i(j['points']));
}

class GradeResult {
  final String verdict, feedback;
  const GradeResult(this.verdict, this.feedback);
  factory GradeResult.fromJson(Map<String, dynamic> j) => GradeResult(_s(j['verdict'], 'partial'), _s(j['feedback']));
  double get score => verdict == 'correct' ? 1 : (verdict == 'partial' ? 0.5 : 0);
}

// --------------------------------------------------------------------------- weak spots
class WeakSpot {
  final String id, enrollmentId, subjectName, subjectSlug, color, lectureId, lectureTitle;
  final String question, answer, feedback, verdict;
  final String workKind; // exam | homework when it comes from marked work
  final int hits, misses, needed;
  const WeakSpot({
    required this.id,
    this.enrollmentId = '',
    this.subjectName = '',
    this.subjectSlug = '',
    this.color = '#14B8A2',
    this.lectureId = '',
    this.lectureTitle = '',
    this.question = '',
    this.answer = '',
    this.feedback = '',
    this.verdict = 'wrong',
    this.hits = 0,
    this.misses = 1,
    this.needed = 2,
    this.workKind = '',
  });
  factory WeakSpot.fromJson(Map<String, dynamic> j) => WeakSpot(
        id: _s(j['id']),
        enrollmentId: _s(j['enrollment_id']),
        subjectName: _s(j['subject_name']),
        subjectSlug: _s(j['subject_slug']),
        color: _s(j['color_accent'], '#14B8A2'),
        lectureId: _s(j['lecture_id']),
        lectureTitle: _s(j['lecture_title']),
        question: _s(j['question']),
        answer: _s(j['answer']),
        feedback: _s(j['feedback']),
        verdict: _s(j['verdict'], 'wrong'),
        hits: _i(j['hits']),
        misses: _i(j['misses'], 1),
        needed: _i(j['needed'], 2),
        workKind: _s(j['work_kind']),
      );
}

class WeakSubject {
  final String enrollmentId, subjectName, subjectSlug, color;
  final int count;
  const WeakSubject(
      {required this.enrollmentId, this.subjectName = '', this.subjectSlug = '', this.color = '#14B8A2', this.count = 0});
  factory WeakSubject.fromJson(Map<String, dynamic> j) => WeakSubject(
        enrollmentId: _s(j['enrollment_id']),
        subjectName: _s(j['subject_name']),
        subjectSlug: _s(j['subject_slug']),
        color: _s(j['color_accent'], '#14B8A2'),
        count: _i(j['count']),
      );
}

class WeakSpots {
  final List<WeakSubject> subjects;
  final List<WeakSpot> spots;
  const WeakSpots({this.subjects = const [], this.spots = const []});
  factory WeakSpots.fromJson(Map<String, dynamic> j) => WeakSpots(
        subjects: _maps(j['subjects']).map(WeakSubject.fromJson).toList(),
        spots: _maps(j['spots']).map(WeakSpot.fromJson).toList(),
      );
  int get total => subjects.fold(0, (a, s) => a + s.count);
}

class WeakAnswer {
  final String verdict, feedback;
  final int hits, needed, points;
  final bool resolved;
  const WeakAnswer(
      {this.verdict = 'wrong', this.feedback = '', this.hits = 0, this.needed = 2, this.points = 0, this.resolved = false});
  factory WeakAnswer.fromJson(Map<String, dynamic> j) => WeakAnswer(
        verdict: _s(j['verdict'], 'wrong'),
        feedback: _s(j['feedback']),
        hits: _i(j['hits']),
        needed: _i(j['needed'], 2),
        points: _i(j['points']),
        resolved: _b(j['resolved']),
      );
}

// --------------------------------------------------------------------------- catch-up plan
class CatchUpItem {
  final String enrollmentId, lectureId, kind, subjectName, subjectSlug, lectureTitle;
  final int minutes;
  final bool done;
  const CatchUpItem({
    required this.enrollmentId,
    required this.lectureId,
    this.kind = 'homework',
    this.subjectName = '',
    this.subjectSlug = '',
    this.lectureTitle = '',
    this.minutes = 0,
    this.done = false,
  });
  bool get isWatch => kind == 'watch';
  factory CatchUpItem.fromJson(Map<String, dynamic> j) => CatchUpItem(
        enrollmentId: _s(j['enrollment_id']),
        lectureId: _s(j['lecture_id']),
        kind: _s(j['kind'], 'homework'),
        subjectName: _s(j['subject_name']),
        subjectSlug: _s(j['subject_slug']),
        lectureTitle: _s(j['lecture_title']),
        minutes: _i(j['minutes']),
        done: _b(j['done']),
      );
}

class CatchUpDay {
  final String date;
  final int minutes;
  final List<CatchUpItem> items;
  final bool done;
  const CatchUpDay({required this.date, this.minutes = 0, this.items = const [], this.done = false});
  factory CatchUpDay.fromJson(Map<String, dynamic> j) => CatchUpDay(
        date: _s(j['date']),
        minutes: _i(j['minutes']),
        items: _maps(j['items']).map(CatchUpItem.fromJson).toList(),
        done: _b(j['done']),
      );
}

class CatchUpPlan {
  final String start, today;
  final int daysRequested, doneItems, totalItems, unplaced, pointsEarned;
  final bool completed, fits;
  final List<CatchUpDay> days;
  const CatchUpPlan({
    this.start = '',
    this.today = '',
    this.daysRequested = 7,
    this.doneItems = 0,
    this.totalItems = 0,
    this.unplaced = 0,
    this.pointsEarned = 0,
    this.completed = false,
    this.fits = true,
    this.days = const [],
  });
  double get progress => totalItems == 0 ? 0 : doneItems / totalItems;
  factory CatchUpPlan.fromJson(Map<String, dynamic> j) => CatchUpPlan(
        start: _s(j['start']),
        today: _s(j['today']),
        daysRequested: _i(j['days_requested'], 7),
        doneItems: _i(j['done_items']),
        totalItems: _i(j['total_items']),
        unplaced: _i(j['unplaced']),
        pointsEarned: _i(j['points_earned']),
        completed: _b(j['completed']),
        fits: _b(j['fits'], true),
        days: _maps(j['days']).map(CatchUpDay.fromJson).toList(),
      );
}

class CatchUp {
  final bool behind;
  final int overdueItems, overdueMinutes, oldestDays;
  final CatchUpPlan? plan;
  const CatchUp({this.behind = false, this.overdueItems = 0, this.overdueMinutes = 0, this.oldestDays = 0, this.plan});
  factory CatchUp.fromJson(Map<String, dynamic> j) => CatchUp(
        behind: _b(j['behind']),
        overdueItems: _i(j['overdue_items']),
        overdueMinutes: _i(j['overdue_minutes']),
        oldestDays: _i(j['oldest_days']),
        plan: j['plan'] is Map ? CatchUpPlan.fromJson(Map<String, dynamic>.from(j['plan'] as Map)) : null,
      );
}

// --------------------------------------------------------------------------- community
class Attachment {
  final String id, type, name, url;
  final int size;
  const Attachment({required this.id, this.type = 'image', this.name = '', this.url = '', this.size = 0});
  bool get isImage => type == 'image';
  factory Attachment.fromJson(Map<String, dynamic> j) => Attachment(
        id: _s(j['id']),
        type: _s(j['type'], 'image'),
        name: _s(j['name']),
        url: _s(j['url']),
        size: _i(j['size']),
      );
}

class PostAuthor {
  final String uid, name, tier;
  final bool isMe;
  const PostAuthor({this.uid = '', this.name = '', this.tier = 'seed', this.isMe = false});
  factory PostAuthor.fromJson(Map<String, dynamic> j) =>
      PostAuthor(uid: _s(j['uid']), name: _s(j['name'], 'Student'), tier: _s(j['tier'], 'seed'), isMe: _b(j['is_me']));
}

class CommunityPost {
  final String id, subjectSlug, subjectName, lesson, kind, text;
  final List<Attachment> attachments;
  final PostAuthor author;
  final DateTime? createdAt;
  final int helpfulCount, commentCount, votesThisWeek;
  final bool iFoundHelpful, iVoted, isMine, hidden, weeklyWinner;
  final String? topicId, topicName;
  final String? pickedBy; // the teacher who recommended it
  final String? correctedBy, correction; // what a teacher added
  final String? hiddenWhy; // only for the author
  final bool answered, edited;
  const CommunityPost({
    this.topicId,
    this.topicName,
    this.pickedBy,
    this.correctedBy,
    this.correction,
    this.hiddenWhy,
    this.answered = false,
    this.edited = false,
    required this.id,
    this.subjectSlug = '',
    this.subjectName = '',
    this.lesson = '',
    this.kind = 'summary',
    this.text = '',
    this.attachments = const [],
    this.author = const PostAuthor(),
    this.createdAt,
    this.helpfulCount = 0,
    this.commentCount = 0,
    this.votesThisWeek = 0,
    this.iFoundHelpful = false,
    this.iVoted = false,
    this.isMine = false,
    this.hidden = false,
    this.weeklyWinner = false,
  });
  bool get isQuestion => kind == 'question';
  List<Attachment> get images => attachments.where((a) => a.isImage).toList();
  List<Attachment> get pdfs => attachments.where((a) => !a.isImage).toList();

  factory CommunityPost.fromJson(Map<String, dynamic> j) => CommunityPost(
        topicId: j['topic_id'] as String?,
        topicName: j['topic_name'] as String?,
        pickedBy: j['pick'] is Map ? _s((j['pick'] as Map)['teacher']) : null,
        correctedBy: j['correction'] is Map ? _s((j['correction'] as Map)['teacher']) : null,
        correction: j['correction'] is Map ? _s((j['correction'] as Map)['text']) : null,
        hiddenWhy: j['hidden_why'] as String?,
        answered: _b(j['answered']),
        edited: _b(j['edited']),
        id: _s(j['id']),
        subjectSlug: _s(j['subject_slug']),
        subjectName: _s(j['subject_name']),
        lesson: _s(j['lesson']),
        kind: _s(j['kind'], 'summary'),
        text: _s(j['text']),
        attachments: _maps(j['attachments']).map(Attachment.fromJson).toList(),
        author: j['author'] is Map ? PostAuthor.fromJson(Map<String, dynamic>.from(j['author'] as Map)) : const PostAuthor(),
        createdAt: _date(j['created_at']),
        helpfulCount: _i(j['helpful_count']),
        commentCount: _i(j['comment_count']),
        votesThisWeek: _i(j['votes_this_week']),
        iFoundHelpful: _b(j['i_found_helpful']),
        iVoted: _b(j['i_voted']),
        isMine: _b(j['is_mine']),
        hidden: _b(j['hidden']),
        weeklyWinner: _maps(j['badges']).any((b) => b['type'] == 'weekly_winner'),
      );

  CommunityPost copyWith(
          {bool? iFoundHelpful, int? helpfulCount, bool? iVoted, int? votesThisWeek, int? commentCount, bool? answered}) =>
      CommunityPost(
        topicId: topicId,
        topicName: topicName,
        pickedBy: pickedBy,
        correctedBy: correctedBy,
        correction: correction,
        hiddenWhy: hiddenWhy,
        answered: answered ?? this.answered,
        edited: edited,
        id: id,
        subjectSlug: subjectSlug,
        subjectName: subjectName,
        lesson: lesson,
        kind: kind,
        text: text,
        attachments: attachments,
        author: author,
        createdAt: createdAt,
        helpfulCount: helpfulCount ?? this.helpfulCount,
        commentCount: commentCount ?? this.commentCount,
        votesThisWeek: votesThisWeek ?? this.votesThisWeek,
        iFoundHelpful: iFoundHelpful ?? this.iFoundHelpful,
        iVoted: iVoted ?? this.iVoted,
        isMine: isMine,
        hidden: hidden,
        weeklyWinner: weeklyWinner,
      );
}

class PostComment {
  final String id, text, authorName, authorUid;
  final bool isMine, isAnswer;
  final DateTime? createdAt;
  const PostComment(
      {required this.id, this.text = '', this.authorName = '', this.authorUid = '', this.isMine = false, this.isAnswer = false, this.createdAt});
  factory PostComment.fromJson(Map<String, dynamic> j) => PostComment(
        id: _s(j['id']),
        text: _s(j['text']),
        authorName: _s(j['author_name'], 'Student'),
        authorUid: _s(j['author_uid']),
        isMine: _b(j['is_mine']),
        isAnswer: _b(j['is_answer']),
        createdAt: _date(j['created_at']),
      );
}

class CommunitySubject {
  final String slug, name, color;
  const CommunitySubject({required this.slug, this.name = '', this.color = '#14B8A2'});
  factory CommunitySubject.fromJson(Map<String, dynamic> j) =>
      CommunitySubject(slug: _s(j['slug']), name: _s(j['name']), color: _s(j['color'], '#14B8A2'));
}

class FeedPage {
  final List<CommunityPost> posts;
  final int? nextOffset;
  const FeedPage({this.posts = const [], this.nextOffset});
  factory FeedPage.fromJson(Map<String, dynamic> j) => FeedPage(
        posts: _maps(j['posts']).map(CommunityPost.fromJson).toList(),
        nextOffset: j['next_offset'] is num ? (j['next_offset'] as num).toInt() : null,
      );
}

class RaceSubject {
  final String slug, name;
  final List<CommunityPost> posts;
  final String? myVote;
  const RaceSubject({required this.slug, this.name = '', this.posts = const [], this.myVote});
  factory RaceSubject.fromJson(Map<String, dynamic> j) => RaceSubject(
        slug: _s(j['subject_slug']),
        name: _s(j['subject_name']),
        posts: _maps(j['posts']).map(CommunityPost.fromJson).toList(),
        myVote: j['my_vote'] as String?,
      );
}

class Winner {
  final String week, subjectSlug, subjectName, postId, lesson, kind, authorName;
  final int votes;
  final bool isMe;
  const Winner({
    this.week = '',
    this.subjectSlug = '',
    this.subjectName = '',
    this.postId = '',
    this.lesson = '',
    this.kind = 'summary',
    this.authorName = '',
    this.votes = 0,
    this.isMe = false,
  });
  factory Winner.fromJson(Map<String, dynamic> j) => Winner(
        week: _s(j['week']),
        subjectSlug: _s(j['subject_slug']),
        subjectName: _s(j['subject_name']),
        postId: _s(j['post_id']),
        lesson: _s(j['lesson']),
        kind: _s(j['kind'], 'summary'),
        authorName: _s(j['author_name']),
        votes: _i(j['votes']),
        isMe: _b(j['is_me']),
      );
}

class BestOfWeek {
  final String week, endsOn;
  final int daysLeft;
  final List<RaceSubject> race;
  final List<Winner> lastWeek, hallOfFame;
  const BestOfWeek(
      {this.week = '', this.endsOn = '', this.daysLeft = 0, this.race = const [], this.lastWeek = const [],
      this.hallOfFame = const []});
  factory BestOfWeek.fromJson(Map<String, dynamic> j) => BestOfWeek(
        week: _s(j['week']),
        endsOn: _s(j['ends_on']),
        daysLeft: _i(j['days_left']),
        race: _maps(j['race']).map(RaceSubject.fromJson).toList(),
        lastWeek: _maps(j['last_week']).map(Winner.fromJson).toList(),
        hallOfFame: _maps(j['hall_of_fame']).map(Winner.fromJson).toList(),
      );
}
