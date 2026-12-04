import 'package:dalali/core/api_client.dart';
import 'package:flutter/widgets.dart' show Locale;
import 'package:dalali/features/listings/detail_screen.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:flutter_test/flutter_test.dart';

import 'helpers.dart';

void main() {
  testWidgets('renders rent, utilities, amenities and approx-area note', (tester) async {
    final repo = FakeListingsRepository(detail: ListingDetail.fromJson(detailJson()));
    await tester.pumpWidget(testApp(const ListingDetailScreen(listingId: 1, showMap: false),
        overrides: [listingsRepositoryProvider.overrideWithValue(repo)]));
    await tester.pumpAndSettle();
    expect(find.text('TSh 150,000 / month'), findsOneWidget);
    expect(find.text('Master room · 6 months advance'), findsOneWidget);
    expect(find.text('Own LUKU meter'), findsOneWidget);
    expect(find.text('DAWASA water connected'), findsOneWidget);
    expect(find.text('Water storage tank'), findsOneWidget);
    expect(find.text('Private toilet'), findsOneWidget);
    expect(find.text('Approximate area'), findsOneWidget);
  });

  testWidgets('shows Swahili labels when locale is sw', (tester) async {
    final repo = FakeListingsRepository(detail: ListingDetail.fromJson(detailJson()));
    await tester.pumpWidget(testApp(const ListingDetailScreen(listingId: 1, showMap: false),
        locale: const Locale('sw'),
        overrides: [listingsRepositoryProvider.overrideWithValue(repo)]));
    await tester.pumpAndSettle();
    expect(find.text('TSh 150,000 / mwezi'), findsOneWidget);
    expect(find.text('Mita ya LUKU yake'), findsOneWidget);
  });

  testWidgets('404 shows no-longer-available message', (tester) async {
    final repo = FakeListingsRepository(error: ApiException('not_found', null, 404));
    await tester.pumpWidget(testApp(const ListingDetailScreen(listingId: 9, showMap: false),
        overrides: [listingsRepositoryProvider.overrideWithValue(repo)]));
    await tester.pumpAndSettle();
    expect(find.text('This room is no longer available'), findsOneWidget);
  });
}
