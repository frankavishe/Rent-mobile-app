import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/auth_providers.dart';
import 'deposits_repository.dart';
import 'models.dart';

class DepositsState {
  const DepositsState({
    required this.items,
    required this.page,
    required this.hasNext,
    required this.creditTotalTsh,
    this.loadingMore = false,
  });

  static const empty = DepositsState(
    items: [],
    page: 1,
    hasNext: false,
    creditTotalTsh: 0,
  );

  final List<Deposit> items;
  final int page;
  final bool hasNext;
  final int creditTotalTsh;
  final bool loadingMore;

  DepositsState copyWith({
    List<Deposit>? items,
    int? page,
    bool? hasNext,
    bool? loadingMore,
  }) => DepositsState(
    items: items ?? this.items,
    page: page ?? this.page,
    hasNext: hasNext ?? this.hasNext,
    creditTotalTsh: creditTotalTsh,
    loadingMore: loadingMore ?? this.loadingMore,
  );
}

/// The logged-in user's deposits with paging.
class DepositsNotifier extends AsyncNotifier<DepositsState> {
  @override
  Future<DepositsState> build() async {
    if (ref.watch(currentUserIdProvider) == null) return DepositsState.empty;
    final first = await ref.read(depositsRepositoryProvider).mine();
    return DepositsState(
      items: first.items,
      page: 1,
      hasNext: first.hasNext,
      creditTotalTsh: first.creditTotalTsh,
    );
  }

  Future<void> loadMore() async {
    final current = state.value;
    if (current == null || !current.hasNext || current.loadingMore) return;
    state = AsyncData(current.copyWith(loadingMore: true));
    try {
      final next = await ref
          .read(depositsRepositoryProvider)
          .mine(page: current.page + 1);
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

/// Auto-disposed so the list is fetched fresh each time the screen opens.
final depositsProvider =
    AsyncNotifierProvider.autoDispose<DepositsNotifier, DepositsState>(
      DepositsNotifier.new,
    );
