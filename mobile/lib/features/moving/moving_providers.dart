import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/auth_providers.dart';
import 'models.dart';
import 'moving_repository.dart';

final moveDefaultsProvider = FutureProvider.autoDispose<MoveDefaults>(
  (ref) => ref.read(movingRepositoryProvider).defaults(),
);

class MovesState {
  const MovesState({
    required this.items,
    required this.page,
    required this.hasNext,
    this.loadingMore = false,
  });

  static const empty = MovesState(items: [], page: 1, hasNext: false);

  final List<Move> items;
  final int page;
  final bool hasNext;
  final bool loadingMore;

  MovesState copyWith({List<Move>? items, int? page, bool? hasNext, bool? loadingMore}) => MovesState(
    items: items ?? this.items,
    page: page ?? this.page,
    hasNext: hasNext ?? this.hasNext,
    loadingMore: loadingMore ?? this.loadingMore,
  );
}

/// The tenant's moves, newest first, paged with [loadMore].
class MovesNotifier extends AsyncNotifier<MovesState> {
  @override
  Future<MovesState> build() async {
    if (ref.watch(currentUserIdProvider) == null) return MovesState.empty;
    final first = await ref.read(movingRepositoryProvider).moves();
    return MovesState(items: first.items, page: 1, hasNext: first.hasNext);
  }

  Future<void> loadMore() async {
    final current = state.value;
    if (current == null || !current.hasNext || current.loadingMore) return;
    state = AsyncData(current.copyWith(loadingMore: true));
    try {
      final next = await ref.read(movingRepositoryProvider).moves(page: current.page + 1);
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

final movesProvider = AsyncNotifierProvider<MovesNotifier, MovesState>(MovesNotifier.new);

const movePollInterval = Duration(seconds: 3);

/// A move re-fetched every [movePollInterval] while a payment is pending; one fetch otherwise.
final movePollProvider = StreamProvider.autoDispose.family<Move, int>((ref, id) async* {
  final repo = ref.read(movingRepositoryProvider);
  Timer? wait;
  ref.onDispose(() => wait?.cancel());
  while (true) {
    final move = await repo.move(id);
    yield move;
    if (!move.paying) {
      ref.invalidate(movesProvider);
      return;
    }
    final next = Completer<void>();
    wait = Timer(movePollInterval, next.complete);
    await next.future;
  }
});
