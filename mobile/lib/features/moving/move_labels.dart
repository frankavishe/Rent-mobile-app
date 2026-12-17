import 'package:flutter/material.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';

String moveErrorText(AppLocalizations t, Object error) {
  if (error is! ApiException) return t.loadError;
  return switch (error.code) {
    'network' => t.offline,
    'invalid_date' => t.errorMoveDate,
    'invalid_point' => t.errorMovePoint,
    'invalid_phone' || 'invalid_provider' => t.errorInvalidPhone,
    'payment_unavailable' => t.errorPaymentUnavailable,
    'payment_pending' => t.errorMovePaymentPending,
    'quote_expired' => t.errorQuoteExpired,
    'not_payable' => t.errorMoveNotPayable,
    'too_late' => t.moveCancelTooLate,
    'not_cancellable' => t.errorMoveNotCancellable,
    _ => t.loadError,
  };
}

String truckSizeLabel(AppLocalizations t, TruckSize size) => switch (size) {
  TruckSize.kirikuu => t.moveSizeKirikuu,
  TruckSize.canter => t.moveSizeCanter,
};

String truckSizeBody(AppLocalizations t, TruckSize size) => switch (size) {
  TruckSize.kirikuu => t.moveSizeKirikuuBody,
  TruckSize.canter => t.moveSizeCanterBody,
};

String moveWindowLabel(AppLocalizations t, MoveWindow window) => switch (window) {
  MoveWindow.morning => t.moveWindowMorning,
  MoveWindow.midday => t.moveWindowMidday,
  MoveWindow.afternoon => t.moveWindowAfternoon,
};

/// Fixed window times (research R6), used when the defaults haven't loaded.
String moveWindowTimes(MoveWindow window) => switch (window) {
  MoveWindow.morning => '08:00–11:00',
  MoveWindow.midday => '11:00–14:00',
  MoveWindow.afternoon => '14:00–17:00',
};

String moveStatusLabel(AppLocalizations t, MoveStatus status) => switch (status) {
  MoveStatus.requested => t.moveStatusRequested,
  MoveStatus.quoted => t.moveStatusQuoted,
  MoveStatus.quoteExpired => t.moveStatusQuoteExpired,
  MoveStatus.booked => t.moveStatusBooked,
  MoveStatus.completed => t.moveStatusCompleted,
  MoveStatus.cancelledTenant => t.moveStatusCancelledTenant,
  MoveStatus.cancelledStaff => t.moveStatusCancelledStaff,
};

class MoveStatusChip extends StatelessWidget {
  const MoveStatusChip({super.key, required this.status});

  final MoveStatus status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (bg, fg) = switch (status) {
      MoveStatus.booked || MoveStatus.completed => (scheme.tertiaryContainer, scheme.onTertiaryContainer),
      MoveStatus.requested || MoveStatus.quoted => (scheme.primaryContainer, scheme.onPrimaryContainer),
      MoveStatus.cancelledStaff => (scheme.errorContainer, scheme.onErrorContainer),
      MoveStatus.quoteExpired ||
      MoveStatus.cancelledTenant => (scheme.surfaceContainerHighest, scheme.onSurfaceVariant),
    };
    return Chip(
      key: ValueKey('move-status-${status.api}'),
      label: Text(moveStatusLabel(AppLocalizations.of(context), status)),
      labelStyle: TextStyle(color: fg),
      backgroundColor: bg,
      side: BorderSide.none,
      visualDensity: VisualDensity.compact,
    );
  }
}

/// A calendar day (no time) such as the move date, e.g. "Sat, Dec 12". Formatted from midday
/// UTC+3 so the phone's own timezone can't shift it to another day.
String formatMoveDay(DateTime day, String locale) =>
    formatSlotDay(DateTime.utc(day.year, day.month, day.day, 9), locale);
