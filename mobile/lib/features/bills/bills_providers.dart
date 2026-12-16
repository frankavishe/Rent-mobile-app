import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/auth_providers.dart';
import 'bills_repository.dart';
import 'models.dart';

final billSettingsProvider = FutureProvider.autoDispose<BillSettings>(
  (ref) => ref.read(billsRepositoryProvider).settings(),
);

/// The tenant's saved meters and water accounts (at most 10, not paged).
final savedAccountsProvider = FutureProvider.autoDispose<List<SavedAccount>>((ref) async {
  if (ref.watch(currentUserIdProvider) == null) return const [];
  return ref.read(billsRepositoryProvider).accounts();
});

class BillPurchasesState {
  const BillPurchasesState({
    required this.items,
    required this.page,
    required this.hasNext,
    this.loadingMore = false,
  });

  static const empty = BillPurchasesState(items: [], page: 1, hasNext: false);

  final List<BillPurchase> items;
  final int page;
  final bool hasNext;
  final bool loadingMore;

  BillPurchasesState copyWith({
    List<BillPurchase>? items,
    int? page,
    bool? hasNext,
    bool? loadingMore,
  }) => BillPurchasesState(
    items: items ?? this.items,
    page: page ?? this.page,
    hasNext: hasNext ?? this.hasNext,
    loadingMore: loadingMore ?? this.loadingMore,
  );
}

/// The tenant's bill payments, newest first, paged with [loadMore].
class BillPurchasesNotifier extends AsyncNotifier<BillPurchasesState> {
  @override
  Future<BillPurchasesState> build() async {
    if (ref.watch(currentUserIdProvider) == null) return BillPurchasesState.empty;
    final first = await ref.read(billsRepositoryProvider).purchases();
    return BillPurchasesState(items: first.items, page: 1, hasNext: first.hasNext);
  }

  Future<void> loadMore() async {
    final current = state.value;
    if (current == null || !current.hasNext || current.loadingMore) return;
    state = AsyncData(current.copyWith(loadingMore: true));
    try {
      final next = await ref.read(billsRepositoryProvider).purchases(page: current.page + 1);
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

final billPurchasesProvider = AsyncNotifierProvider<BillPurchasesNotifier, BillPurchasesState>(
  BillPurchasesNotifier.new,
);

const billPollInterval = Duration(seconds: 3);

/// A purchase re-fetched every [billPollInterval] until it reaches a final status.
final billPurchasePollProvider = StreamProvider.autoDispose.family<BillPurchase, int>((ref, id) async* {
  final repo = ref.read(billsRepositoryProvider);
  Timer? wait;
  ref.onDispose(() => wait?.cancel());
  while (true) {
    final purchase = await repo.purchase(id);
    yield purchase;
    if (purchase.status.isFinal) {
      ref.invalidate(billPurchasesProvider);
      return;
    }
    final next = Completer<void>();
    wait = Timer(billPollInterval, next.complete);
    await next.future;
  }
});
