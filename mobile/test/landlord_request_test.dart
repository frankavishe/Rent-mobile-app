import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/location_service.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/landlord_request/landlord_request_repository.dart';
import 'package:dalali/features/landlord_request/models.dart';
import 'package:dalali/features/landlord_request/my_requests_screen.dart';
import 'package:dalali/features/landlord_request/request_fab.dart';
import 'package:dalali/features/landlord_request/request_screen.dart';
import 'package:dalali/features/listings/feed_screen.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/features/settings/settings_screen.dart';
import 'package:dalali/core/preferences.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

MemoryTokenStorage loggedIn() => MemoryTokenStorage(
  tokens: const Tokens(access: 'a', refresh: 'r'),
);

GoRouter _router({String initial = '/', bool loginSucceeds = false}) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(path: '/', builder: (_, _) => const FeedScreen()),
    GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
    GoRoute(
      path: '/login',
      builder: (context, _) => Scaffold(
        body: Column(
          children: [
            const Text('login screen'),
            TextButton(onPressed: () => context.pop(loginSucceeds), child: const Text('finish login')),
          ],
        ),
      ),
    ),
    GoRoute(path: '/landlord-request', builder: (_, _) => const RequestScreen()),
    GoRoute(path: '/my-requests', builder: (_, _) => const MyRequestsScreen()),
  ],
);

List _overrides({
  required TokenStorage storage,
  FakeLandlordRequestRepository? requests,
  FakeLocationService? location,
  bool withFab = true,
}) => [
  tokenStorageProvider.overrideWithValue(storage),
  authRepositoryProvider.overrideWithValue(FakeAuthRepository()),
  listingsRepositoryProvider.overrideWithValue(
    FakeListingsRepository(cards: [ListingCard.fromJson(cardJson(id: 1))]),
  ),
  landlordRequestRepositoryProvider.overrideWithValue(requests ?? FakeLandlordRequestRepository()),
  locationServiceProvider.overrideWithValue(location ?? FakeLocationService()),
  requestMapTileLayerProvider.overrideWithValue(const SizedBox.shrink()),
  if (withFab) feedFabBuilderProvider.overrideWithValue(() => const RequestFab()),
];

Future<void> _openRequestScreen(WidgetTester tester) async {
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(const ValueKey('request-fab')));
  await tester.pumpAndSettle();
  expect(find.byType(RequestScreen), findsOneWidget);
}

Future<void> _tapSubmit(WidgetTester tester) async {
  final submit = find.byKey(const ValueKey('request-submit'));
  await tester.ensureVisible(submit);
  await tester.pumpAndSettle();
  await tester.tap(submit);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('feed shows the Nina Chumba / Nyumba button only when plugged in', (tester) async {
    await tester.pumpWidget(testRouterApp(_router(), overrides: _overrides(storage: MemoryTokenStorage())));
    await tester.pumpAndSettle();
    expect(find.text('Nina Chumba / Nyumba'), findsOneWidget);

    await tester.pumpWidget(const SizedBox());
    await tester.pumpWidget(
      testRouterApp(_router(), overrides: _overrides(storage: MemoryTokenStorage(), withFab: false)),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('request-fab')), findsNothing);
  });

  testWidgets('anonymous tap goes to login and stays on the feed if login is cancelled', (tester) async {
    await tester.pumpWidget(testRouterApp(_router(), overrides: _overrides(storage: MemoryTokenStorage())));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('request-fab')));
    await tester.pumpAndSettle();
    expect(find.text('login screen'), findsOneWidget);

    await tester.tap(find.text('finish login'));
    await tester.pumpAndSettle();
    expect(find.byType(RequestScreen), findsNothing);
    expect(find.byType(FeedScreen), findsOneWidget);
  });

  testWidgets('anonymous tap continues to the request form after logging in', (tester) async {
    await tester.pumpWidget(
      testRouterApp(_router(loginSucceeds: true), overrides: _overrides(storage: MemoryTokenStorage())),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('request-fab')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('finish login'));
    await tester.pumpAndSettle();
    expect(find.byType(RequestScreen), findsOneWidget);
  });

  testWidgets('logged-in user sends a request and sees the confirmation', (tester) async {
    final requests = FakeLandlordRequestRepository();
    await tester.pumpWidget(
      testRouterApp(
        _router(),
        overrides: _overrides(storage: loggedIn(), requests: requests),
      ),
    );
    await _openRequestScreen(tester);

    // Phone is pre-filled from the logged-in user.
    expect(find.text('0712 345 678'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('request-type-master')));
    await tester.enterText(find.byKey(const ValueKey('request-note')), 'Blue gate');
    await _tapSubmit(tester);

    expect(find.text('Request sent'), findsOneWidget);
    expect(requests.created, hasLength(1));
    final sent = requests.created.single;
    expect(sent['lat'], closeTo(-6.7766, 1e-4));
    expect(sent['lng'], closeTo(39.2250, 1e-4));
    expect(sent['contact_phone'], '0712 345 678');
    expect(sent['listing_type'], 'master');
    expect(sent['note'], 'Blue gate');

    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    expect(find.byType(RequestScreen), findsNothing);
    expect(find.byType(FeedScreen), findsOneWidget);
  });

  testWidgets('without a location fix the pin starts in Sinza', (tester) async {
    final requests = FakeLandlordRequestRepository();
    await tester.pumpWidget(
      testRouterApp(
        _router(),
        overrides: _overrides(
          storage: loggedIn(),
          requests: requests,
          location: FakeLocationService(error: const LocationUnavailable(LocationProblem.denied)),
        ),
      ),
    );
    await _openRequestScreen(tester);
    await _tapSubmit(tester);
    expect(requests.created.single['lat'], closeTo(sinzaCenter.latitude, 1e-4));
    expect(requests.created.single['lng'], closeTo(sinzaCenter.longitude, 1e-4));
  });

  testWidgets('rate limit shows a message and keeps the form open', (tester) async {
    final requests = FakeLandlordRequestRepository(
      createError: ApiException('request_rate_limited', 'too many', 429),
    );
    await tester.pumpWidget(
      testRouterApp(
        _router(),
        overrides: _overrides(storage: loggedIn(), requests: requests),
      ),
    );
    await _openRequestScreen(tester);
    await _tapSubmit(tester);
    expect(find.text('You have sent too many requests today. Please try again tomorrow.'), findsOneWidget);
    expect(find.byType(RequestScreen), findsOneWidget);
  });

  testWidgets('server-rejected phone shows a field error', (tester) async {
    final requests = FakeLandlordRequestRepository(createError: ApiException('invalid_phone', 'bad', 400));
    await tester.pumpWidget(
      testRouterApp(
        _router(),
        overrides: _overrides(storage: loggedIn(), requests: requests),
      ),
    );
    await _openRequestScreen(tester);
    await _tapSubmit(tester);
    expect(find.text('Enter a valid Tanzanian mobile number'), findsOneWidget);
  });

  testWidgets('My requests shows statuses and the rejection reason', (tester) async {
    final requests = FakeLandlordRequestRepository(
      items: [
        MyRequest.fromJson(myRequestJson(id: 3, status: 'assigned', note: 'Blue gate')),
        MyRequest.fromJson(myRequestJson(id: 2, status: 'rejected', rejectionReason: 'Landlord withdrew')),
        MyRequest.fromJson(myRequestJson(id: 1, status: 'approved', type: '')),
      ],
    );
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/my-requests'),
        overrides: _overrides(storage: loggedIn(), requests: requests),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Request #3'), findsOneWidget);
    expect(find.text('Assigned'), findsOneWidget);
    expect(find.text('Rejected'), findsOneWidget);
    expect(find.text('Approved'), findsOneWidget);
    expect(find.text('Reason: Landlord withdrew'), findsOneWidget);
    expect(find.text('Blue gate'), findsOneWidget);
  });

  testWidgets('My requests empty state, in Swahili', (tester) async {
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/my-requests'),
        overrides: _overrides(storage: loggedIn()),
        locale: const Locale('sw'),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Maombi yangu'), findsOneWidget);
    expect(find.textContaining('Bado hujatuma ombi lolote'), findsOneWidget);
  });

  testWidgets('Settings shows My requests only when logged in', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/settings'),
        overrides: [
          ..._overrides(storage: MemoryTokenStorage()),
          sharedPreferencesProvider.overrideWithValue(prefs),
        ],
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('settings-my-requests')), findsNothing);

    await tester.pumpWidget(const SizedBox());
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/settings'),
        overrides: [
          ..._overrides(storage: loggedIn()),
          sharedPreferencesProvider.overrideWithValue(prefs),
        ],
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('settings-my-requests')));
    await tester.pumpAndSettle();
    expect(find.byType(MyRequestsScreen), findsOneWidget);
  });
}
