import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'deals_providers.dart';
import 'labels.dart';
import 'models.dart';

/// Waits for a deal payment (`/deal/:id/pay`): the wallet prompt, or the bank details to
/// transfer to. Opens the deal once it is paid; offers "Try again" if the payment failed.
class DealPaymentWaitScreen extends ConsumerStatefulWidget {
  const DealPaymentWaitScreen({super.key, required this.dealId});

  final int dealId;

  @override
  ConsumerState<DealPaymentWaitScreen> createState() => _DealPaymentWaitScreenState();
}

class _DealPaymentWaitScreenState extends ConsumerState<DealPaymentWaitScreen> {
  bool _left = false;

  void _openDeal() {
    if (_left) return;
    _left = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.pushReplacement('/deal/${widget.dealId}');
    });
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final status = ref.watch(dealPollProvider(widget.dealId));
    return Scaffold(
      appBar: AppBar(title: Text(t.dealWaitTitle)),
      body: status.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => _Message(
          icon: Icons.error_outline,
          title: dealErrorText(t, error),
          action: FilledButton(
            onPressed: () => ref.invalidate(dealPollProvider(widget.dealId)),
            child: Text(t.retry),
          ),
        ),
        data: (deal) {
          final payment = deal.payment;
          if (payment != null &&
              payment.isPending &&
              deal.status == DealStatus.tenantSigned) {
            return payment.bank != null
                ? _BankDetails(deal: deal, bank: payment.bank!)
                : _Message(
                    key: const ValueKey('deal-wait-wallet'),
                    icon: Icons.phone_android_outlined,
                    title: t.dealWaitTitle,
                    body: t.dealWaitWalletBody(formatTsh(payment.amountTsh)),
                    progress: true,
                  );
          }
          if (payment != null &&
              payment.isFailed &&
              deal.status == DealStatus.tenantSigned) {
            return _Message(
              key: const ValueKey('deal-payment-failed'),
              icon: Icons.money_off_outlined,
              title: t.paymentFailedTitle,
              body: t.dealPaymentFailed,
              action: FilledButton(
                key: const ValueKey('deal-payment-retry'),
                onPressed: () => context.pop(),
                child: Text(t.retry),
              ),
            );
          }
          _openDeal();
          return const Center(child: CircularProgressIndicator());
        },
      ),
    );
  }
}

class _BankDetails extends StatelessWidget {
  const _BankDetails({required this.deal, required this.bank});

  final Deal deal;
  final BankInstructions bank;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final amount = formatTsh(deal.payment?.amountTsh ?? deal.totalTsh ?? 0);
    Widget row(String key, String label, String value) => ListTile(
      key: ValueKey('deal-bank-$key'),
      contentPadding: EdgeInsets.zero,
      title: Text(label, style: theme.textTheme.bodySmall),
      subtitle: Text(value, style: theme.textTheme.titleMedium),
      trailing: IconButton(
        tooltip: t.dealCopied,
        icon: const Icon(Icons.copy_outlined),
        onPressed: () async {
          await Clipboard.setData(ClipboardData(text: value));
          if (context.mounted) {
            ScaffoldMessenger.of(context)
                .showSnackBar(SnackBar(content: Text(t.dealCopied)));
          }
        },
      ),
    );
    return ListView(
      key: const ValueKey('deal-wait-bank'),
      padding: const EdgeInsets.all(16),
      children: [
        Text(t.dealWaitBankBody(amount), style: theme.textTheme.bodyLarge),
        const SizedBox(height: 12),
        row('name', t.dealBankName, bank.bankName),
        row('account-name', t.dealBankAccountName, bank.accountName),
        row('account-number', t.dealBankAccountNumber, bank.accountNumber),
        row('reference', t.dealBankReference, bank.reference),
        const SizedBox(height: 16),
        const LinearProgressIndicator(),
      ],
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({
    super.key,
    required this.icon,
    required this.title,
    this.body,
    this.action,
    this.progress = false,
  });

  final IconData icon;
  final String title;
  final String? body;
  final Widget? action;
  final bool progress;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 56, color: theme.colorScheme.primary),
            const SizedBox(height: 12),
            Text(title, textAlign: TextAlign.center, style: theme.textTheme.titleMedium),
            if (body != null) ...[
              const SizedBox(height: 8),
              Text(body!, textAlign: TextAlign.center),
            ],
            if (progress) ...[
              const SizedBox(height: 20),
              const LinearProgressIndicator(),
            ],
            if (action != null) ...[const SizedBox(height: 16), action!],
          ],
        ),
      ),
    );
  }
}
