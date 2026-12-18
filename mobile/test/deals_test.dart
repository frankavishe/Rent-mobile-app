import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/preferences.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/auth/models.dart';
import 'package:dalali/features/deals/deal_payment_wait_screen.dart';
import 'package:dalali/features/deals/deal_screen.dart';
import 'package:dalali/features/deals/deals_repository.dart';
import 'package:dalali/features/deals/models.dart';
import 'package:dalali/features/deals/my_home_screen.dart';
import 'package:dalali/features/deals/take_room_button.dart';
import 'package:dalali/features/settings/settings_screen.dart';
import 'package:dalali/features/viewings/models.dart';
import 'package:dalali/features/viewings/viewing_detail_screen.dart';
import 'package:dalali/features/viewings/viewings_repository.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

int _id(GoRouterState state) => int.parse(state.pathParameters['id']!);

GoRouter _router(String initial) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
    GoRoute(path: '/viewing/:id', builder: (_, s) => ViewingDetailScreen(viewingId: _id(s))),
    GoRoute(path: '/deal/:id', builder: (_, s) => DealScreen(dealId: _id(s))),
    GoRoute(path: '/deal/:id/pay', builder: (_, s) => DealPaymentWaitScreen(dealId: _id(s))),
    GoRoute(path: '/my-home', builder: (_, _) => const MyHomeScreen()),
  ],
);

List _overrides(
  FakeDealsRepository deals, {
  FakeViewingsRepository? viewings,
  bool loggedIn = true,
  AppUser user = namedUser,
}) => [
  tokenStorageProvider.overrideWithValue(
    loggedIn
        ? MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r'))
        : MemoryTokenStorage(),
  ),
  authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: user)),
  dealsRepositoryProvider.overrideWithValue(deals),
  viewingsRepositoryProvider.overrideWithValue(viewings ?? FakeViewingsRepository()),
  viewingMapTileLayerProvider.overrideWithValue(const SizedBox.shrink()),
  viewingDetailActionProvider.overrideWithValue(
    (MyViewing viewing) => TakeRoomButton(viewing: viewing),
  ),
];

FakeViewingsRepository _attended({bool canTakeRoom = true, int? dealId}) =>
    FakeViewingsRepository(
      past: [
        MyViewing.fromJson(
          viewingJson(
            id: 31,
            status: 'attended',
            startsAt: '2026-12-01T07:00:00Z',
            canCancel: false,
            canTakeRoom: canTakeRoom,
            dealId: dealId,
          ),
        ),
      ],
    );

Future<void> _open(
  WidgetTester tester,
  String location,
  FakeDealsRepository deals, {
  FakeViewingsRepository? viewings,
  Locale locale = const Locale('en'),
}) async {
  await tester.pumpWidget(
    testRouterApp(
      _router(location),
      overrides: _overrides(deals, viewings: viewings),
      locale: locale,
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  group('Take this room', () {
    testWidgets('creates a deal and opens it', (tester) async {
      final deals = FakeDealsRepository();
      await _open(tester, '/viewing/31', deals, viewings: _attended());
      await tester.tap(find.byKey(const ValueKey('take-room')));
      await tester.pumpAndSettle();
      expect(deals.created, [31]);
      expect(find.byType(DealScreen), findsOneWidget);
      expect(find.text('Waiting for the offer'), findsOneWidget);
    });

    testWidgets('hidden without an attended viewing', (tester) async {
      await _open(
        tester,
        '/viewing/31',
        FakeDealsRepository(),
        viewings: _attended(canTakeRoom: false),
      );
      expect(find.byKey(const ValueKey('take-room')), findsNothing);
      expect(find.byKey(const ValueKey('view-my-deal')), findsNothing);
    });

    testWidgets('"View my deal" once a deal exists', (tester) async {
      final deals = FakeDealsRepository(deals: [dealJson(id: 7)]);
      await _open(
        tester,
        '/viewing/31',
        deals,
        viewings: _attended(canTakeRoom: false, dealId: 7),
      );
      await tester.tap(find.byKey(const ValueKey('view-my-deal')));
      await tester.pumpAndSettle();
      expect(find.text('Offer ready'), findsOneWidget);
    });

    testWidgets('explains a refusal', (tester) async {
      final deals = FakeDealsRepository()
        ..createError = ApiException('deal_exists', null, 409);
      await _open(tester, '/viewing/31', deals, viewings: _attended());
      await tester.tap(find.byKey(const ValueKey('take-room')));
      await tester.pumpAndSettle();
      expect(find.text('You already have an open deal for this room.'), findsOneWidget);
    });
  });

  group('Deal screen', () {
    testWidgets('offer shows the summary arithmetic', (tester) async {
      await _open(tester, '/deal/7', FakeDealsRepository(deals: [dealJson()]));
      expect(find.text('TSh 150,000'), findsOneWidget);
      expect(find.text('Rent for 6 months'), findsOneWidget);
      expect(find.text('TSh 900,000'), findsOneWidget);
      expect(find.text('TSh 37,500'), findsOneWidget);
      expect(find.text('− TSh 5,000'), findsOneWidget);
      expect(
        tester.widget<Text>(find.byKey(const ValueKey('deal-total'))).data,
        'TSh 932,500',
      );
      expect(find.byKey(const ValueKey('deal-sign')), findsOneWidget);
      expect(find.byKey(const ValueKey('deal-pay')), findsNothing);
    });

    testWidgets('requested has no amounts', (tester) async {
      await _open(
        tester,
        '/deal/7',
        FakeDealsRepository(deals: [dealJson(status: 'requested')]),
      );
      expect(find.byKey(const ValueKey('deal-requested')), findsOneWidget);
      expect(find.byKey(const ValueKey('deal-total')), findsNothing);
    });

    testWidgets('paid shows the landlord deadline', (tester) async {
      await _open(
        tester,
        '/deal/7',
        FakeDealsRepository(
          deals: [
            dealJson(
              status: 'paid',
              landlordSignBy: '2026-12-10T07:00:00Z',
              payment: dealPaymentJson(status: 'succeeded'),
            ),
          ],
        ),
      );
      expect(find.text('Waiting for the landlord to sign'), findsOneWidget);
      expect(find.textContaining('Thu, Dec 10 · 10:00'), findsOneWidget);
    });

    testWidgets('closed shows the reference, amount paid and the lease', (tester) async {
      await _open(
        tester,
        '/deal/7',
        FakeDealsRepository(
          deals: [
            dealJson(
              status: 'closed',
              leaseStatus: 'signed',
              payment: dealPaymentJson(status: 'succeeded'),
            ),
          ],
        ),
      );
      expect(find.text('The room is yours'), findsOneWidget);
      expect(find.text('Reference: DL-2026-000007'), findsOneWidget);
      expect(find.text('Paid: TSh 932,500'), findsOneWidget);
      await tester.scrollUntilVisible(find.byKey(const ValueKey('deal-open-lease')), 100);
      await tester.tap(find.byKey(const ValueKey('deal-open-lease')));
      await tester.pumpAndSettle();
      expect(find.textContaining('TENANCY AGREEMENT'), findsOneWidget);
      expect(find.byKey(const ValueKey('lease-sign')), findsNothing);
    });

    testWidgets('cancelled shows the reason and the refund', (tester) async {
      await _open(
        tester,
        '/deal/7',
        FakeDealsRepository(
          deals: [
            dealJson(
              status: 'cancelled',
              cancelReason: 'The landlord did not sign in time.',
              refund: {'status': 'in_progress', 'amount_tsh': 932500},
            ),
          ],
        ),
      );
      expect(find.text('The deal was cancelled'), findsOneWidget);
      expect(find.text('The landlord did not sign in time.'), findsOneWidget);
      expect(find.text('Refund in progress: TSh 932,500'), findsOneWidget);
    });

    testWidgets("another tenant's deal is not found", (tester) async {
      await _open(tester, '/deal/99', FakeDealsRepository());
      expect(find.text('This deal was not found.'), findsOneWidget);
    });

    testWidgets('Swahili strings', (tester) async {
      await _open(
        tester,
        '/deal/7',
        FakeDealsRepository(deals: [dealJson()]),
        locale: const Locale('sw'),
      );
      expect(find.text('Ofa iko tayari'), findsOneWidget);
      expect(find.text('Jumla ya kulipa'), findsOneWidget);
    });
  });

  group('Signing', () {
    Future<void> openSheet(WidgetTester tester, FakeDealsRepository deals) async {
      await _open(tester, '/deal/7', deals);
      await tester.tap(find.byKey(const ValueKey('deal-sign')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('lease-sign')));
      await tester.pumpAndSettle();
    }

    testWidgets('lease toggle switches the language', (tester) async {
      await _open(tester, '/deal/7', FakeDealsRepository(deals: [dealJson()]));
      await tester.tap(find.byKey(const ValueKey('deal-sign')));
      await tester.pumpAndSettle();
      expect(find.textContaining('TENANCY AGREEMENT'), findsOneWidget);
      await tester.tap(find.text('Kiswahili'));
      await tester.pumpAndSettle();
      expect(find.textContaining('MKATABA WA PANGO'), findsOneWidget);
      expect(find.textContaining('TENANCY AGREEMENT'), findsNothing);
    });

    testWidgets('NIDA then code signs the lease and Pay appears', (tester) async {
      final deals = FakeDealsRepository(deals: [dealJson()]);
      await openSheet(tester, deals);
      await tester.enterText(find.byKey(const ValueKey('sign-nida')), '19900101-12345-00001-23');
      await tester.tap(find.byKey(const ValueKey('sign-check-nida')));
      await tester.pumpAndSettle();
      expect(find.textContaining('NIDA confirmed: Asha Mwinyi'), findsOneWidget);
      final submit = find.byKey(const ValueKey('sign-submit'));
      expect(tester.widget<FilledButton>(submit).onPressed, isNull); // no code yet
      await tester.enterText(find.byKey(const ValueKey('sign-code')), '12345');
      await tester.pump();
      expect(tester.widget<FilledButton>(submit).onPressed, isNull); // 5 digits
      await tester.enterText(find.byKey(const ValueKey('sign-code')), '123456');
      await tester.pump();
      expect(tester.widget<FilledButton>(submit).onPressed, isNotNull);
      await tester.tap(submit);
      await tester.pumpAndSettle();
      expect(find.byType(DealScreen), findsOneWidget);
      expect(find.text('Signed by you'), findsOneWidget);
      expect(find.byKey(const ValueKey('deal-pay')), findsOneWidget);
    });

    testWidgets('NIDA not found and name mismatch', (tester) async {
      final deals = FakeDealsRepository(deals: [dealJson()])
        ..nidaRegistry['11112222333344445555'] = 'Neema Mushi';
      await openSheet(tester, deals);
      await tester.enterText(find.byKey(const ValueKey('sign-nida')), '00001111222233334444');
      await tester.tap(find.byKey(const ValueKey('sign-check-nida')));
      await tester.pumpAndSettle();
      expect(find.text('That NIDA number was not found.'), findsOneWidget);
      await tester.enterText(find.byKey(const ValueKey('sign-nida')), '11112222333344445555');
      await tester.tap(find.byKey(const ValueKey('sign-check-nida')));
      await tester.pumpAndSettle();
      expect(
        find.text("The name on this NIDA doesn't match the name on your account."),
        findsOneWidget,
      );
    });

    testWidgets('a wrong code is refused', (tester) async {
      final deals = FakeDealsRepository(deals: [dealJson()]);
      await openSheet(tester, deals);
      await tester.enterText(find.byKey(const ValueKey('sign-nida')), testNida);
      await tester.tap(find.byKey(const ValueKey('sign-check-nida')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const ValueKey('sign-code')), '000000');
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('sign-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Wrong code. Please try again'), findsOneWidget);
      expect(deals.deals[7]!['status'], 'offered');
    });
  });

  group('Paying', () {
    Future<void> openPaySheet(WidgetTester tester, FakeDealsRepository deals) async {
      await _open(tester, '/deal/7', deals);
      await tester.scrollUntilVisible(find.byKey(const ValueKey('deal-pay')), 100);
      await tester.tap(find.byKey(const ValueKey('deal-pay')));
      await tester.pumpAndSettle();
    }

    ChoiceChip chip(WidgetTester tester, String method) =>
        tester.widget<ChoiceChip>(find.byKey(ValueKey('deal-pay-method-$method')));

    testWidgets('pay sheet pre-selects the wallet and hides the phone for bank', (tester) async {
      await openPaySheet(tester, FakeDealsRepository(deals: [dealJson(status: 'tenant_signed')]));
      // +255712… is a Mixx by Yas number.
      expect(chip(tester, 'mixx').selected, isTrue);
      expect(find.byKey(const ValueKey('deal-pay-phone')), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('deal-pay-method-bank')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('deal-pay-phone')), findsNothing);
    });

    testWidgets('wallet payment waits, then opens the paid deal', (tester) async {
      final deals = FakeDealsRepository(deals: [dealJson(status: 'tenant_signed')]);
      await openPaySheet(tester, deals);
      await tester.tap(find.byKey(const ValueKey('deal-pay-submit')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(deals.payments.single.$2, DealMethod.mixx);
      expect(deals.payments.single.$3, '+255712345678');
      expect(find.byKey(const ValueKey('deal-wait-wallet')), findsOneWidget);
      deals.settle(7);
      await tester.pump(const Duration(seconds: 3));
      await tester.pump(const Duration(milliseconds: 100));
      await tester.pumpAndSettle();
      expect(find.byType(DealScreen), findsOneWidget);
      expect(find.text('Waiting for the landlord to sign'), findsOneWidget);
    });

    testWidgets('a failed payment offers Try again', (tester) async {
      final deals = FakeDealsRepository(deals: [dealJson(status: 'tenant_signed')]);
      await openPaySheet(tester, deals);
      await tester.tap(find.byKey(const ValueKey('deal-pay-submit')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      deals.settle(7, ok: false);
      await tester.pump(const Duration(seconds: 3));
      await tester.pump(const Duration(milliseconds: 100));
      expect(find.byKey(const ValueKey('deal-payment-failed')), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('deal-payment-retry')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('deal-pay')), findsOneWidget);
    });

    testWidgets('bank transfer shows the account and reference', (tester) async {
      final deals = FakeDealsRepository(deals: [dealJson(status: 'tenant_signed')]);
      await openPaySheet(tester, deals);
      await tester.tap(find.byKey(const ValueKey('deal-pay-method-bank')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('deal-pay-submit')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(deals.payments.single.$2, DealMethod.bank);
      expect(find.byKey(const ValueKey('deal-wait-bank')), findsOneWidget);
      expect(find.text('DD-7-AB12'), findsOneWidget);
      expect(find.text('Digital Dalali Ltd'), findsOneWidget);
      // Leave the screen so polling stops.
      await tester.pumpWidget(const SizedBox());
    });

    testWidgets('a refused payment shows its reason', (tester) async {
      final deals = FakeDealsRepository(deals: [dealJson(status: 'tenant_signed')])
        ..payError = ApiException('payment_unavailable', null, 503);
      await openPaySheet(tester, deals);
      await tester.tap(find.byKey(const ValueKey('deal-pay-submit')));
      await tester.pumpAndSettle();
      expect(
        find.text('The payment service is unavailable. Please try again shortly.'),
        findsOneWidget,
      );
      expect(find.byType(DealPaymentWaitScreen), findsNothing);
    });
  });

  group('My home', () {
    testWidgets('lists deals with status chips and opens one', (tester) async {
      await _open(
        tester,
        '/my-home',
        FakeDealsRepository(
          deals: [
            dealJson(id: 7, status: 'closed', payment: dealPaymentJson(status: 'succeeded')),
            dealJson(id: 8, status: 'expired'),
          ],
        ),
      );
      expect(find.text('Closed'), findsOneWidget);
      expect(find.text('Expired'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('my-home-deal-7')));
      await tester.pumpAndSettle();
      expect(find.text('The room is yours'), findsOneWidget);
    });

    testWidgets('empty state', (tester) async {
      await _open(tester, '/my-home', FakeDealsRepository());
      expect(find.byKey(const ValueKey('my-home-empty')), findsOneWidget);
    });

    testWidgets('Settings shows My home only when logged in', (tester) async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final deals = FakeDealsRepository();
      await tester.pumpWidget(
        testRouterApp(
          _router('/settings'),
          overrides: [
            ..._overrides(deals, loggedIn: false),
            sharedPreferencesProvider.overrideWithValue(prefs),
          ],
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('settings-my-home')), findsNothing);

      await tester.pumpWidget(const SizedBox());
      await tester.pumpWidget(
        testRouterApp(
          _router('/settings'),
          overrides: [
            ..._overrides(deals),
            sharedPreferencesProvider.overrideWithValue(prefs),
          ],
        ),
      );
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(find.byKey(const ValueKey('settings-my-home')), 100);
      await tester.tap(find.byKey(const ValueKey('settings-my-home')));
      await tester.pumpAndSettle();
      expect(find.byType(MyHomeScreen), findsOneWidget);
    });
  });
}
