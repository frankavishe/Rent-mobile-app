import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'bill_labels.dart';
import 'bills_providers.dart';
import 'models.dart';

/// The tenant's bill payments, newest first (`/services/bills/history`).
class BillHistoryScreen extends ConsumerWidget {
  const BillHistoryScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final purchases = ref.watch(billPurchasesProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.servicesBillHistory)),
      body: purchases.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(billErrorText(t, error)),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: () => ref.invalidate(billPurchasesProvider),
                child: Text(t.retry),
              ),
            ],
          ),
        ),
        data: (state) => RefreshIndicator(
          onRefresh: () => ref.refresh(billPurchasesProvider.future),
          child: NotificationListener<ScrollNotification>(
            onNotification: (n) {
              if (n.metrics.extentAfter < 300) ref.read(billPurchasesProvider.notifier).loadMore();
              return false;
            },
            child: ListView(
              key: const ValueKey('bill-history-list'),
              padding: const EdgeInsets.symmetric(vertical: 8),
              children: [
                if (state.items.isEmpty)
                  Padding(
                    padding: const EdgeInsets.all(24),
                    child: Text(
                      t.billHistoryEmpty,
                      key: const ValueKey('bill-history-empty'),
                      textAlign: TextAlign.center,
                    ),
                  ),
                for (final p in state.items) _PurchaseTile(purchase: p),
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

class _PurchaseTile extends StatelessWidget {
  const _PurchaseTile({required this.purchase});

  final BillPurchase purchase;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final when = purchase.createdAt.year > 1970
        ? '${formatSlotDay(purchase.createdAt, locale)} ${formatSlotTime(purchase.createdAt, locale)}'
        : '';
    return ListTile(
      key: ValueKey('bill-purchase-${purchase.id}'),
      leading: Icon(purchase.kind == BillKind.luku ? Icons.bolt_outlined : Icons.water_drop_outlined),
      title: Text('${billKindLabel(t, purchase.kind)} · ${formatTsh(purchase.amountTsh)}'),
      subtitle: Text([purchase.number, if (when.isNotEmpty) when].join(' · ')),
      trailing: BillStatusChip(status: purchase.status),
      onTap: () => context.push('/services/bills/${purchase.id}'),
    );
  }
}
