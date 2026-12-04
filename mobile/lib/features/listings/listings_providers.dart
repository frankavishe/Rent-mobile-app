import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'listings_repository.dart';
import 'models.dart';

class FilterNotifier extends Notifier<ListingFilter> {
  @override
  ListingFilter build() => const ListingFilter();

  void apply(ListingFilter filter) => state = filter;

  void clear() => state = const ListingFilter();
}

final listingFilterProvider =
    NotifierProvider<FilterNotifier, ListingFilter>(FilterNotifier.new);

final neighborhoodsProvider = FutureProvider<List<Neighborhood>>(
  (ref) => ref.watch(listingsRepositoryProvider).neighborhoods(),
);

class FeedState {
  const FeedState({
    required this.items,
    required this.page,
    required this.hasNext,
    this.loadingMore = false,
  });

  final List<ListingCard> items;
  final int page;
  final bool hasNext;
  final bool loadingMore;

  FeedState copyWith({List<ListingCard>? items, int? page, bool? hasNext, bool? loadingMore}) =>
      FeedState(
        items: items ?? this.items,
        page: page ?? this.page,
        hasNext: hasNext ?? this.hasNext,
        loadingMore: loadingMore ?? this.loadingMore,
      );
}

/// Paginated feed; rebuilds from page 1 whenever the filter changes.
class FeedNotifier extends AsyncNotifier<FeedState> {
  @override
  Future<FeedState> build() async {
    final filter = ref.watch(listingFilterProvider);
    final page = await ref.read(listingsRepositoryProvider).listings(filter);
    return FeedState(items: page.items, page: 1, hasNext: page.hasNext);
  }

  Future<void> loadMore() async {
    final current = state.value;
    if (current == null || !current.hasNext || current.loadingMore) return;
    state = AsyncData(current.copyWith(loadingMore: true));
    try {
      final next = await ref
          .read(listingsRepositoryProvider)
          .listings(ref.read(listingFilterProvider), page: current.page + 1);
      state = AsyncData(current.copyWith(
        items: [...current.items, ...next.items],
        page: current.page + 1,
        hasNext: next.hasNext,
        loadingMore: false,
      ));
    } catch (_) {
      state = AsyncData(current.copyWith(loadingMore: false));
    }
  }

  /// Updates the heart state of a card locally after a favourite toggle.
  void setFavourite(int listingId, bool value) {
    final current = state.value;
    if (current == null) return;
    state = AsyncData(current.copyWith(items: [
      for (final c in current.items)
        c.id == listingId ? c.copyWithFavourite(value) : c,
    ]));
  }
}

final feedProvider = AsyncNotifierProvider<FeedNotifier, FeedState>(FeedNotifier.new);

final listingDetailProvider = FutureProvider.autoDispose.family<ListingDetail, int>(
  (ref, id) => ref.watch(listingsRepositoryProvider).listing(id),
);
