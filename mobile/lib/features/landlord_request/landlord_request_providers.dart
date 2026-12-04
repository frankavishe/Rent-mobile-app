import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/auth_providers.dart';
import 'landlord_request_repository.dart';
import 'models.dart';

class MyRequestsState {
  const MyRequestsState({
    required this.items,
    required this.page,
    required this.hasNext,
    this.loadingMore = false,
  });

  final List<MyRequest> items;
  final int page;
  final bool hasNext;
  final bool loadingMore;

  MyRequestsState copyWith({List<MyRequest>? items, int? page, bool? hasNext, bool? loadingMore}) =>
      MyRequestsState(
        items: items ?? this.items,
        page: page ?? this.page,
        hasNext: hasNext ?? this.hasNext,
        loadingMore: loadingMore ?? this.loadingMore,
      );
}

/// The logged-in user's own requests, newest first (empty when anonymous).
class MyRequestsNotifier extends AsyncNotifier<MyRequestsState> {
  @override
  Future<MyRequestsState> build() async {
    if (ref.watch(currentUserIdProvider) == null) {
      return const MyRequestsState(items: [], page: 1, hasNext: false);
    }
    final page = await ref.read(landlordRequestRepositoryProvider).listMine();
    return MyRequestsState(items: page.items, page: 1, hasNext: page.hasNext);
  }

  Future<void> loadMore() async {
    final current = state.value;
    if (current == null || !current.hasNext || current.loadingMore) return;
    state = AsyncData(current.copyWith(loadingMore: true));
    try {
      final next = await ref.read(landlordRequestRepositoryProvider).listMine(page: current.page + 1);
      state = AsyncData(
        current.copyWith(
          items: [...current.items, ...next.items],
          page: current.page + 1,
          hasNext: next.hasNext,
          loadingMore: false,
        ),
      );
    } catch (_) {
      state = AsyncData(current.copyWith(loadingMore: false));
    }
  }
}

final myRequestsProvider = AsyncNotifierProvider<MyRequestsNotifier, MyRequestsState>(MyRequestsNotifier.new);

/// Sends a request. `state` is null until the first successful submit.
class SubmitRequestNotifier extends AsyncNotifier<MyRequest?> {
  @override
  Future<MyRequest?> build() async => null;

  /// Returns the created request; rethrows [ApiException] so the screen can show it.
  Future<MyRequest> submit({
    required double lat,
    required double lng,
    String? contactPhone,
    String? listingType,
    String? note,
  }) async {
    state = const AsyncLoading();
    try {
      final created = await ref
          .read(landlordRequestRepositoryProvider)
          .create(lat: lat, lng: lng, contactPhone: contactPhone, listingType: listingType, note: note);
      state = AsyncData(created);
      ref.invalidate(myRequestsProvider);
      return created;
    } catch (e, st) {
      state = AsyncError(e, st);
      rethrow;
    }
  }
}

final submitRequestProvider = AsyncNotifierProvider.autoDispose<SubmitRequestNotifier, MyRequest?>(
  SubmitRequestNotifier.new,
);
