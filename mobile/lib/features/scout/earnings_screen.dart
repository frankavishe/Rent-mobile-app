import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../listings/labels.dart';
import 'models.dart';
import 'scout_providers.dart';

/// The scout's payout ledger: totals, then one line per approved listing (US5).
class EarningsScreen extends ConsumerWidget {
  const EarningsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final earnings = ref.watch(earningsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.earningsTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(earningsProvider.future),
        child: earnings.when(
          data: (state) => NotificationListener<ScrollNotification>(
            onNotification: (n) {
              if (n.metrics.extentAfter < 400) ref.read(earningsProvider.notifier).loadMore();
              return false;
            },
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.symmetric(vertical: 8),
              children: [
                _Totals(pending: state.pendingTotalTsh, paid: state.paidTotalTsh),
                if (state.items.isEmpty)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(32, 48, 32, 0),
                    child: Column(
                      children: [
                        Icon(Icons.payments_outlined, size: 56, color: Theme.of(context).colorScheme.outline),
                        const SizedBox(height: 12),
                        Text(
                          t.earningsEmpty,
                          key: const ValueKey('earnings-empty'),
                          textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                      ],
                    ),
                  ),
                for (final entry in state.items) _EntryTile(entry: entry),
                if (state.hasNext)
                  const Padding(
                    padding: EdgeInsets.all(16),
                    child: Center(child: CircularProgressIndicator()),
                  ),
              ],
            ),
          ),
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (error, _) => ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            children: [
              const SizedBox(height: 120),
              Icon(Icons.wifi_off, size: 56, color: Theme.of(context).colorScheme.outline),
              const SizedBox(height: 12),
              Text(
                error is ApiException && error.isNetwork ? t.offline : t.loadError,
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 12),
              Center(
                child: FilledButton(onPressed: () => ref.invalidate(earningsProvider), child: Text(t.retry)),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Totals extends StatelessWidget {
  const _Totals({required this.pending, required this.paid});

  final int pending;
  final int paid;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
      child: Row(
        children: [
          Expanded(child: _TotalCard(key: const ValueKey('earnings-pending'), label: t.earningsPendingTotal, amount: pending)),
          const SizedBox(width: 8),
          Expanded(child: _TotalCard(key: const ValueKey('earnings-paid'), label: t.earningsPaidTotal, amount: paid)),
        ],
      ),
    );
  }
}

class _TotalCard extends StatelessWidget {
  const _TotalCard({super.key, required this.label, required this.amount});

  final String label;
  final int amount;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label, style: theme.textTheme.labelLarge),
            const SizedBox(height: 4),
            Text(formatTsh(amount), style: theme.textTheme.titleLarge),
          ],
        ),
      ),
    );
  }
}

class _EntryTile extends StatelessWidget {
  const _EntryTile({required this.entry});

  final EarningsEntry entry;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final paid = entry.status == PayoutStatus.paid;
    final date = paid ? entry.paidAt : entry.createdAt;
    return Card(
      key: ValueKey('earning-${entry.id}'),
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      child: ListTile(
        title: Text(entry.listingTitle),
        subtitle: date == null
            ? null
            : Text(paid ? t.earningsPaidOn(formatDate(date, locale)) : t.earningsApprovedOn(formatDate(date, locale))),
        trailing: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Text(formatTsh(entry.amountTsh), style: theme.textTheme.titleMedium),
            Text(
              paid ? t.payoutStatusPaid : t.payoutStatusPending,
              style: theme.textTheme.bodySmall?.copyWith(
                color: paid ? theme.colorScheme.primary : theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
