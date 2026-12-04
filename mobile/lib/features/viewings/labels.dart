import 'package:flutter/material.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';

String viewingStatusLabel(AppLocalizations t, ViewingStatus status) =>
    switch (status) {
      ViewingStatus.confirmed => t.viewingStatusConfirmed,
      ViewingStatus.cancelledTenant => t.viewingStatusCancelled,
      ViewingStatus.cancelledStaff => t.viewingStatusCancelledStaff,
      ViewingStatus.attended => t.viewingStatusAttended,
      ViewingStatus.noShow => t.viewingStatusNoShow,
    };

/// "Sat, Dec 6 · 10:00" in Dar es Salaam time.
String formatViewingWhen(DateTime time, String locale) =>
    '${formatSlotDay(time, locale)} · ${formatSlotTime(time, locale)}';

/// User-facing text for a booking or cancellation error.
String viewingErrorText(AppLocalizations t, Object error) {
  if (error is! ApiException) return t.loadError;
  return switch (error.code) {
    'network' => t.offline,
    'slot_taken' => t.errorSlotTaken,
    'slot_unavailable' => t.errorSlotUnavailable,
    'overlapping_booking' => t.errorOverlappingBooking,
    'listing_already_booked' => t.errorListingAlreadyBooked,
    'too_many_bookings' => t.errorTooManyBookings,
    'name_required' => t.viewingNameRequired,
    'cancel_cutoff_passed' => t.viewingLateChange,
    'not_cancellable' => t.errorNotCancellable,
    _ => error.isNotFound ? t.noLongerAvailable : t.loadError,
  };
}

class ViewingStatusChip extends StatelessWidget {
  const ViewingStatusChip({super.key, required this.status});

  final ViewingStatus status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (bg, fg) = switch (status) {
      ViewingStatus.confirmed => (
        scheme.primaryContainer,
        scheme.onPrimaryContainer,
      ),
      ViewingStatus.attended => (
        scheme.secondaryContainer,
        scheme.onSecondaryContainer,
      ),
      ViewingStatus.noShow => (scheme.errorContainer, scheme.onErrorContainer),
      _ => (scheme.surfaceContainerHighest, scheme.onSurfaceVariant),
    };
    return Chip(
      label: Text(viewingStatusLabel(AppLocalizations.of(context), status)),
      labelStyle: TextStyle(color: fg),
      backgroundColor: bg,
      side: BorderSide.none,
      visualDensity: VisualDensity.compact,
    );
  }
}
