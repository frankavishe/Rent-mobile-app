import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:uuid/uuid.dart';

import '../../core/api_client.dart';
import '../auth/auth_providers.dart';
import '../auth/models.dart';
import '../listings/listings_repository.dart';
import '../listings/models.dart';
import 'models.dart';
import 'scout_repository.dart';
import 'visit_queue.dart';

/// Scout Mode is shown only to users with role `scout` (FR-008, R12).
final isScoutProvider = Provider<bool>((ref) => ref.watch(authProvider).value?.role == 'scout');

class AssignmentsState {
  const AssignmentsState({required this.items, this.offline = false});

  final List<Assignment> items;

  /// True when [items] come from the device cache because the server couldn't be reached.
  final bool offline;

  Assignment? byId(int id) {
    for (final a in items) {
      if (a.id == id) return a;
    }
    return null;
  }
}

/// The scout's assignments: loaded from the server and cached, or read from the cache offline (FR-017a).
class AssignmentsNotifier extends AsyncNotifier<AssignmentsState> {
  @override
  Future<AssignmentsState> build() async {
    // Waits for the user to be known, and rebuilds only when the scout role changes.
    final scout = await ref.watch(authProvider.selectAsync((user) => user?.role == 'scout'));
    if (!scout) return const AssignmentsState(items: []);
    // Statuses change after an upload (submitted) or a refusal (reassigned/closed).
    ref.listen(scoutNoticeProvider, (_, notice) {
      if (notice != null && notice.kind != ScoutNoticeKind.removed) refresh();
    });
    return _load();
  }

  Future<AssignmentsState> _load() async {
    final store = ref.read(queueStoreProvider);
    final repo = ref.read(scoutRepositoryProvider);
    try {
      final items = <Assignment>[];
      var page = 1;
      while (true) {
        final result = await repo.list(page: page);
        items.addAll(result.items);
        if (!result.hasNext) break;
        page++;
      }
      await store.writeAssignments(items);
      // Reassigned or closed requests vanish from the list: forget them and their drafts.
      final removed = await ref.read(visitQueueProvider.notifier).retainOnly({for (final a in items) a.id});
      for (final id in removed) {
        ref.read(scoutNoticeProvider.notifier).emit(ScoutNotice(ScoutNoticeKind.removed, id));
      }
      return AssignmentsState(items: items);
    } on ApiException catch (e) {
      if (e.isNetwork) {
        final cached = await store.readAssignments();
        if (cached != null) return AssignmentsState(items: cached, offline: true);
      }
      rethrow;
    }
  }

  /// SMS consent was confirmed: show it at once and keep it in the offline cache. A slip
  /// photographed earlier is no longer needed (the server would ignore it anyway).
  Future<void> recordConsent(int assignmentId, AssignmentConsent consent) async {
    final current = state.value;
    if (current == null) return;
    final items = [
      for (final a in current.items) a.id == assignmentId ? a.withConsent(consent) : a,
    ];
    state = AsyncData(AssignmentsState(items: items, offline: current.offline));
    await ref.read(queueStoreProvider).writeAssignments(items);
    final draft = (await ref.read(visitQueueProvider.future))[assignmentId];
    if (draft != null && draft.consentSlipPath != null) {
      await ref.read(visitQueueProvider.notifier).save(draft.copy()..consentSlipPath = null);
    }
  }

  /// Reloads without dropping the list that is on screen.
  Future<void> refresh() async {
    if (!ref.read(isScoutProvider)) return;
    final result = await AsyncValue.guard(_load);
    if (result.hasError && state.hasValue) return; // keep showing what we have
    state = result;
  }

  /// Reloads the list, then retries every queued visit (pull to refresh, Scout tab reselected).
  Future<void> sync() async {
    await refresh();
    await ref.read(visitQueueProvider.notifier).submitPending();
  }
}

final assignmentsProvider = AsyncNotifierProvider<AssignmentsNotifier, AssignmentsState>(AssignmentsNotifier.new);

/// The draft for an assignment, or a fresh one with a new idempotency key.
VisitDraft draftFor(WidgetRef ref, int assignmentId) {
  final existing = ref.read(visitQueueProvider).value?[assignmentId];
  return existing?.copy() ?? VisitDraft(assignmentId: assignmentId, clientVisitId: const Uuid().v4());
}

/// Neighbourhoods for the checklist, cached for offline use.
final scoutNeighborhoodsProvider = FutureProvider<List<NeighborhoodRef>>((ref) async {
  final store = ref.read(queueStoreProvider);
  try {
    final items = [
      for (final n in await ref.read(listingsRepositoryProvider).neighborhoods())
        NeighborhoodRef(slug: n.slug, name: n.name),
    ];
    await store.writeNeighborhoods(items);
    return items;
  } on ApiException {
    final cached = await store.readNeighborhoods();
    if (cached != null) return cached;
    rethrow;
  }
});

/// Clears every cached assignment and draft when the user logs out, the session expires,
/// or the scout role is taken away (FR-017a). Watched once from the app root.
final scoutCacheGuardProvider = Provider<void>((ref) {
  ref.listen<AsyncValue<AppUser?>>(authProvider, (previous, next) {
    if (!next.hasValue || next.isLoading || next.value?.role == 'scout') return;
    ref.read(visitQueueProvider.notifier).clearAll();
  }, fireImmediately: true);
});

class EarningsState {
  const EarningsState({
    required this.items,
    required this.page,
    required this.hasNext,
    required this.pendingTotalTsh,
    required this.paidTotalTsh,
    this.loadingMore = false,
  });

  final List<EarningsEntry> items;
  final int page;
  final bool hasNext;
  final int pendingTotalTsh;
  final int paidTotalTsh;
  final bool loadingMore;

  EarningsState copyWith({List<EarningsEntry>? items, int? page, bool? hasNext, bool? loadingMore}) =>
      EarningsState(
        items: items ?? this.items,
        page: page ?? this.page,
        hasNext: hasNext ?? this.hasNext,
        pendingTotalTsh: pendingTotalTsh,
        paidTotalTsh: paidTotalTsh,
        loadingMore: loadingMore ?? this.loadingMore,
      );
}

/// The scout's payout ledger, newest first; totals cover every entry (US5).
class EarningsNotifier extends AsyncNotifier<EarningsState> {
  @override
  Future<EarningsState> build() async {
    if (!ref.watch(isScoutProvider)) {
      return const EarningsState(items: [], page: 1, hasNext: false, pendingTotalTsh: 0, paidTotalTsh: 0);
    }
    final page = await ref.read(scoutRepositoryProvider).earnings();
    return EarningsState(
      items: page.items,
      page: 1,
      hasNext: page.hasNext,
      pendingTotalTsh: page.pendingTotalTsh,
      paidTotalTsh: page.paidTotalTsh,
    );
  }

  Future<void> loadMore() async {
    final current = state.value;
    if (current == null || !current.hasNext || current.loadingMore) return;
    state = AsyncData(current.copyWith(loadingMore: true));
    try {
      final next = await ref.read(scoutRepositoryProvider).earnings(page: current.page + 1);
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

/// Auto-disposed: staff mark entries paid on the server, so every visit to the screen reloads.
final earningsProvider = AsyncNotifierProvider.autoDispose<EarningsNotifier, EarningsState>(EarningsNotifier.new);
