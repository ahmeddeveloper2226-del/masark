import '../../core/l10n/strings.dart';
import '../../data/models/models.dart';

/// "Sat، Mon" in Saturday-first order.
String daysText(List<int> days, S s) {
  final sep = s.isAr ? '، ' : ', ';
  return kWeekOrder.where(days.contains).map(s.dayShort).join(sep);
}

/// One-line schedule: "Online: Mon, Thu · In person: Sat" or "No schedule (add manually)".
String scheduleSummary(Subject subject, S s) {
  final parts = <String>[];
  if (subject.uploadDays.isNotEmpty) parts.add(s('subj.online_on', {'days': daysText(subject.uploadDays, s)}));
  if (subject.offlineDays.isNotEmpty) parts.add(s('subj.offline_on', {'days': daysText(subject.offlineDays, s)}));
  return parts.isEmpty ? s('subj.schedule_none') : parts.join(' · ');
}
