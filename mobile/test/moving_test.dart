import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/location_service.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/core/widgets/pin_picker.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/moving/move_detail_screen.dart';
import 'package:dalali/features/moving/move_request_screen.dart';
import 'package:dalali/features/moving/moves_screen.dart';
import 'package:dalali/features/moving/moving_repository.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

GoRouter _router(String initial) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(
      path: '/services/moves',
      builder: (_, _) => const MovesScreen(),
      routes: [
        GoRoute(path: 'new', builder: (_, _) => const MoveRequestScreen()),
        GoRoute(
          path: ':id',
          builder: (_, s) => MoveDetailScreen(moveId: int.parse(s.pathParameters['id']!)),
        ),
      ],
    ),
  ],
);

Future<void> _open(
  WidgetTester tester,
  FakeMovingRepository moving, {
  String at = '/services/moves/new',
  Locale locale = const Locale('en'),
}) async {
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.5;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testRouterApp(
      _router(at),
      locale: locale,
      overrides: [
        tokenStorageProvider.overrideWithValue(
          MemoryTokenStorage(
            tokens: const Tokens(access: 'a', refresh: 'r'),
          ),
        ),
        authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: namedUser)),
        movingRepositoryProvider.overrideWithValue(moving),
        locationServiceProvider.overrideWithValue(FakeLocationService()),
        requestMapTileLayerProvider.overrideWithValue(const SizedBox.shrink()),
      ],
    ),
  );
  await tester.pumpAndSettle();
}

/// Drops the app so the poll and countdown timers are cancelled before the test ends.
Future<void> _close(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox());
  await tester.pump();
}

Future<void> _tap(WidgetTester tester, String key) async {
  final finder = find.byKey(ValueKey(key));
  await tester.scrollUntilVisible(finder, 200, scrollable: find.byType(Scrollable).first);
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('the form asks for truck, day and time before sending', (tester) async {
    final moving = FakeMovingRepository();
    await _open(tester, moving);
    await _tap(tester, 'move-submit');
    expect(moving.created, isEmpty);
    await tester.scrollUntilVisible(
      find.text('Choose a truck'),
      -200,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Choose a truck'), findsOneWidget);
    expect(find.text('Choose the day'), findsOneWidget);
    expect(find.text('Choose a time'), findsOneWidget);
    await _close(tester);
  });

  testWidgets('a complete form sends the request and opens it', (tester) async {
    final moving = FakeMovingRepository(destination: const {'lat': -6.7712, 'lng': 39.2201});
    await _open(tester, moving);
    expect(find.byKey(const ValueKey('move-destination-prefilled')), findsOneWidget);

    await _tap(tester, 'move-size-canter');
    await _tap(tester, 'move-date');
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    await _tap(tester, 'move-window-afternoon');
    await _tap(tester, 'move-helpers-plus');
    await _tap(tester, 'move-helpers-plus');
    await tester.enterText(find.byKey(const ValueKey('move-pickup-note')), 'Blue gate');
    await _tap(tester, 'move-submit');

    expect(moving.created, hasLength(1));
    final body = moving.created.single;
    expect(body['size'], 'canter');
    expect(body['window'], 'afternoon');
    expect(body['helpers'], 2);
    expect(body['pickup_note'], 'Blue gate');
    expect(body['destination'], {'lat': -6.7712, 'lng': 39.2201});
    final tomorrow = DateTime.now().toUtc().add(const Duration(hours: 3, days: 1));
    expect(body['move_date'], startsWith('${tomorrow.year}-'));
    expect(find.byType(MoveDetailScreen), findsOneWidget);
    expect(find.byKey(const ValueKey('move-waiting-quote')), findsOneWidget);
    await _close(tester);
  });

  testWidgets('without a closed deal the destination is not pre-filled', (tester) async {
    await _open(tester, FakeMovingRepository());
    expect(find.byKey(const ValueKey('move-destination-prefilled')), findsNothing);
    await _close(tester);
  });

  testWidgets('quote → pay → booked shows the mover', (tester) async {
    final moving = FakeMovingRepository(moves: [quotedMoveJson()]);
    await _open(tester, moving, at: '/services/moves/4');
    expect(find.text('TSh 80,000'), findsOneWidget);
    expect(find.byKey(const ValueKey('move-quote-expiry')), findsOneWidget);
    expect(find.textContaining('Expires in 4 h'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('move-pay')));
    await tester.pumpAndSettle();
    expect(find.text('Pay for the truck'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('bill-pay-submit')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(moving.payments.single, (4, 'mixx', namedUser.phone));
    expect(find.byKey(const ValueKey('move-paying')), findsOneWidget);

    moving.settle(4);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.byKey(const ValueKey('move-booked')), findsOneWidget);
    expect(find.text('Juma Movers'), findsOneWidget);
    expect(find.textContaining('+255765000111'), findsOneWidget);
    expect(find.byKey(const ValueKey('move-cancel')), findsOneWidget);
    await _close(tester);
  });

  testWidgets('a failed payment keeps the quote payable', (tester) async {
    final moving = FakeMovingRepository(moves: [quotedMoveJson()]);
    await _open(tester, moving, at: '/services/moves/4');
    await tester.tap(find.byKey(const ValueKey('move-pay')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('bill-pay-submit')));
    await tester.pump(const Duration(milliseconds: 100));
    moving.settle(4, ok: false);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.byKey(const ValueKey('move-payment-failed')), findsOneWidget);
    expect(tester.widget<FilledButton>(find.byKey(const ValueKey('move-pay'))).onPressed, isNotNull);
    await _close(tester);
  });

  testWidgets('cancel is hidden within the cut-off', (tester) async {
    final moving = FakeMovingRepository(
      moves: [
        moveJson(
          status: 'booked',
          price: 80000,
          mover: {'name': 'Juma Movers', 'phone': '+255765000111'},
          payment: {'id': 9, 'status': 'succeeded', 'provider': 'mpesa', 'payer_phone_masked': '•••• 678'},
        ),
      ],
    );
    await _open(tester, moving, at: '/services/moves/4');
    expect(find.byKey(const ValueKey('move-cancel')), findsNothing);
    expect(find.byKey(const ValueKey('move-withdraw')), findsNothing);
    expect(find.byKey(const ValueKey('move-cancel-too-late')), findsOneWidget);
    await _close(tester);
  });

  testWidgets('a booked move cancelled before the cut-off shows the refund', (tester) async {
    final moving = FakeMovingRepository(
      moves: [
        moveJson(
          status: 'booked',
          price: 80000,
          canCancel: true,
          mover: {'name': 'Juma Movers', 'phone': '+255765000111'},
          payment: {'id': 9, 'status': 'succeeded', 'provider': 'mpesa', 'payer_phone_masked': '•••• 678'},
        ),
      ],
    );
    await _open(tester, moving, at: '/services/moves/4');
    await _tap(tester, 'move-cancel');
    expect(find.text('Cancel this move? You will get a full refund.'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('move-cancel-confirm')));
    await tester.pumpAndSettle();
    expect(moving.cancelled, [4]);
    expect(find.byKey(const ValueKey('move-cancelled')), findsOneWidget);
    expect(find.byKey(const ValueKey('move-refund')), findsOneWidget);
    await _close(tester);
  });

  testWidgets('a request waiting for a quote can be withdrawn', (tester) async {
    final moving = FakeMovingRepository(moves: [moveJson()]);
    await _open(tester, moving, at: '/services/moves/4');
    expect(find.byKey(const ValueKey('move-waiting-quote')), findsOneWidget);
    await _tap(tester, 'move-withdraw');
    await tester.tap(find.byKey(const ValueKey('move-cancel-confirm')));
    await tester.pumpAndSettle();
    expect(moving.cancelled, [4]);
    expect(find.byKey(const ValueKey('move-cancelled')), findsOneWidget);
    await _close(tester);
  });

  testWidgets('an expired quote offers to ask again', (tester) async {
    final moving = FakeMovingRepository(moves: [moveJson(status: 'quote_expired', price: 80000)]);
    await _open(tester, moving, at: '/services/moves/4');
    expect(find.byKey(const ValueKey('move-expired')), findsOneWidget);
    expect(find.byKey(const ValueKey('move-pay')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('move-ask-again')));
    await tester.pumpAndSettle();
    expect(find.byType(MoveRequestScreen), findsOneWidget);
    await _close(tester);
  });

  testWidgets('pay errors are shown', (tester) async {
    final moving = FakeMovingRepository(moves: [quotedMoveJson()])
      ..payError = ApiException('quote_expired', null, 409);
    await _open(tester, moving, at: '/services/moves/4');
    await tester.tap(find.byKey(const ValueKey('move-pay')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('bill-pay-submit')));
    await tester.pumpAndSettle();
    expect(find.text('This quote has expired. Ask for a new one.'), findsOneWidget);
    await _close(tester);
  });

  testWidgets('My moves lists moves with their status', (tester) async {
    final moving = FakeMovingRepository(moves: [moveJson(), quotedMoveJson(id: 5)]);
    await _open(tester, moving, at: '/services/moves');
    expect(find.byKey(const ValueKey('move-4')), findsOneWidget);
    expect(find.byKey(const ValueKey('move-status-quoted')), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('move-5')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('move-quote')), findsOneWidget);
    await _close(tester);
  });

  testWidgets('Swahili labels', (tester) async {
    await _open(
      tester,
      FakeMovingRepository(moves: [moveJson()]),
      at: '/services/moves/4',
      locale: const Locale('sw'),
    );
    expect(find.text('Inasubiri bei'), findsOneWidget);
    expect(find.text('Futa ombi'), findsOneWidget);
    await _close(tester);
  });
}
