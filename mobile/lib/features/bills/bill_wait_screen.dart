import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import 'bill_labels.dart';
import 'bill_pay_sheet.dart';
import 'bills_providers.dart';
import 'bills_repository.dart';
import 'models.dart';

/// One bill purchase (`/services/bills/:id`), polled until it is delivered, failed or refunded.
class BillWaitScreen extends ConsumerStatefulWidget {
  const BillWaitScreen({super.key, required this.purchaseId});

  final int purchaseId;

  @override
  ConsumerState<BillWaitScreen> createState() => _BillWaitScreenState();
}

class _BillWaitScreenState extends ConsumerState<BillWaitScreen> {
  bool _busy = false;

  void _snack(String text) =>
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));

  Future<void> _payAgain(BillPurchase purchase) async {
    final t = AppLocalizations.of(context);
    final choice = await showBillPaySheet(
      context,
      totalTsh: purchase.totalTsh,
      phone: ref.read(authProvider).value?.phone ?? '',
    );
    if (choice == null || !mounted) return;
    setState(() => _busy = true);
    try {
      await ref.read(billsRepositoryProvider).pay(purchase.id, choice.wallet, choice.phone);
      ref.invalidate(billPurchasePollProvider(purchase.id));
    } catch (e) {
      if (mounted) _snack(billErrorText(t, e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save(BillPurchase purchase) async {
    final t = AppLocalizations.of(context);
    final nickname = await showDialog<String>(context: context, builder: (_) => const _NicknameDialog());
    if (nickname == null || nickname.trim().isEmpty || !mounted) return;
    setState(() => _busy = true);
    try {
      await ref.read(billsRepositoryProvider).saveAccount(purchase.kind, purchase.number, nickname.trim());
      ref.invalidate(savedAccountsProvider);
      if (mounted) _snack(t.billNumberSaved);
    } catch (e) {
      if (mounted) _snack(billErrorText(t, e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final status = ref.watch(billPurchasePollProvider(widget.purchaseId));
    // Keeps the session loaded so the pay sheet can pre-fill the tenant's own number.
    ref.watch(authProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.billWaitTitle)),
      body: status.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => _Message(
          icon: Icons.error_outline,
          title: billErrorText(t, error),
          action: FilledButton(
            onPressed: () => ref.invalidate(billPurchasePollProvider(widget.purchaseId)),
            child: Text(t.retry),
          ),
        ),
        data: (p) => switch (p.status) {
          BillStatus.awaitingPayment => _Message(
            key: const ValueKey('bill-wait-wallet'),
            icon: Icons.phone_android_outlined,
            title: t.billWaitTitle,
            body: t.billWaitApprove(formatTsh(p.totalTsh)),
            progress: true,
          ),
          BillStatus.processing => _Message(
            key: const ValueKey('bill-wait-processing'),
            icon: Icons.hourglass_top_outlined,
            title: t.statusProcessing,
            body: t.billProcessingBody,
            progress: true,
          ),
          BillStatus.paymentFailed => _Message(
            key: const ValueKey('bill-payment-failed'),
            icon: Icons.money_off_outlined,
            title: t.paymentFailedTitle,
            body: t.billPaymentFailedBody,
            action: FilledButton(
              key: const ValueKey('bill-pay-again'),
              onPressed: _busy ? null : () => _payAgain(p),
              child: Text(t.retry),
            ),
          ),
          BillStatus.refundInProgress => _Message(
            key: const ValueKey('bill-refund-in-progress'),
            icon: Icons.replay_outlined,
            title: t.statusRefundInProgress,
            body: t.billRefundInProgressBody(formatTsh(p.totalTsh)),
          ),
          BillStatus.refunded => _Message(
            key: const ValueKey('bill-refunded'),
            icon: Icons.check_circle_outline,
            title: t.statusRefunded,
            body: t.billRefundedBody(formatTsh(p.totalTsh)),
          ),
          BillStatus.delivered => _Delivered(
            purchase: p,
            busy: _busy,
            onSave: () => _save(p),
          ),
        },
      ),
    );
  }
}

class _Delivered extends ConsumerWidget {
  const _Delivered({required this.purchase, required this.busy, required this.onSave});

  final BillPurchase purchase;
  final bool busy;
  final VoidCallback onSave;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final saved = ref.watch(savedAccountsProvider).value;
    final alreadySaved =
        saved?.any((a) => a.kind == purchase.kind && a.number == purchase.number) ?? true;
    final luku = purchase.kind == BillKind.luku;
    return ListView(
      key: const ValueKey('bill-delivered'),
      padding: const EdgeInsets.all(16),
      children: [
        Icon(Icons.check_circle_outline, size: 56, color: theme.colorScheme.primary),
        const SizedBox(height: 8),
        Text(
          luku ? t.billTokenTitle : t.billDawasaPaid,
          textAlign: TextAlign.center,
          style: theme.textTheme.titleMedium,
        ),
        const SizedBox(height: 16),
        if (luku && purchase.token.isNotEmpty)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                children: [
                  SelectableText(
                    groupToken(purchase.token),
                    key: const ValueKey('bill-token'),
                    textAlign: TextAlign.center,
                    style: theme.textTheme.headlineSmall?.copyWith(
                      fontFamily: 'monospace',
                      fontWeight: FontWeight.w600,
                      letterSpacing: 1.5,
                    ),
                  ),
                  if (purchase.units.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(t.billUnits(purchase.units), key: const ValueKey('bill-units')),
                  ],
                  const SizedBox(height: 8),
                  TextButton.icon(
                    key: const ValueKey('bill-copy-token'),
                    icon: const Icon(Icons.copy_outlined),
                    label: Text(t.billCopyToken),
                    onPressed: () async {
                      await Clipboard.setData(ClipboardData(text: purchase.token));
                      if (context.mounted) {
                        ScaffoldMessenger.of(context)
                            .showSnackBar(SnackBar(content: Text(t.billTokenCopied)));
                      }
                    },
                  ),
                ],
              ),
            ),
          ),
        if (purchase.receipt.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              t.billReceipt(purchase.receipt),
              key: const ValueKey('bill-receipt'),
              textAlign: TextAlign.center,
            ),
          ),
        const SizedBox(height: 8),
        Text(
          '${billKindLabel(t, purchase.kind)} ${purchase.number} · ${formatTsh(purchase.amountTsh)}',
          textAlign: TextAlign.center,
          style: theme.textTheme.bodySmall,
        ),
        const SizedBox(height: 24),
        if (!alreadySaved)
          OutlinedButton.icon(
            key: const ValueKey('bill-save-number'),
            icon: const Icon(Icons.bookmark_add_outlined),
            label: Text(t.billSaveNumber),
            onPressed: busy ? null : onSave,
          ),
        const SizedBox(height: 8),
        FilledButton(
          key: const ValueKey('bill-pay-another'),
          onPressed: () => context.canPop() ? context.pop() : context.go('/services/bills'),
          child: Text(t.billPayAnother),
        ),
      ],
    );
  }
}

class _NicknameDialog extends StatefulWidget {
  const _NicknameDialog();

  @override
  State<_NicknameDialog> createState() => _NicknameDialogState();
}

class _NicknameDialogState extends State<_NicknameDialog> {
  final _name = TextEditingController();

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(t.billSaveNumber),
      content: TextField(
        key: const ValueKey('bill-nickname'),
        controller: _name,
        autofocus: true,
        maxLength: 40,
        decoration: InputDecoration(labelText: t.billNickname),
        onSubmitted: (v) => Navigator.of(context).pop(v),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(t.cancel)),
        FilledButton(
          key: const ValueKey('bill-nickname-save'),
          onPressed: () => Navigator.of(context).pop(_name.text),
          child: Text(t.billSave),
        ),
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
            if (body != null) ...[const SizedBox(height: 8), Text(body!, textAlign: TextAlign.center)],
            if (progress) ...[const SizedBox(height: 20), const LinearProgressIndicator()],
            if (action != null) ...[const SizedBox(height: 16), action!],
          ],
        ),
      ),
    );
  }
}
