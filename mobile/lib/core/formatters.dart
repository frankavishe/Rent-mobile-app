import 'package:intl/intl.dart';

final _tsh = NumberFormat.decimalPattern('en');

/// Formats whole shillings, e.g. 150000 -> "TSh 150,000".
String formatTsh(int amount) => 'TSh ${_tsh.format(amount)}';
