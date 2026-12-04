import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/formatters.dart';
import 'package:dalali/core/preferences.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/listings/detail_screen.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/features/settings/settings_screen.dart';
import 'package:dalali/features/viewings/book_button.dart';
import 'package:dalali/features/viewings/models.dart';
import 'package:dalali/features/viewings/my_viewings_screen.dart';
import 'package:dalali/features/viewings/payment_wait_screen.dart';
import 'package:dalali/features/viewings/slot_picker_screen.dart';
import 'package:dalali/features/viewings/viewing_detail_screen.dart';
import 'package:dalali/features/viewings/viewings_repository.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

MemoryTokenStorage loggedIn() => MemoryTokenStorage(
  tokens: const Tokens(access: 'a', refresh: 'r'),
);

GoRouter _router({
  String initial = '/listing/1',
  bool loginSucceeds = false,
}) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
    GoRoute(
      path: '/listing/:id',
      builder: (_, state) => ListingDetailScreen(
        listingId: int.parse(state.pathParameters['id']!),
        showMap: false,
      ),
    ),
    GoRoute(
      path: '/listing/:id/book',
      builder: (_, state) =>
          SlotPickerScreen(listingId: int.parse(state.pathParameters['id']!)),
    ),
    GoRoute(path: '/my-viewings', builder: (_, _) => const MyViewingsScreen()),
    GoRoute(
      path: '/viewing/:id/pay',
      builder: (_, state) => PaymentWaitScreen(
        viewingId: int.parse(state.pathParameters['id']!),
      ),
    ),
    GoRoute(
      path: '/viewing/:id',
      builder: (_, state) => ViewingDetailScreen(
        viewingId: int.parse(state.pathParameters['id']!),
      ),
    ),
    GoRoute(
      path: '/login',
      builder: (context, _) => Scaffold(
        body: TextButton(
          onPressed: () => context.pop(loginSucceeds),
          child: const Text('finish login'),
        ),
      ),
    ),
  ],
);

List _overrides({
  required TokenStorage storage,
  FakeViewingsRepository? viewings,
  FakeAuthRepository? auth,
  bool plugged = true,
}) => [
  tokenStorageProvider.overrideWithValue(storage),
  authRepositoryProvider.overrideWithValue(
    auth ?? FakeAuthRepository(user: namedUser),
  ),
  listingsRepositoryProvider.overrideWithValue(
    FakeListingsRepository(detail: ListingDetail.fromJson(detailJson())),
  ),
  viewingsRepositoryProvider.overrideWithValue(
    viewings ?? FakeViewingsRepository(),
  ),
  viewingMapTileLayerProvider.overrideWithValue(const SizedBox.shrink()),
  if (plugged)
    detailBottomActionProvider.overrideWithValue(
      (listing) => BookViewingButton(listing: listing),
    ),
];

final _book = find.byKey(const ValueKey('book-viewing'));

MyViewing _viewing({
  int id = 31,
  String status = 'confirmed',
  bool canCancel = true,
  bool revealed = false,
}) => MyViewing.fromJson(
  viewingJson(id: id, status: status, canCancel: canCancel, revealed: revealed),
);

void main() {
  testWidgets('listing detail shows "Book a viewing" only when plugged in', (
    tester,
  ) async {
    await tester.pumpWidget(
      testRouterApp(_router(), overrides: _overrides(storage: loggedIn())),
    );
    await tester.pumpAndSettle();
    expect(_book, findsOneWidget);
    expect(find.text('Book a viewing'), findsOneWidget);

    await tester.pumpWidget(const SizedBox());
    await tester.pumpWidget(
      testRouterApp(
        _router(),
        overrides: _overrides(storage: loggedIn(), plugged: false),
      ),
    );
    await tester.pumpAndSettle();
    expect(_book, findsNothing);
  });

  testWidgets('anonymous user cancelling login stays on the listing', (
    tester,
  ) async {
    await tester.pumpWidget(
      testRouterApp(
        _router(),
        overrides: _overrides(storage: MemoryTokenStorage()),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(_book);
    await tester.pumpAndSettle();
    await tester.tap(find.text('finish login'));
    await tester.pumpAndSettle();
    expect(find.byType(SlotPickerScreen), findsNothing);
    expect(find.byType(ListingDetailScreen), findsOneWidget);
  });

  testWidgets(
    'after login a user without a name is asked for it, then sees the slots',
    (tester) async {
      final auth = FakeAuthRepository();
      await tester.pumpWidget(
        testRouterApp(
          _router(loginSucceeds: true),
          overrides: _overrides(storage: MemoryTokenStorage(), auth: auth),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(_book);
      await tester.pumpAndSettle();
      await tester.tap(find.text('finish login'));
      await tester.pumpAndSettle();

      expect(find.text('Your name'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('viewing-name-save')));
      await tester.pumpAndSettle();
      expect(
        find.text('Enter your full name to book a viewing.'),
        findsOneWidget,
      );

      await tester.enterText(
        find.byKey(const ValueKey('viewing-name-field')),
        'Asha Mwinyi',
      );
      await tester.tap(find.byKey(const ValueKey('viewing-name-save')));
      await tester.pumpAndSettle();
      expect(auth.updatedNames, ['Asha Mwinyi']);
      expect(find.byType(SlotPickerScreen), findsOneWidget);
    },
  );

  testWidgets('picks a day and a slot, pays the deposit and opens the viewing', (
    tester,
  ) async {
    final viewings = FakeViewingsRepository();
    await tester.pumpWidget(
      testRouterApp(
        _router(),
        overrides: _overrides(storage: loggedIn(), viewings: viewings),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(_book);
    await tester.pumpAndSettle();

    expect(find.text('Choose a viewing time'), findsOneWidget);
    expect(find.text('Mon, Dec 7'), findsOneWidget);
    expect(find.text('09:00'), findsOneWidget);
    expect(find.text('Pick a time'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('slot-day-2026-12-08')));
    await tester.pumpAndSettle();
    expect(find.text('09:00'), findsNothing);
    await tester.tap(find.text('15:00'));
    await tester.pumpAndSettle();
    expect(find.text('Book Tue, Dec 8 · 15:00'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('slot-book')));
    await tester.pumpAndSettle();
    expect(find.text('Pay the viewing deposit'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('pay-submit')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(viewings.booked, [(1, '2026-12-08T15:00:00+03:00')]);
    expect(find.byType(PaymentWaitScreen), findsOneWidget);

    viewings.settle(101);
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();
    expect(find.byType(ViewingDetailScreen), findsOneWidget);
    expect(find.text('Deposit held: TSh 5,000'), findsOneWidget);
  });

  testWidgets('a slot taken meanwhile shows a message and reloads the slots', (
    tester,
  ) async {
    final viewings = FakeViewingsRepository()
      ..bookError = ApiException('slot_taken', 'taken', 409);
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/listing/1/book'),
        overrides: _overrides(storage: loggedIn(), viewings: viewings),
      ),
    );
    await tester.pumpAndSettle();
    expect(viewings.slotCalls, 1);
    await tester.tap(find.text('10:00'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('slot-book')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('pay-submit')));
    await tester.pumpAndSettle();
    expect(
      find.text('Someone just booked that time. Pick another one.'),
      findsOneWidget,
    );
    expect(viewings.slotCalls, 2);
    expect(viewings.booked, isEmpty);
    expect(find.text('Pick a time'), findsOneWidget);
  });

  testWidgets('shows an empty state when no slots are available', (
    tester,
  ) async {
    final viewings = FakeViewingsRepository(days: []);
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/listing/1/book'),
        overrides: _overrides(storage: loggedIn(), viewings: viewings),
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.text('No viewing times are available right now. Check again later.'),
      findsOneWidget,
    );
    final button = tester.widget<FilledButton>(
      find.byKey(const ValueKey('slot-book')),
    );
    expect(button.onPressed, isNull);
  });

  testWidgets('My viewings lists upcoming and past with statuses', (
    tester,
  ) async {
    final viewings = FakeViewingsRepository(
      upcoming: [_viewing(id: 1)],
      past: [
        _viewing(id: 2, status: 'cancelled_staff'),
        _viewing(id: 3, status: 'no_show'),
      ],
    );
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/my-viewings'),
        overrides: _overrides(storage: loggedIn(), viewings: viewings),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Upcoming'), findsOneWidget);
    expect(find.text('Past'), findsOneWidget);
    expect(find.text('Confirmed'), findsOneWidget);
    expect(find.text('Cancelled by Dalali'), findsOneWidget);
    expect(find.text('Missed'), findsOneWidget);
  });

  testWidgets('cancelling a viewing from its detail screen', (tester) async {
    final viewings = FakeViewingsRepository(upcoming: [_viewing(id: 1)]);
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/my-viewings'),
        overrides: _overrides(storage: loggedIn(), viewings: viewings),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('my-viewing-1')));
    await tester.pumpAndSettle();
    expect(
      find.byKey(const ValueKey('viewing-location-later')),
      findsOneWidget,
    );
    expect(find.byKey(const ValueKey('viewing-exact-map')), findsNothing);

    await tester.tap(find.byKey(const ValueKey('viewing-cancel')));
    await tester.pumpAndSettle();
    expect(
      find.text('Cancel this viewing? The landlord will be told.'),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const ValueKey('viewing-cancel-confirm')));
    await tester.pumpAndSettle();
    expect(viewings.cancelled, [1]);
    expect(find.text('Viewing cancelled.'), findsOneWidget);
    expect(find.text('Cancelled'), findsOneWidget);
    expect(find.byKey(const ValueKey('viewing-cancel')), findsNothing);
  });

  testWidgets('inside the cut-off there is no cancel button', (tester) async {
    final viewings = FakeViewingsRepository(
      upcoming: [_viewing(id: 1, canCancel: false)],
    );
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/viewing/1'),
        overrides: _overrides(storage: loggedIn(), viewings: viewings),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('viewing-cancel')), findsNothing);
    expect(find.byKey(const ValueKey('viewing-late-change')), findsOneWidget);
  });

  testWidgets('the exact pin shows on the viewing day', (tester) async {
    final viewings = FakeViewingsRepository(
      upcoming: [_viewing(id: 1, revealed: true)],
    );
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/viewing/1'),
        overrides: _overrides(storage: loggedIn(), viewings: viewings),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Exact location'), findsOneWidget);
    expect(find.byKey(const ValueKey('viewing-exact-map')), findsOneWidget);
    expect(find.byKey(const ValueKey('viewing-location-later')), findsNothing);
  });

  testWidgets('Settings shows My viewings only when logged in', (tester) async {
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
    expect(find.byKey(const ValueKey('settings-my-viewings')), findsNothing);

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
    await tester.tap(find.byKey(const ValueKey('settings-my-viewings')));
    await tester.pumpAndSettle();
    expect(find.byType(MyViewingsScreen), findsOneWidget);
    expect(
      find.text('No viewings yet. Open a room and tap “Book a viewing”.'),
      findsOneWidget,
    );
  });

  testWidgets('Swahili strings', (tester) async {
    await tester.pumpWidget(
      testRouterApp(
        _router(initial: '/listing/1/book'),
        overrides: _overrides(storage: loggedIn()),
        locale: const Locale('sw'),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Chagua muda wa kuangalia'), findsOneWidget);
    expect(find.text('Chagua muda'), findsOneWidget);
  });

  test(
    'times are shown in Dar es Salaam time whatever the device timezone',
    () {
      final utc = DateTime.parse(
        '2026-12-07T21:30:00Z',
      ); // 00:30 next day in Dar es Salaam
      expect(formatSlotTime(utc, 'en'), '00:30');
      expect(formatSlotDay(utc, 'en'), 'Tue, Dec 8');
    },
  );
}
