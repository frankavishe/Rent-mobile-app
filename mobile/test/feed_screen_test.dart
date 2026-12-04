import 'package:dalali/core/api_client.dart';
import 'package:dalali/features/listings/feed_screen.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'helpers.dart';

void main() {
  testWidgets('shows verified listings with price and location tag', (tester) async {
    final repo = FakeListingsRepository(cards: [ListingCard.fromJson(cardJson(id: 1))]);
    await tester.pumpWidget(testApp(const FeedScreen(),
        overrides: [listingsRepositoryProvider.overrideWithValue(repo)]));
    await tester.pumpAndSettle();
    expect(find.text('TSh 150,000 / month'), findsOneWidget);
    expect(find.text('Master room'), findsOneWidget);
    expect(find.text('Sinza Mori · 3 mins from Shekilango Rd'), findsOneWidget);
  });

  testWidgets('empty state when nothing matches', (tester) async {
    final repo = FakeListingsRepository(cards: const []);
    await tester.pumpWidget(testApp(const FeedScreen(),
        overrides: [listingsRepositoryProvider.overrideWithValue(repo)]));
    await tester.pumpAndSettle();
    expect(find.text('No rooms match these filters'), findsOneWidget);
  });

  testWidgets('offline state with retry', (tester) async {
    final repo = FakeListingsRepository(error: ApiException('network'));
    await tester.pumpWidget(testApp(const FeedScreen(),
        overrides: [listingsRepositoryProvider.overrideWithValue(repo)]));
    await tester.pumpAndSettle();
    expect(find.textContaining("offline"), findsOneWidget);
    expect(find.text('Try again'), findsOneWidget);
  });

  testWidgets('filter sheet applies type filter and blocks min > max', (tester) async {
    final repo = FakeListingsRepository(cards: [
      ListingCard.fromJson(cardJson(id: 1, type: 'master')),
      ListingCard.fromJson(cardJson(id: 2, type: 'single_room', rent: 80000)),
    ]);
    await tester.pumpWidget(testApp(const FeedScreen(),
        overrides: [listingsRepositoryProvider.overrideWithValue(repo)]));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('listing-2')), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('open-filters')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('min-rent')), '200000');
    await tester.enterText(find.byKey(const ValueKey('max-rent')), '100000');
    await tester.pump();
    expect(find.text('Minimum rent cannot be more than maximum'), findsOneWidget);

    await tester.enterText(find.byKey(const ValueKey('min-rent')), '');
    await tester.enterText(find.byKey(const ValueKey('max-rent')), '');
    await tester.tap(find.byKey(const ValueKey('type-master')));
    await tester.pump();
    await tester.tap(find.byKey(const ValueKey('apply-filters')));
    await tester.pumpAndSettle();

    expect(repo.requestedFilters.last.types, {'master'});
    expect(find.byKey(const ValueKey('listing-1')), findsOneWidget);
    expect(find.byKey(const ValueKey('listing-2')), findsNothing);
  });
}
