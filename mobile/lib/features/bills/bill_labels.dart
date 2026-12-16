import 'package:flutter/material.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';

String billErrorText(AppLocalizations t, Object error) {
  if (error is! ApiException) return t.loadError;
  return switch (error.code) {
    'network' => t.offline,
    'invalid_number' || 'invalid_kind' => t.errorInvalidNumber,
    'account_not_found' => t.errorAccountNotFound,
    'provider_unavailable' => t.errorProviderUnavailable,
    'amount_out_of_range' => t.errorAmountOutOfRange,
    'nothing_to_pay' => t.errorNothingToPay,
    'invalid_phone' || 'invalid_provider' => t.errorInvalidPhone,
    'payment_unavailable' => t.errorPaymentUnavailable,
    'payment_pending' => t.errorBillPaymentPending,
    'not_payable' => t.errorBillNotPayable,
    'limit_reached' => t.errorLimitReached,
    'duplicate' => t.errorDuplicateAccount,
    _ => t.loadError,
  };
}

String billKindLabel(AppLocalizations t, BillKind kind) => switch (kind) {
  BillKind.luku => t.billKindLuku,
  BillKind.dawasa => t.billKindDawasa,
};

String billStatusLabel(AppLocalizations t, BillStatus status) => switch (status) {
  BillStatus.awaitingPayment => t.statusAwaitingPayment,
  BillStatus.paymentFailed => t.statusPaymentFailed,
  BillStatus.processing => t.statusProcessing,
  BillStatus.delivered => t.statusDelivered,
  BillStatus.refundInProgress => t.statusRefundInProgress,
  BillStatus.refunded => t.statusRefunded,
};

class BillStatusChip extends StatelessWidget {
  const BillStatusChip({super.key, required this.status});

  final BillStatus status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (bg, fg) = switch (status) {
      BillStatus.delivered => (scheme.tertiaryContainer, scheme.onTertiaryContainer),
      BillStatus.awaitingPayment || BillStatus.processing => (
        scheme.primaryContainer,
        scheme.onPrimaryContainer,
      ),
      BillStatus.paymentFailed || BillStatus.refundInProgress => (
        scheme.errorContainer,
        scheme.onErrorContainer,
      ),
      BillStatus.refunded => (scheme.surfaceContainerHighest, scheme.onSurfaceVariant),
    };
    return Chip(
      key: ValueKey('bill-status-${status.api}'),
      label: Text(billStatusLabel(AppLocalizations.of(context), status)),
      labelStyle: TextStyle(color: fg),
      backgroundColor: bg,
      side: BorderSide.none,
      visualDensity: VisualDensity.compact,
    );
  }
}
