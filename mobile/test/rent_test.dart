import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/deals/deals_providers.dart';
import 'package:dalali/features/deals/deals_repository.dart';
import 'package:dalali/features/deals/models.dart';
import 'package:dalali/features/deals/my_home_screen.dart';
import 'package:dalali/features/rent/rent_payment_wait_screen.dart';
import 'package:dalali/features/rent/rent_repository.dart';
import 'package:dalali/features/rent/rent_section.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

GoRouter _router() => GoRouter(
  initialLocation: '/my-home',
  routes: [
    GoRoute(path: '/my-home', builder: (_, _) => const MyHomeScreen()),
    GoRoute(
      path: '/rent/pay/:paymentId',
      builder: (_, s) => RentPaymentWaitScreen(paymentId: int.parse(s.pathParameters['paymentId']!)),
    ),
  ],
);

Future<void> _open(
  WidgetTester tester,
  FakeRentRepository rent, {
  FakeDealsRepository? deals,
  Locale locale = const Locale('en'),
}) async {
  await tester.pumpWidget(
    testRouterApp(
      _router(),
      locale: locale,
      overrides: [
        tokenStorageProvider.overrideWithValue(
          MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r')),
        ),
        authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: namedUser)),
        dealsRepositoryProvider.overrideWithValue(
          deals ?? FakeDealsRepository(deals: [dealJson(status: 'closed')]),
        ),
        rentRepositoryProvider.overrideWithValue(rent),
        myHomeExtraProvider.overrideWithValue((_) => const RentSection()),
      ],
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> _openPaySheet(WidgetTester tester, FakeRentRepository rent) async {
  await _open(tester, rent);
  await tester.tap(find.byKey(const ValueKey('rent-pay')));
  await tester.pumpAndSettle();
}

Future<void> _submitAndWait(WidgetTester tester) async {
  await tester.tap(find.byKey(const ValueKey('deal-pay-submit')));
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 500));
}

void main() {
  testWidgets('shows the next due date and amount', (tester) async {
    await _open(tester, FakeRentRepository());
    expect(find.text('Next rent: TSh 250,000 on Mar 1, 2027'), findsOneWidget);
    expect(find.text('Due in 2 days'), findsOneWidget);
    expect(find.byKey(const ValueKey('rent-status-active')), findsOneWidget);
    expect(find.byKey(const ValueKey('rent-pay')), findsOneWidget);
    // The deals list is still there below the rent section.
    expect(find.byKey(const ValueKey('my-home-deal-7')), findsOneWidget);
  });

  testWidgets('an overdue month shows days late', (tester) async {
    final rent = FakeRentRepository(
      tenancies: [rentJson(nextMonth: rentMonthJson(displayStatus: 'overdue', daysLeft: 0, daysLate: 4))],
    );
    await _open(tester, rent);
    expect(find.text('4 days late'), findsOneWidget);
  });

  testWidgets('no Pay button when the month is not payable', (tester) async {
    final rent = FakeRentRepository(
      tenancies: [rentJson(nextMonth: rentMonthJson(payable: false, displayStatus: 'upcoming', daysLeft: 20))],
    );
    await _open(tester, rent);
    expect(find.byKey(const ValueKey('rent-pay')), findsNothing);
    expect(find.text('Due in 20 days'), findsOneWidget);
  });

  testWidgets('wallet pay waits, then returns to My home as paid', (tester) async {
    final rent = FakeRentRepository();
    await _openPaySheet(tester, rent);
    expect(find.text('Pay rent'), findsWidgets);
    await _submitAndWait(tester);
    expect(rent.payments.single.$1, 41);
    expect(rent.payments.single.$2, DealMethod.mixx);
    expect(find.byKey(const ValueKey('rent-wait-wallet')), findsOneWidget);
    rent.settle(55);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump(const Duration(milliseconds: 100));
    await tester.pumpAndSettle();
    expect(find.byType(MyHomeScreen), findsOneWidget);
    expect(find.text('Rent paid. Thank you!'), findsOneWidget);
    expect(find.byKey(const ValueKey('rent-all-paid')), findsOneWidget);
  });

  testWidgets('bank pay shows the account and reference', (tester) async {
    final rent = FakeRentRepository();
    await _openPaySheet(tester, rent);
    await tester.tap(find.byKey(const ValueKey('deal-pay-method-bank')));
    await tester.pumpAndSettle();
    await _submitAndWait(tester);
    expect(rent.payments.single.$2, DealMethod.bank);
    expect(find.byKey(const ValueKey('rent-wait-bank')), findsOneWidget);
    expect(find.text('RM-41-9F2C'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('a declined payment offers Try again', (tester) async {
    final rent = FakeRentRepository();
    await _openPaySheet(tester, rent);
    await _submitAndWait(tester);
    rent.settle(55, ok: false);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.byKey(const ValueKey('rent-payment-failed')), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('rent-payment-retry')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('rent-pay')), findsOneWidget);
  });

  testWidgets('a refused pay call shows why', (tester) async {
    final rent = FakeRentRepository()..payError = ApiException('not_oldest', null, 409);
    await _openPaySheet(tester, rent);
    await _submitAndWait(tester);
    await tester.pumpAndSettle();
    expect(find.text('Pay the oldest unpaid month first.'), findsOneWidget);
  });

  testWidgets('My home with no managed home shows only the deals', (tester) async {
    await _open(tester, FakeRentRepository(tenancies: []));
    expect(find.byKey(const ValueKey('rent-tenancy-3')), findsNothing);
    expect(find.byKey(const ValueKey('my-home-deal-7')), findsOneWidget);
  });

  testWidgets('history lists past months', (tester) async {
    final rent = FakeRentRepository(
      months: {
        3: [
          rentMonthJson(),
          rentMonthJson(id: 40, dueDate: '2027-02-01', status: 'paid', displayStatus: 'paid',
              paidAt: '2027-01-30T10:12:00+03:00', method: 'mpesa', payable: false),
          rentMonthJson(id: 39, dueDate: '2027-01-01', status: 'paid_outside',
              displayStatus: 'paid_outside', method: 'outside', payable: false),
        ],
      },
    );
    await _open(tester, rent);
    await tester.tap(find.byKey(const ValueKey('rent-history-3')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('rent-month-40')), findsOneWidget);
    expect(find.textContaining('M-Pesa'), findsOneWidget);
    expect(find.text('Paid outside the app'), findsOneWidget);
    expect(find.byKey(const ValueKey('rent-month-41')), findsNothing);
  });

  testWidgets('a paused tenancy hides Pay and says why', (tester) async {
    final rent = FakeRentRepository(
      tenancies: [rentJson(status: 'paused', nextMonth: rentMonthJson(payable: false))],
    );
    await _open(tester, rent);
    expect(find.byKey(const ValueKey('rent-status-paused')), findsOneWidget);
    expect(find.byKey(const ValueKey('rent-paused-note')), findsOneWidget);
    expect(find.byKey(const ValueKey('rent-pay')), findsNothing);
  });

  testWidgets('an ended tenancy keeps Pay for a month left open', (tester) async {
    final rent = FakeRentRepository(tenancies: [rentJson(status: 'ended')]);
    await _open(tester, rent);
    expect(find.byKey(const ValueKey('rent-status-ended')), findsOneWidget);
    expect(find.byKey(const ValueKey('rent-ended-note')), findsOneWidget);
    expect(find.byKey(const ValueKey('rent-pay')), findsOneWidget);
  });

  testWidgets('Swahili strings', (tester) async {
    await _open(tester, FakeRentRepository(), locale: const Locale('sw'));
    expect(find.text('Lipa kodi'), findsOneWidget);
    expect(find.text('Inakusanywa'), findsOneWidget);
  });
}
