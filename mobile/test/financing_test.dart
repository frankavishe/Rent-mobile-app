import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/deals/deal_screen.dart';
import 'package:dalali/features/deals/deals_providers.dart';
import 'package:dalali/features/deals/deals_repository.dart';
import 'package:dalali/features/deals/models.dart';
import 'package:dalali/features/financing/financing_panel.dart';
import 'package:dalali/features/financing/financing_repository.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

GoRouter _router() => GoRouter(
  initialLocation: '/deal/7',
  routes: [
    GoRoute(
      path: '/deal/:id',
      builder: (_, s) => DealScreen(dealId: int.parse(s.pathParameters['id']!)),
    ),
  ],
);

List _overrides(FakeDealsRepository deals, FakeFinancingRepository financing) => [
  tokenStorageProvider.overrideWithValue(
    MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r')),
  ),
  authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: namedUser)),
  dealsRepositoryProvider.overrideWithValue(deals),
  financingRepositoryProvider.overrideWithValue(financing),
  dealPaymentExtraProvider.overrideWithValue((Deal deal) => FinancingPanel(deal: deal)),
];

Future<FakeFinancingRepository> _pump(
  WidgetTester tester, {
  String dealStatus = 'offered',
  Map<String, dynamic>? financing,
  Map<String, dynamic>? deal,
}) async {
  final fake = FakeFinancingRepository(byDeal: {7: financing ?? financingJson()});
  final deals = FakeDealsRepository(deals: [deal ?? dealJson(id: 7, status: dealStatus)]);
  await tester.pumpWidget(testRouterApp(_router(), overrides: _overrides(deals, fake)));
  await tester.pumpAndSettle();
  return fake;
}

Future<void> _tap(WidgetTester tester, String key) async {
  final finder = find.byKey(ValueKey(key));
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('panel is hidden when financing is unavailable and nothing was applied', (tester) async {
    await _pump(tester, financing: financingJson(available: false));
    expect(find.byKey(const ValueKey('deal-sign')), findsOneWidget);
    expect(find.byKey(const ValueKey('financing-panel')), findsNothing);
  });

  testWidgets('the consent checkbox gates sending the application', (tester) async {
    final fake = await _pump(tester);
    expect(find.byKey(const ValueKey('financing-panel')), findsOneWidget);
    expect(fake.langs.last, 'en');
    await _tap(tester, 'financing-apply');
    expect(find.byKey(const ValueKey('financing-consent-text')), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('financing-band-300k_700k')));
    await tester.tap(find.byKey(const ValueKey('financing-source-salaried')));
    await tester.pumpAndSettle();
    final submit = find.byKey(const ValueKey('financing-submit'));
    await tester.ensureVisible(submit);
    expect(tester.widget<FilledButton>(submit).onPressed, isNull);

    await _tap(tester, 'financing-consent');
    expect(tester.widget<FilledButton>(submit).onPressed, isNotNull);
    await _tap(tester, 'financing-submit');

    expect(fake.applied, hasLength(1));
    final (dealId, body) = fake.applied.single;
    expect(dealId, 7);
    expect(body['consent'], isTrue);
    expect(body['consent_version'], 'v1');
    expect(body['income_band'], '300k_700k');
    expect(body['language'], 'en');
    expect(find.byKey(const ValueKey('financing-sent')), findsOneWidget);
  });

  testWidgets('an approved plan is labelled as the lender\'s offer with the disclaimer', (tester) async {
    await _pump(
      tester,
      financing: financingJson(application: financingApplicationJson(status: 'approved')),
    );
    expect(find.byKey(const ValueKey('financing-approved')), findsOneWidget);
    expect(find.text('Offer from Demo Lender'), findsOneWidget);
    expect(find.text('6 instalments of TSh 175,000'), findsOneWidget);
    final disclaimer = tester.widget<Text>(find.byKey(const ValueKey('financing-disclaimer')));
    expect(disclaimer.data, contains('not Digital Dalali'));
  });

  testWidgets('accepting on an offered deal asks the tenant to sign first', (tester) async {
    final fake = await _pump(
      tester,
      financing: financingJson(application: financingApplicationJson(status: 'approved')),
    );
    await _tap(tester, 'financing-accept');
    expect(find.byKey(const ValueKey('financing-sign-first')), findsOneWidget);
    expect(fake.accepted, isEmpty);
  });

  testWidgets('accepting after signing asks the lender to fund', (tester) async {
    final fake = await _pump(
      tester,
      dealStatus: 'tenant_signed',
      financing: financingJson(
        application: financingApplicationJson(status: 'approved', canAccept: true),
      ),
    );
    await _tap(tester, 'financing-accept');
    expect(fake.accepted, [9]);
    expect(find.byKey(const ValueKey('financing-accepted')), findsOneWidget);
  });

  testWidgets('declining withdraws the application and offers normal payment', (tester) async {
    final fake = await _pump(
      tester,
      financing: financingJson(application: financingApplicationJson(status: 'approved')),
    );
    await _tap(tester, 'financing-decline');
    expect(fake.withdrawn, [9]);
    expect(find.byKey(const ValueKey('financing-closed')), findsOneWidget);
  });

  testWidgets('a lender-funded deal shows who paid it', (tester) async {
    await _pump(
      tester,
      deal: dealJson(
        id: 7,
        status: 'paid',
        leaseStatus: 'tenant_signed',
        payment: dealPaymentJson(status: 'succeeded', method: 'lender'),
        fundedBy: 'lender',
        lenderName: testLender,
        landlordSignBy: '2026-12-20T09:00:00+03:00',
      ),
    );
    expect(find.byKey(const ValueKey('deal-paid-by-lender')), findsOneWidget);
    expect(find.textContaining('Paid by Demo Lender'), findsOneWidget);
    // The refund on a missed landlord signature goes to the lender, not the tenant (FR-025).
    expect(find.textContaining('we return all the money to Demo Lender'), findsOneWidget);
    expect(find.textContaining('you get all your money back'), findsNothing);
  });

  testWidgets('a tenant-paid deal still promises the tenant a refund', (tester) async {
    await _pump(
      tester,
      deal: dealJson(
        id: 7,
        status: 'paid',
        leaseStatus: 'tenant_signed',
        payment: dealPaymentJson(status: 'succeeded'),
        fundedBy: 'tenant',
        landlordSignBy: '2026-12-20T09:00:00+03:00',
      ),
    );
    expect(find.textContaining('you get all your money back'), findsOneWidget);
  });

  testWidgets('after signing the lease, Accept plan works without reopening the deal', (tester) async {
    final fake = await _pump(
      tester,
      financing: financingJson(application: financingApplicationJson(status: 'approved')),
    );
    await _tap(tester, 'deal-sign');
    await _tap(tester, 'lease-sign');
    await tester.enterText(find.byKey(const ValueKey('sign-nida')), testNida);
    await _tap(tester, 'sign-check-nida');
    expect(find.byKey(const ValueKey('sign-verified-name')), findsOneWidget);
    // Signing makes the plan acceptable on the server.
    fake.byDeal[7] = financingJson(
      application: financingApplicationJson(status: 'approved', canAccept: true),
    );
    await tester.enterText(find.byKey(const ValueKey('sign-code')), '123456');
    await tester.pump();
    await _tap(tester, 'sign-submit');
    expect(find.textContaining('You signed the lease'), findsOneWidget);

    await _tap(tester, 'financing-accept');
    expect(find.byKey(const ValueKey('financing-sign-first')), findsNothing);
    expect(fake.accepted, [9]);
  });

  testWidgets('pull to refresh on the deal also reloads the financing panel', (tester) async {
    final fake = await _pump(
      tester,
      financing: financingJson(available: false, application: financingApplicationJson(status: 'sent')),
    );
    expect(find.byKey(const ValueKey('financing-sent')), findsOneWidget);

    // The lender approves while the screen is open.
    fake.byDeal[7] = financingJson(available: false, application: financingApplicationJson(status: 'approved'));
    await tester.fling(find.byType(Scrollable).first, const Offset(0, 400), 1000);
    await tester.pumpAndSettle();

    expect(find.byKey(const ValueKey('financing-approved')), findsOneWidget);
    expect(find.text('Offer from Demo Lender'), findsOneWidget);
  });

  testWidgets('the funded state of the panel', (tester) async {
    final fake = FakeFinancingRepository(
      byDeal: {7: financingJson(available: false, application: financingApplicationJson(status: 'funded'))},
    );
    final deal = Deal.fromJson(dealJson(id: 7, status: 'tenant_signed'));
    await tester.pumpWidget(
      testApp(
        Scaffold(body: FinancingPanel(deal: deal)),
        overrides: [financingRepositoryProvider.overrideWithValue(fake)],
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('financing-funded')), findsOneWidget);
    expect(find.text('Paid by Demo Lender'), findsOneWidget);
    expect(find.byKey(const ValueKey('financing-apply')), findsNothing);
  });
}
