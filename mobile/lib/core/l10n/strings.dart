import 'string_data.dart';

/// Weekdays are 0 = Monday .. 6 = Sunday everywhere in the API. The UI shows the Egyptian week
/// starting on Saturday.
const List<int> kWeekOrder = [5, 6, 0, 1, 2, 3, 4];

const List<String> _arLong = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد'];
const List<String> _arShort = ['اثنين', 'ثلاثاء', 'أربعاء', 'خميس', 'جمعة', 'سبت', 'أحد'];
const List<String> _enLong = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const List<String> _enShort = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/// Tiny dependency-free translator: `s('home.today')`, `s('home.greeting', {'name': 'Ali'})`.
class S {
  final String lang;
  const S(this.lang);

  bool get isAr => lang == 'ar';

  String call(String key, [Map<String, String>? args]) {
    var v = (isAr ? kArabic[key] : kEnglish[key]) ?? kEnglish[key] ?? key;
    if (args != null) {
      args.forEach((k, val) => v = v.replaceAll('{$k}', val));
    }
    return v;
  }

  /// [weekday] is the API number: 0 = Monday .. 6 = Sunday.
  String dayShort(int weekday) => (isAr ? _arShort : _enShort)[weekday % 7];
  String dayLong(int weekday) => (isAr ? _arLong : _enLong)[weekday % 7];
}
