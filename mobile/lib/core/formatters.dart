import 'package:intl/intl.dart';

final _tsh = NumberFormat.decimalPattern('en');

/// Formats whole shillings, e.g. 150000 -> "TSh 150,000".
String formatTsh(int amount) => 'TSh ${_tsh.format(amount)}';

/// Dar es Salaam wall-clock time (UTC+3, no daylight saving), whatever the phone's timezone.
DateTime toEat(DateTime time) => time.toUtc().add(const Duration(hours: 3));

String _format(DateFormat Function(String locale) pattern, DateTime time, String locale) {
  try {
    return pattern(locale).format(toEat(time));
  } catch (_) {
    return pattern('en').format(toEat(time));
  }
}

/// e.g. "Sat, Dec 6" (en) / "Jumamosi, 6 Des" (sw), in Dar es Salaam time.
String formatSlotDay(DateTime time, String locale) => _format(DateFormat.MMMEd, time, locale);

/// e.g. "09:30", in Dar es Salaam time.
String formatSlotTime(DateTime time, String locale) => _format(DateFormat.Hm, time, locale);
