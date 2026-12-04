import 'package:dalali/core/preferences.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/favourites/favourites_repository.dart';
import 'package:dalali/features/landlord_request/request_screen.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/features/scout/earnings_screen.dart';
import 'package:dalali/features/scout/models.dart';
import 'package:dalali/features/scout/scout_repository.dart';
import 'package:dalali/features/scout/visit_queue.dart';
import 'package:dalali/l10n/app_localizations.dart';
import 'package:dalali/router.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

/// Opens the Scout tab, then the earnings screen from its app bar.
Future<void> _openEarnings(WidgetTester tester, FakeScoutRepository repo) async {
  SharedPreferences.setMockInitialValues({});
  final prefs = await SharedPreferences.getInstance();
  await tester.pumpWidget(
    ProviderScope(
      retry: (_, _) => null,
      overrides: [
        sharedPreferencesProvider.overrideWithValue(prefs),
        tokenStorageProvider.overrideWithValue(MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r'))),
        authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: scoutUser)),
        listingsRepositoryProvider.overrideWithValue(
          FakeListingsRepository(cards: [ListingCard.fromJson(cardJson(id: 1))]),
        ),
        favouritesRepositoryProvider.overrideWithValue(FakeFavouritesRepository()),
        scoutRepositoryProvider.overrideWithValue(repo),
        queueStoreProvider.overrideWithValue(MemoryQueueStore()),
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
  await tester.tap(find.byKey(const ValueKey('nav-scout')));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(const ValueKey('scout-earnings')));
  await tester.pumpAndSettle();
  expect(find.byType(EarningsScreen), findsOneWidget);
}

void main() {
  testWidgets('shows totals and one line per entry', (tester) async {
    final repo = FakeScoutRepository()
      ..earningsPage = EarningsPage(
        items: [
          EarningsEntry(
            id: 2,
            listingTitle: 'Master room, Sinza Mori',
            amountTsh: 4000,
            status: PayoutStatus.pending,
            createdAt: DateTime.utc(2026, 12, 4, 9),
          ),
          EarningsEntry(
            id: 1,
            listingTitle: 'Studio, Kinondoni',
            amountTsh: 4000,
            status: PayoutStatus.paid,
            createdAt: DateTime.utc(2026, 11, 20, 9),
            paidAt: DateTime.utc(2026, 11, 30, 9),
          ),
        ],
        hasNext: false,
        pendingTotalTsh: 8000,
        paidTotalTsh: 4000,
      );
    await _openEarnings(tester, repo);

    expect(
      find.descendant(of: find.byKey(const ValueKey('earnings-pending')), matching: find.text('TSh 8,000')),
      findsOneWidget,
    );
    expect(
      find.descendant(of: find.byKey(const ValueKey('earnings-paid')), matching: find.text('TSh 4,000')),
      findsOneWidget,
    );
    expect(find.text('Master room, Sinza Mori'), findsOneWidget);
    expect(find.text('Studio, Kinondoni'), findsOneWidget);
    expect(
      find.descendant(of: find.byKey(const ValueKey('earning-1')), matching: find.text('Paid')),
      findsOneWidget,
    );
    expect(
      find.descendant(of: find.byKey(const ValueKey('earning-2')), matching: find.text('Pending')),
      findsOneWidget,
    );
    expect(find.byKey(const ValueKey('earnings-empty')), findsNothing);
  });

  testWidgets('reopening the screen shows the latest totals', (tester) async {
    final repo = FakeScoutRepository();
    await _openEarnings(tester, repo);
    expect(
      find.descendant(of: find.byKey(const ValueKey('earnings-paid')), matching: find.text('TSh 0')),
      findsOneWidget,
    );

    // Staff mark an entry paid while the scout is elsewhere.
    repo.earningsPage = EarningsPage(
      items: [
        EarningsEntry(
          id: 1,
          listingTitle: 'Studio, Kinondoni',
          amountTsh: 4000,
          status: PayoutStatus.paid,
          createdAt: DateTime.utc(2026, 11, 20, 9),
          paidAt: DateTime.utc(2026, 12, 4, 9),
        ),
      ],
      hasNext: false,
      pendingTotalTsh: 0,
      paidTotalTsh: 4000,
    );
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('scout-earnings')));
    await tester.pumpAndSettle();

    expect(
      find.descendant(of: find.byKey(const ValueKey('earnings-paid')), matching: find.text('TSh 4,000')),
      findsOneWidget,
    );
  });

  testWidgets('empty state when there are no entries', (tester) async {
    await _openEarnings(tester, FakeScoutRepository());
    expect(find.byKey(const ValueKey('earnings-empty')), findsOneWidget);
    expect(
      find.descendant(of: find.byKey(const ValueKey('earnings-pending')), matching: find.text('TSh 0')),
      findsOneWidget,
    );
  });
}
