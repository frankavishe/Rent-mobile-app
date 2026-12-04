import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/auth_providers.dart';
import '../listings/listings_providers.dart';
import 'favourites_repository.dart';

/// Saved rooms of the logged-in user (empty when anonymous).
class FavouritesNotifier extends AsyncNotifier<List<FavouriteItem>> {
  static const _maxPages = 10;

  @override
  Future<List<FavouriteItem>> build() async {
    if (ref.watch(currentUserIdProvider) == null) return const [];
    final repo = ref.read(favouritesRepositoryProvider);
    final items = <FavouriteItem>[];
    for (var page = 1; page <= _maxPages; page++) {
      final result = await repo.list(page: page);
      items.addAll(result.items);
      if (!result.hasNext) break;
    }
    return items;
  }
}

final favouritesProvider =
    AsyncNotifierProvider<FavouritesNotifier, List<FavouriteItem>>(FavouritesNotifier.new);

/// Heart states changed in this session, by listing id. They win over the
/// `is_favourite` flag of cards loaded earlier. Cleared when the user changes.
class FavouriteOverrides extends Notifier<Map<int, bool>> {
  @override
  Map<int, bool> build() {
    ref.watch(currentUserIdProvider);
    return const {};
  }

  /// Saves or removes a room optimistically; reverts and rethrows on failure.
  Future<void> set(int listingId, bool value) async {
    final previous = state[listingId];
    _apply(listingId, value);
    try {
      final repo = ref.read(favouritesRepositoryProvider);
      value ? await repo.add(listingId) : await repo.remove(listingId);
    } catch (_) {
      if (previous == null) {
        state = {...state}..remove(listingId);
      } else {
        _apply(listingId, previous);
      }
      ref.read(feedProvider.notifier).setFavourite(listingId, !value);
      rethrow;
    }
    ref.invalidate(favouritesProvider);
  }

  void _apply(int listingId, bool value) {
    state = {...state, listingId: value};
    ref.read(feedProvider.notifier).setFavourite(listingId, value);
  }
}

final favouriteOverridesProvider =
    NotifierProvider<FavouriteOverrides, Map<int, bool>>(FavouriteOverrides.new);
