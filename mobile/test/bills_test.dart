import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/bills/bill_history_screen.dart';
import 'package:dalali/features/bills/bill_pay_screen.dart';
import 'package:dalali/features/bills/bill_wait_screen.dart';
import 'package:dalali/features/bills/bills_repository.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

GoRouter _router(String initial) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(
      path: '/services/bills',
      builder: (_, _) => const BillPayScreen(),
      routes: [
        GoRoute(path: 'history', builder: (_, _) => const BillHistoryScreen()),
        GoRoute(
          path: ':id',
          builder: (_, s) => BillWaitScreen(purchaseId: int.parse(s.pathParameters['id']!)),
        ),
      ],
    ),
  ],
);

Future<void> _open(
  WidgetTester tester,
  FakeBillsRepository bills, {
  String at = '/services/bills',
  Locale locale = const Locale('en'),
  bool settle = true,
}) async {
  await tester.pumpWidget(
    testRouterApp(
      _router(at),
      locale: locale,
      overrides: [
        tokenStorageProvider.overrideWithValue(
          MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r')),
        ),
        authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: namedUser)),
        billsRepositoryProvider.overrideWithValue(bills),
      ],
    ),
  );
  if (settle) {
    await tester.pumpAndSettle();
  } else {
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
  }
}

/// Drops the app so the 3 s poll timer is cancelled before the test ends.
Future<void> _close(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox());
  await tester.pump();
}

Future<void> _lookUp(WidgetTester tester, String number) async {
  await tester.enterText(find.byKey(const ValueKey('bill-number')), number);
  await tester.tap(find.byKey(const ValueKey('bill-lookup')));
  await tester.pumpAndSettle();
}

FilledButton _payButton(WidgetTester tester) =>
    tester.widget<FilledButton>(find.byKey(const ValueKey('bill-pay')));

void main() {
  testWidgets('a meter the provider does not know shows an error', (tester) async {
    final bills = FakeBillsRepository(lookupError: ApiException('account_not_found', null, 404));
    await _open(tester, bills);
    await _lookUp(tester, '00001234567');
    expect(find.text("We couldn't find that meter or account."), findsOneWidget);
    expect(find.byKey(const ValueKey('bill-amount')), findsNothing);
    expect(_payButton(tester).onPressed, isNull);
  });

  testWidgets('LUKU amount must be in range; fee and total are shown', (tester) async {
    await _open(tester, FakeBillsRepository());
    await _lookUp(tester, '01234567890');
    expect(find.text('Name: ASHA MWINYI'), findsOneWidget);
    expect(find.text('From TSh 1,000 to TSh 500,000'), findsOneWidget);

    await tester.enterText(find.byKey(const ValueKey('bill-amount')), '500');
    await tester.pump();
    expect(find.text('Enter an amount within the allowed range.'), findsOneWidget);
    expect(_payButton(tester).onPressed, isNull);

    await tester.enterText(find.byKey(const ValueKey('bill-amount')), '10000');
    await tester.pump();
    expect(find.text('Enter an amount within the allowed range.'), findsNothing);
    expect(find.text('TSh 500'), findsOneWidget);
    expect(find.text('Pay TSh 10,500'), findsOneWidget);
    expect(_payButton(tester).onPressed, isNotNull);
  });

  testWidgets('DAWASA pre-fills the outstanding bill and refuses a zero bill', (tester) async {
    final bills = FakeBillsRepository(outstanding: 23500);
    await _open(tester, bills);
    await tester.tap(find.byKey(const ValueKey('bill-kind-dawasa')));
    await tester.pumpAndSettle();
    expect(find.text('Account number'), findsOneWidget);
    await _lookUp(tester, '4455667');
    expect(find.text('Bill due: TSh 23,500'), findsOneWidget);
    expect(find.text('Pay TSh 24,000'), findsOneWidget);

    await tester.enterText(find.byKey(const ValueKey('bill-amount')), '30000');
    await tester.pump();
    expect(_payButton(tester).onPressed, isNull);

    bills.outstanding = 0;
    await _lookUp(tester, '4455667');
    expect(find.byKey(const ValueKey('bill-nothing-to-pay')), findsOneWidget);
    expect(_payButton(tester).onPressed, isNull);
  });

  testWidgets('pay, wait, then the token shows in groups of 4 and can be saved', (tester) async {
    final bills = FakeBillsRepository();
    await _open(tester, bills);
    await _lookUp(tester, '0123 4567 890');
    await tester.enterText(find.byKey(const ValueKey('bill-amount')), '10000');
    await tester.pump();
    await tester.tap(find.byKey(const ValueKey('bill-pay')));
    await tester.pumpAndSettle();

    // The wallet is guessed from the tenant's number (+255 71… → Mixx).
    expect(find.text('Total: TSh 10,500'), findsOneWidget);
    final mixx = tester.widget<ChoiceChip>(find.byKey(const ValueKey('bill-wallet-mixx')));
    expect(mixx.selected, isTrue);
    await tester.tap(find.byKey(const ValueKey('bill-wallet-mpesa')));
    await tester.enterText(find.byKey(const ValueKey('bill-pay-phone')), '0754000111');
    await tester.tap(find.byKey(const ValueKey('bill-pay-submit')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    expect(bills.bought.single, ('luku', '01234567890', 10000, 'mpesa', '0754000111'));
    expect(find.byKey(const ValueKey('bill-wait-wallet')), findsOneWidget);
    expect(find.text('Approve the payment of TSh 10,500 on your phone.'), findsOneWidget);

    bills.settle(31);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.byKey(const ValueKey('bill-delivered')), findsOneWidget);
    expect(find.text('1234 5678 9012 3456 7890'), findsOneWidget);
    expect(find.text('28.4 units'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('bill-save-number')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('bill-nickname')), 'Nyumbani');
    await tester.tap(find.byKey(const ValueKey('bill-nickname-save')));
    await tester.pumpAndSettle();
    expect(bills.saved.single, ('luku', '01234567890', 'Nyumbani'));
    expect(find.byKey(const ValueKey('bill-save-number')), findsNothing);
    await _close(tester);
  });

  testWidgets('a saved meter fills the number and looks it up', (tester) async {
    final bills = FakeBillsRepository(accounts: [savedAccountJson()]);
    await _open(tester, bills);
    await tester.tap(find.byKey(const ValueKey('bill-saved-3')));
    await tester.pumpAndSettle();
    expect(find.text('01234567890'), findsOneWidget);
    expect(find.byKey(const ValueKey('bill-found')), findsOneWidget);
  });

  testWidgets('a failed payment can be paid again', (tester) async {
    final bills = FakeBillsRepository(purchases: [billPurchaseJson(id: 31, status: 'payment_failed')]);
    await _open(tester, bills, at: '/services/bills/31');
    expect(find.byKey(const ValueKey('bill-payment-failed')), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('bill-pay-again')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('bill-pay-submit')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(bills.payments.single.$1, 31);
    expect(find.byKey(const ValueKey('bill-wait-wallet')), findsOneWidget);
    await _close(tester);
  });

  testWidgets('a refund in progress says the total is coming back', (tester) async {
    final bills = FakeBillsRepository(purchases: [billPurchaseJson(id: 31, status: 'refund_in_progress')]);
    await _open(tester, bills, at: '/services/bills/31', settle: false);
    expect(find.byKey(const ValueKey('bill-refund-in-progress')), findsOneWidget);
    expect(
      find.text("We couldn't complete your purchase. Your TSh 10,500 is being refunded."),
      findsOneWidget,
    );
    await _close(tester);
  });

  testWidgets('a DAWASA payment shows its receipt in Swahili', (tester) async {
    final bills = FakeBillsRepository(
      purchases: [billPurchaseJson(id: 31, kind: 'dawasa', number: '4455667', status: 'delivered', receipt: 'DW-1')],
    );
    await _open(tester, bills, at: '/services/bills/31', locale: const Locale('sw'));
    expect(find.text('Bili ya maji imelipwa'), findsOneWidget);
    expect(find.text('Risiti: DW-1'), findsOneWidget);
    expect(find.byKey(const ValueKey('bill-token')), findsNothing);
  });

  testWidgets('history lists purchases with their status', (tester) async {
    final bills = FakeBillsRepository(
      purchases: [
        billPurchaseJson(id: 31, status: 'delivered', token: '12345678901234567890'),
        billPurchaseJson(id: 32, kind: 'dawasa', number: '4455667', amount: 5000, status: 'refunded'),
      ],
    );
    await _open(tester, bills, at: '/services/bills/history');
    expect(find.byKey(const ValueKey('bill-purchase-31')), findsOneWidget);
    expect(find.byKey(const ValueKey('bill-purchase-32')), findsOneWidget);
    expect(find.byKey(const ValueKey('bill-status-delivered')), findsOneWidget);
    expect(find.byKey(const ValueKey('bill-status-refunded')), findsOneWidget);
    expect(find.text('DAWASA water · TSh 5,000'), findsOneWidget);
  });

  testWidgets('history is empty before the first payment', (tester) async {
    await _open(tester, FakeBillsRepository(), at: '/services/bills/history');
    expect(find.byKey(const ValueKey('bill-history-empty')), findsOneWidget);
  });
}
