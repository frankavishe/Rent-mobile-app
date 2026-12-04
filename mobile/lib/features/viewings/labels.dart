import 'package:flutter/material.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';

String viewingStatusLabel(AppLocalizations t, ViewingStatus status) =>
    switch (status) {
      ViewingStatus.awaitingPayment => t.viewingStatusAwaitingPayment,
      ViewingStatus.confirmed => t.viewingStatusConfirmed,
      ViewingStatus.cancelledTenant => t.viewingStatusCancelled,
      ViewingStatus.cancelledStaff => t.viewingStatusCancelledStaff,
      ViewingStatus.attended => t.viewingStatusAttended,
      ViewingStatus.noShow => t.viewingStatusNoShow,
      ViewingStatus.expired => t.viewingStatusExpired,
    };

String depositStatusLabel(AppLocalizations t, DepositStatus status) =>
    switch (status) {
      DepositStatus.awaitingPayment => t.depositStatusAwaitingPayment,
      DepositStatus.paymentFailed => t.depositStatusPaymentFailed,
      DepositStatus.held => t.depositStatusHeld,
      DepositStatus.refundInProgress => t.depositStatusRefundInProgress,
      DepositStatus.refunded => t.depositStatusRefunded,
      DepositStatus.forfeited => t.depositStatusForfeited,
      DepositStatus.credited => t.depositStatusCredited,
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
    'payment_in_progress' => t.errorPaymentInProgress,
    'payment_unavailable' => t.errorPaymentUnavailable,
    'invalid_phone' || 'invalid_provider' => t.errorInvalidPhone,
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

/// A small chip with the tenant-facing deposit status.
class DepositStatusChip extends StatelessWidget {
  const DepositStatusChip({super.key, required this.status});

  final DepositStatus status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (bg, fg) = switch (status) {
      DepositStatus.held || DepositStatus.credited => (
        scheme.tertiaryContainer,
        scheme.onTertiaryContainer,
      ),
      DepositStatus.forfeited => (
        scheme.errorContainer,
        scheme.onErrorContainer,
      ),
      _ => (scheme.surfaceContainerHighest, scheme.onSurfaceVariant),
    };
    return Chip(
      key: ValueKey('deposit-status-${status.api}'),
      avatar: Icon(Icons.payments_outlined, size: 16, color: fg),
      label: Text(depositStatusLabel(AppLocalizations.of(context), status)),
      labelStyle: TextStyle(color: fg),
      backgroundColor: bg,
      side: BorderSide.none,
      visualDensity: VisualDensity.compact,
    );
  }
}
