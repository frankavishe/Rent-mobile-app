import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../viewings/labels.dart';
import '../viewings/wallets.dart';
import 'deposits_providers.dart';
import 'models.dart';

/// Every deposit the tenant has paid, with its outcome and the rent-credit total (`/deposits`).
class DepositsScreen extends ConsumerWidget {
  const DepositsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final deposits = ref.watch(depositsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.depositsTitle)),
      body: deposits.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(viewingErrorText(t, error)),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: () => ref.invalidate(depositsProvider),
                child: Text(t.retry),
              ),
            ],
          ),
        ),
        data: (state) => RefreshIndicator(
          onRefresh: () => ref.refresh(depositsProvider.future),
          child: NotificationListener<ScrollNotification>(
            onNotification: (n) {
              if (n.metrics.extentAfter < 300) {
                ref.read(depositsProvider.notifier).loadMore();
              }
              return false;
            },
            child: ListView(
              key: const ValueKey('deposits-list'),
              padding: const EdgeInsets.all(16),
              children: [
                Card(
                  child: ListTile(
                    key: const ValueKey('deposits-credit-total'),
                    leading: const Icon(Icons.savings_outlined),
                    title: Text(
                      t.depositsCreditTotal(formatTsh(state.creditTotalTsh)),
                    ),
                  ),
                ),
                const SizedBox(height: 8),
                if (state.items.isEmpty)
                  Padding(
                    padding: const EdgeInsets.all(24),
                    child: Text(t.depositsEmpty, textAlign: TextAlign.center),
                  ),
                for (final d in state.items) _DepositTile(deposit: d),
                if (state.loadingMore)
                  const Padding(
                    padding: EdgeInsets.all(16),
                    child: Center(child: CircularProgressIndicator()),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _DepositTile extends StatelessWidget {
  const _DepositTile({required this.deposit});

  final Deposit deposit;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final wallet = deposit.provider == null
        ? ''
        : walletLabel(t, deposit.provider!);
    return Card(
      child: InkWell(
        onTap: () => context.push('/viewing/${deposit.viewingId}'),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      formatTsh(deposit.amountTsh),
                      style: theme.textTheme.titleMedium,
                    ),
                  ),
                  DepositStatusChip(status: deposit.status),
                ],
              ),
              Text(deposit.listingTitle),
              Text(
                [
                  formatViewingWhen(deposit.viewingStartsAt, locale),
                  if (deposit.neighborhood.isNotEmpty) deposit.neighborhood,
                ].join(' · '),
                style: theme.textTheme.bodySmall,
              ),
              Text(
                t.depositPaidFrom(wallet, deposit.payerPhoneMasked),
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
