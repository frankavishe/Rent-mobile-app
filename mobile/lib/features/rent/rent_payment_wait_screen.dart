import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../deals/bank_instructions.dart';
import 'rent_labels.dart';
import 'rent_providers.dart';

/// Waits for a rent payment (`/rent/pay/:paymentId`): the wallet prompt or the bank details.
/// Paid → back to My home with a snackbar; failed or refunded → a message with "Try again".
class RentPaymentWaitScreen extends ConsumerStatefulWidget {
  const RentPaymentWaitScreen({super.key, required this.paymentId});

  final int paymentId;

  @override
  ConsumerState<RentPaymentWaitScreen> createState() => _RentPaymentWaitScreenState();
}

class _RentPaymentWaitScreenState extends ConsumerState<RentPaymentWaitScreen> {
  bool _left = false;

  void _done() {
    if (_left) return;
    _left = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final t = AppLocalizations.of(context);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.rentPaidSnack)));
      if (context.canPop()) {
        context.pop();
      } else {
        context.go('/my-home');
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final status = ref.watch(rentPaymentPollProvider(widget.paymentId));
    return Scaffold(
      appBar: AppBar(title: Text(t.rentWaitTitle)),
      body: status.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => _Message(
          icon: Icons.error_outline,
          title: rentErrorText(t, error),
          action: FilledButton(
            onPressed: () => ref.invalidate(rentPaymentPollProvider(widget.paymentId)),
            child: Text(t.retry),
          ),
        ),
        data: (payment) {
          if (payment.isPaid) {
            _done();
            return _Message(
              key: const ValueKey('rent-paid'),
              icon: Icons.check_circle_outline,
              title: t.rentPaidTitle,
            );
          }
          if (payment.isFailed) {
            return _Message(
              key: const ValueKey('rent-payment-failed'),
              icon: Icons.money_off_outlined,
              title: t.paymentFailedTitle,
              body: t.rentPaymentFailed,
              action: FilledButton(
                key: const ValueKey('rent-payment-retry'),
                onPressed: () => context.canPop() ? context.pop() : context.go('/my-home'),
                child: Text(t.retry),
              ),
            );
          }
          if (payment.bank != null) {
            return ListView(
              key: const ValueKey('rent-wait-bank'),
              padding: const EdgeInsets.all(16),
              children: [
                BankInstructionsCard(
                  bank: payment.bank!,
                  intro: t.dealWaitBankBody(formatTsh(payment.amountTsh)),
                  keyPrefix: 'rent-bank',
                ),
                const SizedBox(height: 16),
                const LinearProgressIndicator(),
              ],
            );
          }
          return _Message(
            key: const ValueKey('rent-wait-wallet'),
            icon: Icons.phone_android_outlined,
            title: t.rentWaitTitle,
            body: t.dealWaitWalletBody(formatTsh(payment.amountTsh)),
            progress: true,
          );
        },
      ),
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({super.key, required this.icon, required this.title, this.body, this.action, this.progress = false});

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
            if (body != null) ...[const SizedBox(height: 8), Text(body!, textAlign: TextAlign.center)],
            if (progress) ...[const SizedBox(height: 20), const LinearProgressIndicator()],
            if (action != null) ...[const SizedBox(height: 16), action!],
          ],
        ),
      ),
    );
  }
}
