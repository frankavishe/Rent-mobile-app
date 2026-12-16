import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/auth_providers.dart';
import 'deals_repository.dart';
import 'models.dart';

class DealsListState {
  const DealsListState({
    required this.items,
    required this.page,
    required this.hasNext,
    this.loadingMore = false,
  });

  static const empty = DealsListState(items: [], page: 1, hasNext: false);

  final List<DealSummary> items;
  final int page;
  final bool hasNext;
  final bool loadingMore;

  DealsListState copyWith({
    List<DealSummary>? items,
    int? page,
    bool? hasNext,
    bool? loadingMore,
  }) => DealsListState(
    items: items ?? this.items,
    page: page ?? this.page,
    hasNext: hasNext ?? this.hasNext,
    loadingMore: loadingMore ?? this.loadingMore,
  );
}

/// The logged-in tenant's deals, newest first, with paging (My home).
class DealsListNotifier extends AsyncNotifier<DealsListState> {
  @override
  Future<DealsListState> build() async {
    if (ref.watch(currentUserIdProvider) == null) return DealsListState.empty;
    final first = await ref.read(dealsRepositoryProvider).list();
    return DealsListState(items: first.items, page: 1, hasNext: first.hasNext);
  }

  Future<void> loadMore() async {
    final current = state.value;
    if (current == null || !current.hasNext || current.loadingMore) return;
    state = AsyncData(current.copyWith(loadingMore: true));
    try {
      final next = await ref
          .read(dealsRepositoryProvider)
          .list(page: current.page + 1);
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

final dealsListProvider =
    AsyncNotifierProvider<DealsListNotifier, DealsListState>(
      DealsListNotifier.new,
    );

/// One deal of the logged-in tenant.
final dealProvider = FutureProvider.autoDispose.family<Deal, int>(
  (ref, id) => ref.read(dealsRepositoryProvider).get(id),
);

/// How often the payment screen re-checks a deal.
const dealPollInterval = Duration(seconds: 3);

/// True while a deal is waiting on someone else: a pending payment.
bool dealNeedsPolling(Deal deal) =>
    deal.payment?.isPending == true &&
    (deal.status == DealStatus.tenantSigned || deal.status == DealStatus.offered);

/// A deal re-fetched every [dealPollInterval] while its payment is pending.
/// Polling stops when no screen listens (autoDispose).
final dealPollProvider = StreamProvider.autoDispose.family<Deal, int>((
  ref,
  id,
) async* {
  final repo = ref.read(dealsRepositoryProvider);
  Timer? wait;
  ref.onDispose(() => wait?.cancel());
  while (true) {
    final deal = await repo.get(id);
    yield deal;
    if (!dealNeedsPolling(deal)) {
      ref.invalidate(dealProvider(id));
      ref.invalidate(dealsListProvider);
      return;
    }
    final next = Completer<void>();
    wait = Timer(dealPollInterval, next.complete);
    await next.future;
  }
});

/// Deal actions; each refreshes the deal and the list. Errors are rethrown as [ApiException].
class DealActions {
  DealActions(this._ref);

  final Ref _ref;

  DealsRepository get _repo => _ref.read(dealsRepositoryProvider);

  void _refresh(int id) {
    _ref.invalidate(dealProvider(id));
    _ref.invalidate(dealsListProvider);
  }

  Future<Deal> create(int bookingId) async {
    final deal = await _repo.create(bookingId);
    _ref.invalidate(dealsListProvider);
    return deal;
  }

  Future<SignStart> signStart(int id, String nida) => _repo.signStart(id, nida);

  Future<Deal> sign(int id, String code) async {
    final deal = await _repo.sign(id, code);
    _refresh(id);
    return deal;
  }

  Future<Deal> pay(int id, DealMethod method, String? payerPhone) async {
    final deal = await _repo.pay(id, method, payerPhone);
    _refresh(id);
    return deal;
  }
}

final dealActionsProvider = Provider<DealActions>(DealActions.new);

/// Extra content shown at the top of My home (Phase 6: the rent section), plugged in from
/// `main.dart` so `deals` never imports `rent`. Null shows nothing.
final myHomeExtraProvider = Provider<WidgetBuilder?>((ref) => null);

/// Extra content under a deal's payment options while it can still be paid (Phase 7: rent-split
/// financing), plugged in from `main.dart` so `deals` never imports `financing`. Null shows nothing.
final dealPaymentExtraProvider = Provider<Widget Function(Deal deal)?>((ref) => null);
