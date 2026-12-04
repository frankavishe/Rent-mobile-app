import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/preferences.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/auth/models.dart';
import 'package:dalali/features/favourites/favourites_repository.dart';
import 'package:dalali/features/landlord_request/request_screen.dart';
import 'package:dalali/features/listings/feed_screen.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/features/scout/assignment_screen.dart';
import 'package:dalali/features/scout/assignments_screen.dart';
import 'package:dalali/features/scout/models.dart';
import 'package:dalali/features/scout/scout_repository.dart';
import 'package:dalali/features/scout/visit_queue.dart';
import 'package:dalali/l10n/app_localizations.dart';
import 'package:dalali/router.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

/// The real app router (shell + redirect) with fakes behind it.
Future<void> _pumpApp(
  WidgetTester tester, {
  required AppUser user,
  MemoryQueueStore? store,
  FakeScoutRepository? repo,
}) async {
  SharedPreferences.setMockInitialValues({});
  final prefs = await SharedPreferences.getInstance();
  await tester.pumpWidget(
    ProviderScope(
      retry: (_, _) => null,
      overrides: [
        sharedPreferencesProvider.overrideWithValue(prefs),
        tokenStorageProvider.overrideWithValue(MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r'))),
        authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: user)),
        listingsRepositoryProvider.overrideWithValue(
          FakeListingsRepository(cards: [ListingCard.fromJson(cardJson(id: 1))]),
        ),
        favouritesRepositoryProvider.overrideWithValue(FakeFavouritesRepository()),
        scoutRepositoryProvider.overrideWithValue(repo ?? FakeScoutRepository()),
        queueStoreProvider.overrideWithValue(store ?? MemoryQueueStore()),
        requestMapTileLayerProvider.overrideWithValue(const SizedBox.shrink()),
      ],
      child: Consumer(
        builder: (context, ref, _) => MaterialApp.router(
          locale: const Locale('en'),
          supportedLocales: AppLocalizations.supportedLocales,
          localizationsDelegates: const [
            AppLocalizations.delegate,
            GlobalMaterialLocalizations.delegate,
            GlobalWidgetsLocalizations.delegate,
            GlobalCupertinoLocalizations.delegate,
          ],
          routerConfig: ref.watch(routerProvider),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

GoRouter _router(WidgetTester tester) =>
    GoRouter.of(tester.element(find.byType(FeedScreen, skipOffstage: false).first));

void main() {
  testWidgets('tenants see no Scout tab', (tester) async {
    await _pumpApp(tester, user: testUser);
    expect(find.byType(NavigationDestination), findsNWidgets(3));
    expect(find.byKey(const ValueKey('nav-scout')), findsNothing);
  });

  testWidgets('scouts get a Scout tab listing their assignments', (tester) async {
    await _pumpApp(tester, user: scoutUser);
    expect(find.byType(NavigationDestination), findsNWidgets(4));
    await tester.tap(find.byKey(const ValueKey('nav-scout')));
    await tester.pumpAndSettle();
    expect(find.byType(AssignmentsScreen), findsOneWidget);
    expect(find.text('Master room'), findsOneWidget);
    expect(find.textContaining('Sinza Mori'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('assignment-1')));
    await tester.pumpAndSettle();
    expect(find.byType(AssignmentScreen), findsOneWidget);
    expect(find.text('+255754111222'), findsOneWidget);
    expect(find.text('Consent received'), findsOneWidget);

    // Settings is still the last tab.
    await tester.tap(find.text('Settings'));
    await tester.pumpAndSettle();
    expect(find.text('Settings'), findsWidgets);
  });

  testWidgets('non-scouts are redirected away from /scout', (tester) async {
    await _pumpApp(tester, user: testUser);
    _router(tester).go('/scout/1');
    await tester.pumpAndSettle();
    expect(find.byType(AssignmentScreen), findsNothing);
    expect(find.byType(AssignmentsScreen), findsNothing);
    expect(find.byType(FeedScreen), findsOneWidget);
  });

  testWidgets('a draft that failed to upload shows "Waiting to upload" and the reason', (tester) async {
    final store = MemoryQueueStore();
    await store.saveDraft(recordedDraft(state: DraftState.waiting));
    final repo = FakeScoutRepository(submitError: ApiException('network'));
    await _pumpApp(tester, user: scoutUser, store: store, repo: repo);

    await tester.tap(find.byKey(const ValueKey('nav-scout')));
    await tester.pumpAndSettle();
    expect(find.text('Waiting to upload'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('assignment-1')));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.byKey(const ValueKey('scout-upload-now')),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    expect(find.byKey(const ValueKey('scout-upload-error')), findsOneWidget);

    repo.submitError = null;
    await tester.tap(find.byKey(const ValueKey('scout-upload-now')));
    await tester.pumpAndSettle();
    expect(repo.submitted.single.clientVisitId, 'visit-1');
    expect(find.text('Visit for request #1 uploaded.'), findsOneWidget);
    expect(find.byKey(const ValueKey('scout-upload-now')), findsNothing);
  });

  testWidgets('returning to the Scout tab retries a queued visit', (tester) async {
    final store = MemoryQueueStore();
    await store.saveDraft(recordedDraft(state: DraftState.waiting));
    final repo = FakeScoutRepository(submitError: ApiException('network'));
    await _pumpApp(tester, user: scoutUser, store: store, repo: repo);

    await tester.tap(find.byKey(const ValueKey('nav-scout')));
    await tester.pumpAndSettle();
    expect(find.text('Waiting to upload'), findsOneWidget);
    expect(repo.submitted, isEmpty);

    // The connection comes back while the scout is on another tab.
    repo.submitError = null;
    await tester.tap(find.text('Rooms'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('nav-scout')));
    await tester.pumpAndSettle();

    expect(repo.submitted.single.clientVisitId, 'visit-1');
    expect(find.text('Waiting to upload'), findsNothing);
  });
}
