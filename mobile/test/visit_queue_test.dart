import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_providers.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/scout/models.dart';
import 'package:dalali/features/scout/scout_providers.dart';
import 'package:dalali/features/scout/scout_repository.dart';
import 'package:dalali/features/scout/visit_queue.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'helpers.dart';

ProviderContainer _container({
  required MemoryQueueStore store,
  FakeScoutRepository? repo,
  FakeAuthRepository? auth,
}) {
  final container = ProviderContainer(
    retry: (_, _) => null,
    overrides: [
      queueStoreProvider.overrideWithValue(store),
      scoutRepositoryProvider.overrideWithValue(repo ?? FakeScoutRepository()),
      tokenStorageProvider.overrideWithValue(MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r'))),
      authRepositoryProvider.overrideWithValue(auth ?? FakeAuthRepository(user: scoutUser)),
    ],
  );
  addTearDown(container.dispose);
  return container;
}

/// Lets fire-and-forget futures (e.g. the cache guard's clear) finish.
Future<void> _settle() async {
  for (var i = 0; i < 5; i++) {
    await Future<void>.delayed(Duration.zero);
  }
}

void main() {
  test('a queued draft survives an app restart', () async {
    final store = MemoryQueueStore();
    final first = _container(store: store);
    await first.read(visitQueueProvider.notifier).save(recordedDraft(state: DraftState.waiting));
    first.dispose();

    final second = _container(store: store);
    final drafts = await second.read(visitQueueProvider.future);
    expect(drafts[1]!.clientVisitId, 'visit-1');
    expect(drafts[1]!.state, DraftState.waiting);
    expect(drafts[1]!.videos.single.path, '/tmp/v.mp4');
  });

  test('a draft caught mid-upload by a restart is queued again', () async {
    final store = MemoryQueueStore();
    await store.saveDraft(recordedDraft(state: DraftState.uploading));
    final drafts = await _container(store: store).read(visitQueueProvider.future);
    expect(drafts[1]!.state, DraftState.waiting);
  });

  test('a failed upload stays queued and the retry reuses the client_visit_id', () async {
    final store = MemoryQueueStore();
    final repo = FakeScoutRepository(submitError: ApiException('network'));
    final container = _container(store: store, repo: repo);
    final queue = container.read(visitQueueProvider.notifier);
    await queue.save(recordedDraft(state: DraftState.waiting));

    await queue.submitPending();
    var draft = (await container.read(visitQueueProvider.future))[1]!;
    expect(draft.state, DraftState.failed);
    expect(draft.lastError, 'network');
    expect(store.drafts[1]!['state'], 'failed');

    repo.submitError = null;
    await queue.submitPending();
    expect(repo.submitted.single.clientVisitId, 'visit-1');
    expect(container.read(visitQueueProvider).value, isEmpty);
    expect(store.drafts, isEmpty);
    expect(container.read(scoutNoticeProvider)!.kind, ScoutNoticeKind.uploaded);
  });

  test('editing drafts are not uploaded', () async {
    final repo = FakeScoutRepository();
    final container = _container(store: MemoryQueueStore(), repo: repo);
    await container.read(visitQueueProvider.notifier).save(recordedDraft());
    await container.read(visitQueueProvider.notifier).submitPending();
    expect(repo.submitted, isEmpty);
  });

  for (final status in [404, 409]) {
    test('a $status deletes the draft with a notice', () async {
      final store = MemoryQueueStore();
      final repo = FakeScoutRepository(submitError: ApiException('request_closed', 'closed', status));
      final container = _container(store: store, repo: repo);
      final queue = container.read(visitQueueProvider.notifier);
      await queue.save(recordedDraft(state: DraftState.waiting));

      await queue.submitPending();
      expect(store.drafts, isEmpty);
      expect(container.read(visitQueueProvider).value, isEmpty);
      final notice = container.read(scoutNoticeProvider)!;
      expect(notice.kind, ScoutNoticeKind.discarded);
      expect(notice.assignmentId, 1);
    });
  }

  test('a 400 keeps the draft as failed with the error code', () async {
    final store = MemoryQueueStore();
    final repo = FakeScoutRepository(submitError: ApiException('consent_required', 'no consent', 400));
    final container = _container(store: store, repo: repo);
    final queue = container.read(visitQueueProvider.notifier);
    await queue.save(recordedDraft(state: DraftState.waiting));
    await queue.submitPending();
    expect(store.drafts[1]!['last_error'], 'consent_required');
  });

  test('assignments are cached and used offline', () async {
    final store = MemoryQueueStore();
    final repo = FakeScoutRepository();
    final online = _container(store: store, repo: repo);
    await online.read(authProvider.future);
    final loaded = await online.read(assignmentsProvider.future);
    expect(loaded.offline, isFalse);
    expect(store.assignments!.single.id, 1);
    online.dispose();

    repo.listError = ApiException('network');
    final offline = _container(store: store, repo: repo);
    await offline.read(authProvider.future);
    final cached = await offline.read(assignmentsProvider.future);
    expect(cached.offline, isTrue);
    expect(cached.items.single.contactPhone, '+255754111222');
  });

  test('assignments missing from a refresh are dropped with their drafts', () async {
    final store = MemoryQueueStore();
    await store.saveDraft(recordedDraft(assignmentId: 1));
    await store.saveDraft(recordedDraft(assignmentId: 2, state: DraftState.waiting));
    final container = _container(store: store);
    final notices = <ScoutNotice?>[];
    container.listen(scoutNoticeProvider, (_, n) => notices.add(n));
    await container.read(authProvider.future);

    await container.read(assignmentsProvider.future);
    expect(store.drafts.keys, [1]);
    expect(notices.single!.kind, ScoutNoticeKind.removed);
    expect(notices.single!.assignmentId, 2);
  });

  test('logout clears cached assignments and drafts', () async {
    final store = MemoryQueueStore();
    final container = _container(store: store);
    container.listen(scoutCacheGuardProvider, (_, _) {});
    await container.read(authProvider.future);
    await container.read(assignmentsProvider.future);
    await container.read(visitQueueProvider.notifier).save(recordedDraft(state: DraftState.waiting));
    expect(store.assignments, isNotNull);

    await container.read(authProvider.notifier).signOut();
    await _settle();
    expect(store.assignments, isNull);
    expect(store.drafts, isEmpty);
    expect(container.read(visitQueueProvider).value, isEmpty);
  });

  test('losing the scout role clears the cache and hides Scout Mode', () async {
    final store = MemoryQueueStore();
    final auth = FakeAuthRepository(user: scoutUser);
    final container = _container(store: store, auth: auth);
    container.listen(scoutCacheGuardProvider, (_, _) {});
    await container.read(authProvider.future);
    await container.read(visitQueueProvider.notifier).save(recordedDraft(state: DraftState.waiting));
    expect(container.read(isScoutProvider), isTrue);

    auth.user = testUser; // role tenant on the server now
    await container.read(authProvider.notifier).refreshMe();
    await _settle();
    expect(container.read(isScoutProvider), isFalse);
    expect(store.drafts, isEmpty);
    expect(store.clears, greaterThan(0));
  });
}
