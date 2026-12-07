import 'package:flutter/material.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';

String dealStatusLabel(AppLocalizations t, DealStatus status) => switch (status) {
  DealStatus.requested => t.dealStatusRequested,
  DealStatus.offered => t.dealStatusOffered,
  DealStatus.tenantSigned => t.dealStatusTenantSigned,
  DealStatus.paid => t.dealStatusPaid,
  DealStatus.signed => t.dealStatusSigned,
  DealStatus.closed => t.dealStatusClosed,
  DealStatus.expired => t.dealStatusExpired,
  DealStatus.cancelled => t.dealStatusCancelled,
};

/// A `yyyy-mm-dd` date as "Mon, Dec 21" (no time-zone shift).
String formatDealDate(String date, String locale) {
  final parts = date.split('-').map(int.parse).toList();
  return formatSlotDay(DateTime.utc(parts[0], parts[1], parts[2], 9), locale);
}

/// User-facing text for a deal error (contracts/api.md codes).
String dealErrorText(AppLocalizations t, Object error) {
  if (error is! ApiException) return t.loadError;
  return switch (error.code) {
    'network' => t.offline,
    'not_attended' => t.errorNotAttended,
    'deal_exists' => t.errorDealExists,
    'offer_expired' => t.errorOfferExpired,
    'invalid_state' || 'action_refused' => t.errorDealState,
    'not_signed' => t.errorNotSigned,
    'payment_in_progress' => t.errorPaymentInProgress,
    'payment_unavailable' => t.errorPaymentUnavailable,
    'invalid_phone' || 'invalid_provider' => t.errorInvalidPhone,
    'invalid_nida' => t.errorInvalidNida,
    'nida_not_found' => t.errorNidaNotFound,
    'nida_name_mismatch' => t.errorNidaMismatch,
    'identity_unavailable' => t.errorIdentityUnavailable,
    'name_required' => t.errorNameRequired,
    'not_verified' => t.errorNotVerified,
    'invalid_code' => t.invalidCode,
    'code_expired' => t.codeExpired,
    'too_many_attempts' => t.tooManyAttempts,
    'otp_rate_limited' => t.rateLimited,
    _ => error.isNotFound ? t.dealNotFound : t.loadError,
  };
}

/// A small chip with the deal status.
class DealStatusChip extends StatelessWidget {
  const DealStatusChip({super.key, required this.status});

  final DealStatus status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (bg, fg) = switch (status) {
      DealStatus.signed || DealStatus.closed => (
        scheme.tertiaryContainer,
        scheme.onTertiaryContainer,
      ),
      DealStatus.offered || DealStatus.tenantSigned || DealStatus.paid => (
        scheme.primaryContainer,
        scheme.onPrimaryContainer,
      ),
      DealStatus.expired || DealStatus.cancelled => (
        scheme.errorContainer,
        scheme.onErrorContainer,
      ),
      _ => (scheme.surfaceContainerHighest, scheme.onSurfaceVariant),
    };
    return Chip(
      key: ValueKey('deal-status-${status.api}'),
      label: Text(dealStatusLabel(AppLocalizations.of(context), status)),
      labelStyle: TextStyle(color: fg),
      backgroundColor: bg,
      side: BorderSide.none,
      visualDensity: VisualDensity.compact,
    );
  }
}
