import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import 'filter_sheet.dart';
import 'listing_card.dart';
import 'listings_providers.dart';
import 'models.dart';

/// Optional builder for the favourite heart drawn on each card (wired in by the
/// favourites feature so listings doesn't depend on it).
typedef CardTrailingBuilder = Widget Function(ListingCard listing);

final cardTrailingBuilderProvider = Provider<CardTrailingBuilder?>((ref) => null);

/// Optional floating button on the feed (the landlord-request feature plugs its
/// "Nina Chumba / Nyumba" button in here, so listings doesn't depend on it).
typedef FeedFabBuilder = Widget Function();

final feedFabBuilderProvider = Provider<FeedFabBuilder?>((ref) => null);

class FeedScreen extends ConsumerWidget {
  const FeedScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final filter = ref.watch(listingFilterProvider);
    final feed = ref.watch(feedProvider);
    final fab = ref.watch(feedFabBuilderProvider);
    return Scaffold(
      floatingActionButton: fab?.call(),
      appBar: AppBar(
        title: Text(t.feedTitle),
        actions: [
          IconButton(
            key: const ValueKey('open-filters'),
            tooltip: t.filters,
            onPressed: () => showFilterSheet(context),
            icon: Badge(
              isLabelVisible: !filter.isEmpty,
              label: Text('${filter.activeCount}'),
              child: const Icon(Icons.tune),
            ),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(feedProvider.future),
        child: feed.when(
          data: (state) => state.items.isEmpty
              ? _Message(
                  icon: Icons.search_off,
                  text: t.noResults,
                  action: filter.isEmpty
                      ? null
                      : TextButton(
                          onPressed: () => ref.read(listingFilterProvider.notifier).clear(),
                          child: Text(t.clearFilters),
                        ),
                )
              : _FeedList(state: state),
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (error, _) => _Message(
            icon: Icons.wifi_off,
            text: error is ApiException && error.isNetwork ? t.offline : t.loadError,
            action: FilledButton(onPressed: () => ref.invalidate(feedProvider), child: Text(t.retry)),
          ),
        ),
      ),
    );
  }
}

class _FeedList extends ConsumerWidget {
  const _FeedList({required this.state});

  final FeedState state;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final trailing = ref.watch(cardTrailingBuilderProvider);
    return NotificationListener<ScrollNotification>(
      onNotification: (n) {
        if (n.metrics.extentAfter < 600) ref.read(feedProvider.notifier).loadMore();
        return false;
      },
      child: ListView.builder(
        physics: const AlwaysScrollableScrollPhysics(),
        // Bottom room so the floating button never hides the last card.
        padding: const EdgeInsets.only(top: 6, bottom: 88),
        itemCount: state.items.length + (state.hasNext ? 1 : 0),
        itemBuilder: (context, i) {
          if (i >= state.items.length) {
            return const Padding(
              padding: EdgeInsets.all(16),
              child: Center(child: CircularProgressIndicator()),
            );
          }
          final listing = state.items[i];
          return ListingCardTile(
            key: ValueKey('listing-${listing.id}'),
            listing: listing,
            trailing: trailing?.call(listing),
            onTap: () => context.push('/listing/${listing.id}'),
          );
        },
      ),
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({required this.icon, required this.text, this.action});

  final IconData icon;
  final String text;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    // Scrollable so pull-to-refresh still works on empty/error states.
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      children: [
        const SizedBox(height: 120),
        Icon(icon, size: 56, color: Theme.of(context).colorScheme.outline),
        const SizedBox(height: 12),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Text(text, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleMedium),
        ),
        if (action != null) ...[const SizedBox(height: 12), Center(child: action!)],
      ],
    );
  }
}
