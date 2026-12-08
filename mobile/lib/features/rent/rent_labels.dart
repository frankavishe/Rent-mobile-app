import 'package:flutter/material.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import '../deals/labels.dart';
import 'models.dart';

String rentErrorText(AppLocalizations t, Object error) {
  if (error is ApiException) {
    switch (error.code) {
      case 'not_oldest':
        return t.errorNotOldest;
      case 'too_early':
        return t.errorTooEarly;
      case 'management_paused':
        return t.errorRentPaused;
      case 'not_payable':
        return t.errorNotPayable;
      case 'payment_pending':
        return t.errorPaymentPending;
    }
  }
  return dealErrorText(t, error);
}

String tenancyStatusLabel(AppLocalizations t, TenancyStatus status) => switch (status) {
  TenancyStatus.active => t.rentStatusActive,
  TenancyStatus.paused => t.rentStatusPaused,
  TenancyStatus.ended => t.rentStatusEnded,
};

class TenancyStatusChip extends StatelessWidget {
  const TenancyStatusChip({super.key, required this.status});

  final TenancyStatus status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (bg, fg) = switch (status) {
      TenancyStatus.active => (scheme.primaryContainer, scheme.onPrimaryContainer),
      TenancyStatus.paused => (scheme.tertiaryContainer, scheme.onTertiaryContainer),
      TenancyStatus.ended => (scheme.surfaceContainerHighest, scheme.onSurfaceVariant),
    };
    return Chip(
      key: ValueKey('rent-status-${status.api}'),
      label: Text(tenancyStatusLabel(AppLocalizations.of(context), status)),
      backgroundColor: bg,
      labelStyle: TextStyle(color: fg),
      visualDensity: VisualDensity.compact,
      side: BorderSide.none,
    );
  }
}
