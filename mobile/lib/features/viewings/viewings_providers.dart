import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/auth_providers.dart';
import 'models.dart';
import 'viewings_repository.dart';

/// Free slots of one listing, with the deposit amount.
final slotsProvider = FutureProvider.autoDispose.family<SlotsResult, int>(
  (ref, listingId) => ref.read(viewingsRepositoryProvider).slots(listingId),
);

/// One of the user's bookings (with the exact pin on the viewing day).
final viewingDetailProvider = FutureProvider.autoDispose.family<MyViewing, int>(
  (ref, id) => ref.read(viewingsRepositoryProvider).viewing(id),
);

class MyViewingsState {
  const MyViewingsState({
    required this.upcoming,
    required this.past,
    required this.pastPage,
    required this.pastHasNext,
    this.loadingMore = false,
  });

  static const empty = MyViewingsState(
    upcoming: [],
    past: [],
    pastPage: 1,
    pastHasNext: false,
  );

  final List<MyViewing> upcoming;
  final List<MyViewing> past;
  final int pastPage;
  final bool pastHasNext;
  final bool loadingMore;

  bool get isEmpty => upcoming.isEmpty && past.isEmpty;

  MyViewingsState copyWith({
    List<MyViewing>? past,
    int? pastPage,
    bool? pastHasNext,
    bool? loadingMore,
  }) => MyViewingsState(
    upcoming: upcoming,
    past: past ?? this.past,
    pastPage: pastPage ?? this.pastPage,
    pastHasNext: pastHasNext ?? this.pastHasNext,
    loadingMore: loadingMore ?? this.loadingMore,
  );
}

/// The logged-in user's viewings: upcoming (soonest first) and past (newest first).
class MyViewingsNotifier extends AsyncNotifier<MyViewingsState> {
  @override
  Future<MyViewingsState> build() async {
    if (ref.watch(currentUserIdProvider) == null) return MyViewingsState.empty;
    final repo = ref.read(viewingsRepositoryProvider);
    final results = await Future.wait([
      repo.mine(scope: 'upcoming'),
      repo.mine(scope: 'past'),
    ]);
    return MyViewingsState(
      upcoming: results[0].items,
      past: results[1].items,
      pastPage: 1,
      pastHasNext: results[1].hasNext,
    );
  }

  Future<void> loadMorePast() async {
    final current = state.value;
    if (current == null || !current.pastHasNext || current.loadingMore) return;
    state = AsyncData(current.copyWith(loadingMore: true));
    try {
      final next = await ref
          .read(viewingsRepositoryProvider)
          .mine(scope: 'past', page: current.pastPage + 1);
      state = AsyncData(
        current.copyWith(
          past: [...current.past, ...next.items],
          pastPage: current.pastPage + 1,
          pastHasNext: next.hasNext,
          loadingMore: false,
        ),
      );
    } catch (_) {
      state = AsyncData(current.copyWith(loadingMore: false));
    }
  }

  /// Cancels a booking; rethrows [ApiException] so the screen can explain a refusal.
  Future<MyViewing> cancel(MyViewing viewing) async {
    final cancelled = await ref
        .read(viewingsRepositoryProvider)
        .cancel(viewing.id);
    ref.invalidate(viewingDetailProvider(viewing.id));
    ref.invalidate(slotsProvider(viewing.listing.id));
    ref.invalidateSelf();
    return cancelled;
  }
}

final myViewingsProvider =
    AsyncNotifierProvider<MyViewingsNotifier, MyViewingsState>(
      MyViewingsNotifier.new,
    );

/// Books a slot. `state` is null until the first successful booking.
class BookViewingNotifier extends AsyncNotifier<MyViewing?> {
  @override
  Future<MyViewing?> build() async => null;

  /// Returns the booking; rethrows [ApiException] so the screen can show it.
  Future<MyViewing> book({
    required int listingId,
    required String startsAt,
    required WalletProvider provider,
    required String payerPhone,
  }) async {
    state = const AsyncLoading();
    try {
      final booked = await ref
          .read(viewingsRepositoryProvider)
          .book(
            listingId: listingId,
            startsAt: startsAt,
            provider: provider,
            payerPhone: payerPhone,
          );
      state = AsyncData(booked);
      ref.invalidate(myViewingsProvider);
      ref.invalidate(slotsProvider(listingId));
      return booked;
    } catch (e, st) {
      state = AsyncError(e, st);
      rethrow;
    }
  }
}

final bookViewingProvider =
    AsyncNotifierProvider.autoDispose<BookViewingNotifier, MyViewing?>(
      BookViewingNotifier.new,
    );

/// How often the payment screen re-checks a booking awaiting payment.
const paymentPollInterval = Duration(seconds: 3);

/// A booking awaiting payment, re-fetched every [paymentPollInterval] until it leaves
/// `awaiting_payment`. Polling stops when no screen listens (autoDispose).
final paymentStatusProvider = StreamProvider.autoDispose.family<MyViewing, int>((
  ref,
  id,
) async* {
  final repo = ref.read(viewingsRepositoryProvider);
  Timer? wait;
  ref.onDispose(() => wait?.cancel());
  while (true) {
    final viewing = await repo.viewing(id);
    yield viewing;
    if (viewing.status != ViewingStatus.awaitingPayment) {
      ref.invalidate(myViewingsProvider);
      return;
    }
    // A cancellable delay: leaving the screen stops polling without a pending timer.
    final next = Completer<void>();
    wait = Timer(paymentPollInterval, next.complete);
    await next.future;
  }
});
