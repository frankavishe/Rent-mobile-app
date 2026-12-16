import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'deals_providers.dart';
import 'labels.dart';
import 'models.dart';

/// The tenant's deals, newest first (`/my-home`).
class MyHomeScreen extends ConsumerWidget {
  const MyHomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final deals = ref.watch(dealsListProvider);
    final extra = ref.watch(myHomeExtraProvider);
    return Scaffold(
      appBar: AppBar(
        title: Text(t.myHomeTitle),
        actions: [
          TextButton.icon(
            key: const ValueKey('my-home-services'),
            icon: const Icon(Icons.miscellaneous_services_outlined),
            label: Text(t.servicesTitle),
            onPressed: () => context.push('/services'),
          ),
        ],
      ),
      body: deals.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(dealErrorText(t, error)),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: () => ref.invalidate(dealsListProvider),
                child: Text(t.retry),
              ),
            ],
          ),
        ),
        data: (state) => RefreshIndicator(
          onRefresh: () => ref.refresh(dealsListProvider.future),
          child: NotificationListener<ScrollNotification>(
            onNotification: (n) {
              if (n.metrics.extentAfter < 300) {
                ref.read(dealsListProvider.notifier).loadMore();
              }
              return false;
            },
            child: ListView(
              key: const ValueKey('my-home-list'),
              padding: const EdgeInsets.all(16),
              children: [
                if (extra != null) extra(context),
                if (state.items.isEmpty)
                  Padding(
                    padding: const EdgeInsets.all(24),
                    child: Text(
                      t.myHomeEmpty,
                      key: const ValueKey('my-home-empty'),
                      textAlign: TextAlign.center,
                    ),
                  ),
                for (final d in state.items) _DealTile(deal: d),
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

class _DealTile extends StatelessWidget {
  const _DealTile({required this.deal});

  final DealSummary deal;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: InkWell(
        key: ValueKey('my-home-deal-${deal.id}'),
        onTap: () => context.push('/deal/${deal.id}'),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(deal.listing.title, style: theme.textTheme.titleMedium),
                  ),
                  DealStatusChip(status: deal.status),
                ],
              ),
              Text(
                [
                  deal.reference,
                  if (deal.listing.neighborhood.isNotEmpty) deal.listing.neighborhood,
                ].join(' · '),
                style: theme.textTheme.bodySmall,
              ),
              if (deal.totalTsh != null)
                Text(formatTsh(deal.totalTsh!), style: theme.textTheme.bodyMedium),
            ],
          ),
        ),
      ),
    );
  }
}
