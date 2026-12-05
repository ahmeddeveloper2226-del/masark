import '../l10n/strings.dart';

/// Dates travel as "YYYY-MM-DD" strings (the backend never sends time zones for lecture days).
DateTime? parseDay(String? iso) {
  if (iso == null || iso.length < 10) return null;
  try {
    final p = iso.substring(0, 10).split('-');
    return DateTime(int.parse(p[0]), int.parse(p[1]), int.parse(p[2]));
  } catch (_) {
    return null;
  }
}

String toIso(DateTime d) =>
    '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

DateTime dateOnly(DateTime d) => DateTime(d.year, d.month, d.day);

int daysBetween(DateTime from, DateTime to) =>
    dateOnly(to).difference(dateOnly(from)).inDays;

/// "Today" / "Yesterday" / "Tomorrow" / "Monday 30/11".
String relativeDay(String iso, S s, {DateTime? now}) {
  final d = parseDay(iso);
  if (d == null) return iso;
  final diff = daysBetween(now ?? DateTime.now(), d);
  if (diff == 0) return s('home.today');
  if (diff == -1) return s('home.yesterday');
  if (diff == 1) return s('home.tomorrow');
  return '${s.dayLong(d.weekday - 1)} ${d.day}/${d.month}';
}

/// 135 -> "2h 15m" / "2 س 15 د".
String fmtMinutes(int minutes, S s) {
  final h = minutes ~/ 60, m = minutes % 60;
  final hs = '$h${s.isAr ? ' ' : ''}${s('common.h')}';
  final ms = '$m${s.isAr ? ' ' : ''}${s('common.min')}';
  if (h == 0) return s.isAr ? ms : '${m}m';
  if (m == 0) return hs;
  return s.isAr ? '$hs $ms' : '${h}h ${m}m';
}

/// Due-date text for a task: "Due today", "Due tomorrow", "Due Thursday 3/12", "2 days overdue".
String dueText(String? dueIso, bool overdue, S s, {DateTime? now}) {
  final d = parseDay(dueIso);
  if (d == null) return '';
  final diff = daysBetween(now ?? DateTime.now(), d);
  if (overdue || diff < 0) {
    final n = -diff;
    return n <= 1 ? s('home.overdue_one') : s('home.overdue_by', {'n': '$n'});
  }
  if (diff == 0) return s('home.due_today');
  if (diff == 1) return s('home.due_tomorrow');
  return s('home.due_on', {'day': '${s.dayLong(d.weekday - 1)} ${d.day}/${d.month}'});
}
