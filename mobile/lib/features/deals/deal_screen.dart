import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import '../viewings/labels.dart';
import 'deal_pay_sheet.dart';
import 'deals_providers.dart';
import 'labels.dart';
import 'lease_view.dart';
import 'models.dart';
import 'sign_sheet.dart';

/// One deal (`/deal/:id`), shown by status: waiting for the offer, the offer to sign, paying,
/// waiting for the landlord, done, or expired/cancelled with the refund.
class DealScreen extends ConsumerWidget {
  const DealScreen({super.key, required this.dealId});

  final int dealId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final deal = ref.watch(dealProvider(dealId));
    // Loads the user so the pay sheet can pre-fill their phone.
    ref.watch(authProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.dealTitle)),
      body: deal.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Padding(
            padding: const EdgeInsets.all(32),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  dealErrorText(t, error),
                  key: const ValueKey('deal-error'),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: () => ref.invalidate(dealProvider(dealId)),
                  child: Text(t.retry),
                ),
              ],
            ),
          ),
        ),
        data: (d) => RefreshIndicator(
          onRefresh: () => ref.refresh(dealProvider(dealId).future),
          child: _DealBody(deal: d),
        ),
      ),
    );
  }
}

class _DealBody extends ConsumerWidget {
  const _DealBody({required this.deal});

  final Deal deal;

  Future<void> _sign(BuildContext context, LeaseInfo lease) async {
    await openLease<void>(
      context,
      lease,
      onSign: (leaseContext) async {
        final signed = await showSignSheet(leaseContext, dealId: deal.id);
        if (signed == true && leaseContext.mounted) {
          Navigator.of(leaseContext).pop();
        }
      },
    );
  }

  Future<void> _pay(BuildContext context, WidgetRef ref) async {
    final t = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final phone = ref.read(authProvider).value?.phone ?? '';
    final choice = await showDealPaySheet(
      context,
      totalTsh: deal.totalTsh ?? 0,
      phone: phone,
    );
    if (choice == null || !context.mounted) return;
    try {
      await ref.read(dealActionsProvider).pay(deal.id, choice.method, choice.phone);
      if (context.mounted) context.push('/deal/${deal.id}/pay');
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(dealErrorText(t, e))));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final muted = theme.textTheme.bodyMedium?.copyWith(
      color: theme.colorScheme.onSurfaceVariant,
    );
    final listing = deal.listing;
    final lease = deal.lease;
    final payment = deal.payment;
    final refund = deal.refund;
    final paymentExtra = ref.watch(dealPaymentExtraProvider);

    final children = <Widget>[
      Row(
        children: [
          Expanded(child: Text(listing.title, style: theme.textTheme.titleLarge)),
          DealStatusChip(status: deal.status),
        ],
      ),
      if (listing.neighborhood.isNotEmpty) Text(listing.neighborhood, style: muted),
      Text(t.dealReference(deal.reference), style: muted),
      const SizedBox(height: 16),
    ];

    switch (deal.status) {
      case DealStatus.requested:
        children.addAll([
          _Section(
            key: const ValueKey('deal-requested'),
            icon: Icons.hourglass_top_outlined,
            title: t.dealRequestedTitle,
            body: t.dealRequestedBody,
          ),
        ]);
      case DealStatus.offered:
        children.addAll([
          _Summary(deal: deal),
          if (deal.offerExpiresAt != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                t.dealOfferExpires(formatViewingWhen(deal.offerExpiresAt!, locale)),
                key: const ValueKey('deal-offer-expires'),
                style: muted,
              ),
            ),
          const SizedBox(height: 16),
          FilledButton.icon(
            key: const ValueKey('deal-sign'),
            style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
            onPressed: lease == null ? null : () => _sign(context, lease),
            icon: const Icon(Icons.draw_outlined),
            label: Text(t.dealReadAndSign),
          ),
          if (paymentExtra != null) ...[const SizedBox(height: 16), paymentExtra(deal)],
        ]);
      case DealStatus.tenantSigned:
        children.addAll([
          _Summary(deal: deal),
          const SizedBox(height: 12),
          Text(t.dealSignedByYou, key: const ValueKey('deal-signed-by-you')),
          if (deal.offerExpiresAt != null)
            Text(
              t.dealOfferExpires(formatViewingWhen(deal.offerExpiresAt!, locale)),
              style: muted,
            ),
          if (payment != null && payment.isPending && payment.isLender) ...[
            const SizedBox(height: 8),
            Text(
              t.dealLenderPaymentPending,
              key: const ValueKey('deal-lender-pending'),
              style: muted,
            ),
          ],
          if (payment != null && payment.isPending && !payment.isLender) ...[
            const SizedBox(height: 8),
            Text(t.dealPaymentPending, style: muted),
            TextButton(
              key: const ValueKey('deal-payment-continue'),
              onPressed: () => context.push('/deal/${deal.id}/pay'),
              child: Text(t.dealPaymentContinue),
            ),
          ],
          const SizedBox(height: 16),
          FilledButton.icon(
            key: const ValueKey('deal-pay'),
            style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
            onPressed: () => _pay(context, ref),
            icon: const Icon(Icons.payments_outlined),
            label: Text(t.dealPay(formatTsh(deal.totalTsh ?? 0))),
          ),
          if (paymentExtra != null) ...[const SizedBox(height: 16), paymentExtra(deal)],
        ]);
      case DealStatus.paid:
        children.addAll([
          _Section(
            key: const ValueKey('deal-paid'),
            icon: Icons.edit_note_outlined,
            title: t.dealPaidTitle,
            body: deal.landlordSignBy == null
                ? null
                : deal.fundedByLender
                ? t.dealPaidBodyLender(formatViewingWhen(deal.landlordSignBy!, locale), deal.lenderName)
                : t.dealPaidBody(formatViewingWhen(deal.landlordSignBy!, locale)),
          ),
          if (deal.fundedByLender) ...[
            const SizedBox(height: 12),
            _PaidByLender(deal: deal),
          ],
          const SizedBox(height: 12),
          _Summary(deal: deal),
        ]);
      case DealStatus.signed:
      case DealStatus.closed:
        children.addAll([
          _Section(
            key: const ValueKey('deal-closed'),
            icon: Icons.celebration_outlined,
            title: t.dealClosedTitle,
            body: deal.moveInDate == null
                ? null
                : t.dealMoveIn(formatDealDate(deal.moveInDate!, locale)),
          ),
          const SizedBox(height: 12),
          Text(
            t.dealAmountPaid(formatTsh(payment?.amountTsh ?? deal.totalTsh ?? 0)),
            key: const ValueKey('deal-amount-paid'),
            style: theme.textTheme.titleMedium,
          ),
          if (deal.fundedByLender) ...[
            const SizedBox(height: 8),
            _PaidByLender(deal: deal),
          ],
          const SizedBox(height: 12),
          _Summary(deal: deal),
          if (lease != null) ...[
            const SizedBox(height: 16),
            OutlinedButton.icon(
              key: const ValueKey('deal-open-lease'),
              onPressed: () => openLease<void>(context, lease),
              icon: const Icon(Icons.description_outlined),
              label: Text(t.dealOpenLease),
            ),
          ],
        ]);
      case DealStatus.expired:
      case DealStatus.cancelled:
        children.addAll([
          _Section(
            key: const ValueKey('deal-over'),
            icon: Icons.block_outlined,
            title: deal.status == DealStatus.expired
                ? t.dealExpiredTitle
                : t.dealCancelledTitle,
            body: deal.cancelReason,
          ),
          if (refund != null)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Text(
                refund.isDone
                    ? t.dealRefunded(formatTsh(refund.amountTsh))
                    : t.dealRefundInProgress(formatTsh(refund.amountTsh)),
                key: const ValueKey('deal-refund'),
                style: theme.textTheme.titleMedium,
              ),
            ),
        ]);
    }
    return ListView(padding: const EdgeInsets.all(16), children: children);
  }
}

/// The money rows of an offer: rent × months, commission, credit (negative) and the total.
class _Summary extends StatelessWidget {
  const _Summary({required this.deal});

  final Deal deal;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    Widget row(String label, String value, {Key? key, bool bold = false}) => Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        children: [
          Expanded(
            child: Text(label, style: bold ? theme.textTheme.titleMedium : null),
          ),
          Text(value, key: key, style: bold ? theme.textTheme.titleMedium : null),
        ],
      ),
    );
    final credit = deal.creditTsh ?? 0;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (deal.rentTsh != null)
              row(t.dealMonthlyRent, formatTsh(deal.rentTsh!), key: const ValueKey('deal-rent')),
            if (deal.rentTotalTsh != null)
              row(
                t.dealRentTotal('${deal.advanceMonths}'),
                formatTsh(deal.rentTotalTsh!),
                key: const ValueKey('deal-rent-total'),
              ),
            if (deal.commissionTsh != null)
              row(t.dealCommission, formatTsh(deal.commissionTsh!), key: const ValueKey('deal-commission')),
            if (credit > 0)
              row(t.dealCredit, '− ${formatTsh(credit)}', key: const ValueKey('deal-credit')),
            const Divider(),
            row(
              t.dealTotal,
              formatTsh(deal.totalTsh ?? 0),
              key: const ValueKey('deal-total'),
              bold: true,
            ),
            if (deal.moveInDate != null) ...[
              const SizedBox(height: 8),
              Text(
                t.dealMoveIn(formatDealDate(deal.moveInDate!, locale)),
                style: theme.textTheme.bodySmall,
              ),
            ],
          ],
        ),
      ),
    );
  }
}

/// "Paid by `lender`" on a lender-funded deal (Phase 7, from `funded_by`).
class _PaidByLender extends StatelessWidget {
  const _PaidByLender({required this.deal});

  final Deal deal;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Row(
      children: [
        Icon(Icons.account_balance_outlined, color: Theme.of(context).colorScheme.primary),
        const SizedBox(width: 8),
        Expanded(
          child: Text(t.dealPaidByLender(deal.lenderName), key: const ValueKey('deal-paid-by-lender')),
        ),
      ],
    );
  }
}

class _Section extends StatelessWidget {
  const _Section({super.key, required this.icon, required this.title, this.body});

  final IconData icon;
  final String title;
  final String? body;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: ListTile(
        leading: Icon(icon, color: theme.colorScheme.primary),
        title: Text(title, style: theme.textTheme.titleMedium),
        subtitle: body == null ? null : Text(body!),
      ),
    );
  }
}
