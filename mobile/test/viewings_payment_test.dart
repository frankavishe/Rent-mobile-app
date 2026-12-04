import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/auth/models.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/features/viewings/labels.dart';
import 'package:dalali/features/viewings/models.dart';
import 'package:dalali/features/viewings/my_viewings_screen.dart';
import 'package:dalali/features/viewings/pay_sheet.dart';
import 'package:dalali/features/viewings/payment_wait_screen.dart';
import 'package:dalali/features/viewings/slot_picker_screen.dart';
import 'package:dalali/features/viewings/viewing_detail_screen.dart';
import 'package:dalali/features/viewings/viewings_repository.dart';
import 'package:dalali/features/viewings/wallets.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

GoRouter _router(String initial) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(
      path: '/listing/:id/book',
      builder: (_, state) =>
          SlotPickerScreen(listingId: int.parse(state.pathParameters['id']!)),
    ),
    GoRoute(path: '/my-viewings', builder: (_, _) => const MyViewingsScreen()),
    GoRoute(
      path: '/viewing/:id',
      builder: (_, state) => ViewingDetailScreen(
        viewingId: int.parse(state.pathParameters['id']!),
      ),
    ),
    GoRoute(
      path: '/viewing/:id/pay',
      builder: (_, state) => PaymentWaitScreen(
        viewingId: int.parse(state.pathParameters['id']!),
      ),
    ),
  ],
);

List _overrides(FakeViewingsRepository viewings, {AppUser user = namedUser}) => [
  tokenStorageProvider.overrideWithValue(
    MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r')),
  ),
  authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: user)),
  listingsRepositoryProvider.overrideWithValue(
    FakeListingsRepository(detail: ListingDetail.fromJson(detailJson())),
  ),
  viewingsRepositoryProvider.overrideWithValue(viewings),
  viewingMapTileLayerProvider.overrideWithValue(const SizedBox.shrink()),
];

Future<void> _openPaySheet(WidgetTester tester, FakeViewingsRepository viewings,
    {AppUser user = namedUser}) async {
  await tester.pumpWidget(
    testRouterApp(_router('/listing/1/book'), overrides: _overrides(viewings, user: user)),
  );
  await tester.pumpAndSettle();
  await tester.tap(find.text('10:00'));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(const ValueKey('slot-book')));
  await tester.pumpAndSettle();
}

ChoiceChip _chip(WidgetTester tester, String wallet) =>
    tester.widget<ChoiceChip>(find.byKey(ValueKey('pay-wallet-$wallet')));

void main() {
  group('guessWallet', () {
    test('maps prefixes in every format', () {
      expect(guessWallet('0754123456'), WalletProvider.mpesa);
      expect(guessWallet('+255 768 123 456'), WalletProvider.mpesa);
      expect(guessWallet('255688123456'), WalletProvider.airtel);
      expect(guessWallet('0784123456'), WalletProvider.airtel);
      expect(guessWallet('0712345678'), WalletProvider.mixx);
      expect(guessWallet('0652345678'), WalletProvider.mixx);
      expect(guessWallet('0622345678'), isNull);
      expect(guessWallet(''), isNull);
    });

    test('isTzMobile', () {
      expect(isTzMobile('0754123456'), isTrue);
      expect(isTzMobile('+255754123456'), isTrue);
      expect(isTzMobile('12345'), isFalse);
      expect(isTzMobile('0554123456'), isFalse);
    });
  });

  test('an unknown booking status never reads as confirmed', () {
    expect(ViewingStatus.fromApi('something_new'), ViewingStatus.expired);
    expect(ViewingStatus.fromApi('awaiting_payment'), ViewingStatus.awaitingPayment);
  });

  testWidgets('pay sheet shows the amount and pre-selects the wallet from the login phone', (
    tester,
  ) async {
    final viewings = FakeViewingsRepository()..depositAmountTsh = 7000;
    await _openPaySheet(tester, viewings);
    expect(find.text('Deposit: TSh 7,000'), findsOneWidget);
    expect(find.text('Pay TSh 7,000'), findsOneWidget);
    // namedUser's phone is +255712…, a Mixx by Yas number.
    expect(_chip(tester, 'mixx').selected, isTrue);
    expect(_chip(tester, 'mpesa').selected, isFalse);

    await tester.enterText(find.byKey(const ValueKey('pay-phone')), '0754123456');
    await tester.pump();
    expect(_chip(tester, 'mpesa').selected, isTrue);
  });

  testWidgets('paying books with the chosen wallet and phone', (tester) async {
    final viewings = FakeViewingsRepository();
    await _openPaySheet(tester, viewings);
    await tester.tap(find.byKey(const ValueKey('pay-wallet-airtel')));
    await tester.enterText(find.byKey(const ValueKey('pay-phone')), '0754123456');
    await tester.pump();
    // A wallet picked by hand is not overridden by the number's prefix.
    expect(_chip(tester, 'airtel').selected, isTrue);
    await tester.tap(find.byKey(const ValueKey('pay-submit')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(viewings.payments, [(WalletProvider.airtel, '0754123456')]);
    expect(find.byKey(const ValueKey('payment-waiting')), findsOneWidget);
    expect(find.textContaining('enter your PIN to pay TSh 5,000'), findsOneWidget);
    expect(find.textContaining('Time left: 09:'), findsOneWidget);

    viewings.settle(101);
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();
    expect(find.byType(ViewingDetailScreen), findsOneWidget);
    expect(find.text('Confirmed'), findsOneWidget);
  });

  testWidgets('an invalid phone is refused before booking', (tester) async {
    final viewings = FakeViewingsRepository();
    await _openPaySheet(tester, viewings);
    await tester.enterText(find.byKey(const ValueKey('pay-phone')), '12345');
    await tester.tap(find.byKey(const ValueKey('pay-submit')));
    await tester.pumpAndSettle();
    expect(find.text('Enter a Tanzanian mobile number.'), findsOneWidget);
    expect(viewings.booked, isEmpty);
  });

  testWidgets('a failed payment offers to pick another time', (tester) async {
    final viewings = FakeViewingsRepository();
    await _openPaySheet(tester, viewings);
    await tester.tap(find.byKey(const ValueKey('pay-submit')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    viewings.settle(101, ok: false);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump();
    expect(find.byKey(const ValueKey('payment-failed')), findsOneWidget);
    expect(find.text('Payment not completed'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('payment-pick-another')));
    await tester.pumpAndSettle();
    expect(find.byType(SlotPickerScreen), findsOneWidget);
  });

  testWidgets('payment errors are explained', (tester) async {
    final viewings = FakeViewingsRepository()
      ..bookError = ApiException('payment_unavailable', 'down', 503);
    await _openPaySheet(tester, viewings);
    await tester.tap(find.byKey(const ValueKey('pay-submit')));
    await tester.pumpAndSettle();
    expect(
      find.text('The payment service is unavailable. Please try again shortly.'),
      findsOneWidget,
    );
    expect(find.byType(SlotPickerScreen), findsOneWidget);
  });

  testWidgets('a dismissed pay sheet books nothing', (tester) async {
    final viewings = FakeViewingsRepository();
    await _openPaySheet(tester, viewings);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    expect(viewings.booked, isEmpty);
    expect(find.byType(PaySheet), findsNothing);
  });

  group('deposit status', () {
    MyViewing viewing({
      int id = 31,
      String status = 'confirmed',
      bool canCancel = true,
      String deposit = 'held',
    }) => MyViewing.fromJson(
      viewingJson(
        id: id,
        status: status,
        canCancel: canCancel,
        deposit: depositSummaryJson(status: deposit),
      ),
    );

    testWidgets('held deposit before the cut-off: cancel for a full refund', (
      tester,
    ) async {
      final viewings = FakeViewingsRepository(upcoming: [viewing()]);
      await tester.pumpWidget(
        testRouterApp(_router('/viewing/31'), overrides: _overrides(viewings)),
      );
      await tester.pumpAndSettle();
      expect(find.text('Deposit held'), findsOneWidget);
      expect(find.text('Deposit held: TSh 5,000'), findsOneWidget);
      expect(
        find.text('Cancel now and you get the full deposit back.'),
        findsOneWidget,
      );
    });

    testWidgets('held deposit inside the cut-off: attend to get it back', (
      tester,
    ) async {
      final viewings = FakeViewingsRepository(
        upcoming: [viewing(canCancel: false)],
      );
      await tester.pumpWidget(
        testRouterApp(_router('/viewing/31'), overrides: _overrides(viewings)),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('deposit-rule')), findsOneWidget);
      expect(find.textContaining("If you don't show up, you lose it."), findsOneWidget);
    });

    testWidgets('My viewings shows each deposit status', (tester) async {
      final viewings = FakeViewingsRepository(
        upcoming: [viewing()],
        past: [
          viewing(id: 32, status: 'cancelled_tenant', deposit: 'refund_in_progress'),
          viewing(id: 33, status: 'no_show', deposit: 'forfeited'),
          viewing(id: 34, status: 'attended', deposit: 'credited'),
          MyViewing.fromJson(viewingJson(id: 35, status: 'attended')),
        ],
      );
      await tester.pumpWidget(
        testRouterApp(_router('/my-viewings'), overrides: _overrides(viewings)),
      );
      await tester.pumpAndSettle();
      expect(find.text('Deposit held'), findsOneWidget);
      expect(find.text('Refund in progress'), findsOneWidget);
      expect(find.text('Deposit lost'), findsOneWidget);
      await tester.scrollUntilVisible(find.text('Credited to rent'), 200);
      expect(find.text('Credited to rent'), findsOneWidget);
      expect(find.byType(DepositStatusChip), findsNWidgets(4));
    });

    testWidgets('an unpaid booking offers to continue the payment', (
      tester,
    ) async {
      final viewings = FakeViewingsRepository(
        upcoming: [viewing(status: 'awaiting_payment', deposit: 'awaiting_payment')],
      );
      await tester.pumpWidget(
        testRouterApp(_router('/viewing/31'), overrides: _overrides(viewings)),
      );
      await tester.pumpAndSettle();
      expect(find.text('Awaiting payment'), findsOneWidget);
      expect(find.byKey(const ValueKey('viewing-continue-payment')), findsOneWidget);
    });
  });
}
