import 'package:dalali/core/preferences.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/deposits/deposits_repository.dart';
import 'package:dalali/features/deposits/deposits_screen.dart';
import 'package:dalali/features/settings/settings_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

GoRouter _router(String initial) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
    GoRoute(path: '/deposits', builder: (_, _) => const DepositsScreen()),
  ],
);

List _overrides(FakeDepositsRepository deposits, {bool loggedIn = true}) => [
  tokenStorageProvider.overrideWithValue(
    loggedIn
        ? MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r'))
        : MemoryTokenStorage(),
  ),
  authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: namedUser)),
  depositsRepositoryProvider.overrideWithValue(deposits),
];

void main() {
  testWidgets('lists deposits with status, amount, wallet and credit total', (
    tester,
  ) async {
    final deposits = FakeDepositsRepository(
      creditTotalTsh: 5000,
      deposits: [
        depositJson(id: 3, status: 'credited'),
        depositJson(id: 2, status: 'refund_in_progress', provider: 'airtel'),
        depositJson(id: 1, status: 'forfeited', amount: 7000, provider: 'mixx'),
      ],
    );
    await tester.pumpWidget(
      testRouterApp(_router('/deposits'), overrides: _overrides(deposits)),
    );
    await tester.pumpAndSettle();
    expect(find.text('Rent credit: TSh 5,000'), findsOneWidget);
    expect(find.text('Credited to rent'), findsOneWidget);
    expect(find.text('Refund in progress'), findsOneWidget);
    expect(find.text('Deposit lost'), findsOneWidget);
    expect(find.text('TSh 7,000'), findsOneWidget);
    expect(find.text('Airtel Money •••• 456'), findsOneWidget);
    expect(find.text('Mixx by Yas •••• 456'), findsOneWidget);
  });

  testWidgets('empty state', (tester) async {
    await tester.pumpWidget(
      testRouterApp(
        _router('/deposits'),
        overrides: _overrides(FakeDepositsRepository()),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Rent credit: TSh 0'), findsOneWidget);
    expect(
      find.text('No deposits yet. You pay one when you book a viewing.'),
      findsOneWidget,
    );
  });

  testWidgets('Swahili strings', (tester) async {
    await tester.pumpWidget(
      testRouterApp(
        _router('/deposits'),
        overrides: _overrides(
          FakeDepositsRepository(deposits: [depositJson(status: 'held')]),
        ),
        locale: const Locale('sw'),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Amana'), findsOneWidget);
    expect(find.text('Amana imeshikiliwa'), findsOneWidget);
    expect(find.text('Salio la kodi: TSh 0'), findsOneWidget);
  });

  testWidgets('Settings shows Deposits only when logged in', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final deposits = FakeDepositsRepository();
    await tester.pumpWidget(
      testRouterApp(
        _router('/settings'),
        overrides: [
          ..._overrides(deposits, loggedIn: false),
          sharedPreferencesProvider.overrideWithValue(prefs),
        ],
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('settings-deposits')), findsNothing);

    await tester.pumpWidget(const SizedBox());
    await tester.pumpWidget(
      testRouterApp(
        _router('/settings'),
        overrides: [
          ..._overrides(deposits),
          sharedPreferencesProvider.overrideWithValue(prefs),
        ],
      ),
    );
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.byKey(const ValueKey('settings-deposits')),
      100,
    );
    await tester.tap(find.byKey(const ValueKey('settings-deposits')));
    await tester.pumpAndSettle();
    expect(find.byType(DepositsScreen), findsOneWidget);
    expect(deposits.calls, 1);
  });
}
