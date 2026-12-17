import 'package:dalali/core/preferences.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/bills/bill_history_screen.dart';
import 'package:dalali/features/bills/bill_pay_screen.dart';
import 'package:dalali/features/bills/bills_repository.dart';
import 'package:dalali/features/deals/deals_repository.dart';
import 'package:dalali/features/deals/my_home_screen.dart';
import 'package:dalali/features/moving/moves_screen.dart';
import 'package:dalali/features/moving/moving_repository.dart';
import 'package:dalali/features/services/services_screen.dart';
import 'package:dalali/features/settings/settings_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

/// Stands in for the phone login: pops with the given result.
class _FakeLogin extends StatelessWidget {
  const _FakeLogin();

  @override
  Widget build(BuildContext context) => Scaffold(
    body: Column(
      children: [
        TextButton(
          key: const ValueKey('login-ok'),
          onPressed: () => context.pop(true),
          child: const Text('ok'),
        ),
        TextButton(
          key: const ValueKey('login-cancel'),
          onPressed: () => context.pop(false),
          child: const Text('cancel'),
        ),
      ],
    ),
  );
}

GoRouter _router(String initial) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
    GoRoute(path: '/my-home', builder: (_, _) => const MyHomeScreen()),
    GoRoute(path: '/login', builder: (_, _) => const _FakeLogin()),
    GoRoute(
      path: '/services',
      builder: (_, _) => const ServicesScreen(),
      routes: [
        GoRoute(
          path: 'bills',
          builder: (_, _) => const BillPayScreen(),
          routes: [GoRoute(path: 'history', builder: (_, _) => const BillHistoryScreen())],
        ),
        GoRoute(path: 'moves', builder: (_, _) => const MovesScreen()),
      ],
    ),
  ],
);

Future<void> _open(
  WidgetTester tester,
  String at, {
  bool loggedIn = true,
  Locale locale = const Locale('en'),
}) async {
  SharedPreferences.setMockInitialValues({});
  final prefs = await SharedPreferences.getInstance();
  await tester.pumpWidget(
    testRouterApp(
      _router(at),
      locale: locale,
      overrides: [
        sharedPreferencesProvider.overrideWithValue(prefs),
        tokenStorageProvider.overrideWithValue(
          loggedIn
              ? MemoryTokenStorage(
                  tokens: const Tokens(access: 'a', refresh: 'r'),
                )
              : MemoryTokenStorage(),
        ),
        authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: namedUser)),
        dealsRepositoryProvider.overrideWithValue(FakeDealsRepository(deals: const [])),
        billsRepositoryProvider.overrideWithValue(FakeBillsRepository()),
        movingRepositoryProvider.overrideWithValue(FakeMovingRepository()),
      ],
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('Settings opens the Services hub, then bill pay', (tester) async {
    await _open(tester, '/settings');
    await tester.tap(find.byKey(const ValueKey('settings-services')));
    await tester.pumpAndSettle();
    expect(find.byType(ServicesScreen), findsOneWidget);
    expect(find.text('LUKU and water bills'), findsOneWidget);
    expect(find.byKey(const ValueKey('services-moving')), findsOneWidget);
    // Financing is a later story: no tile for it yet.
    expect(find.byKey(const ValueKey('services-financing')), findsNothing);

    await tester.tap(find.byKey(const ValueKey('services-bills-open')));
    await tester.pumpAndSettle();
    expect(find.byType(BillPayScreen), findsOneWidget);
  });

  testWidgets('Services opens My moves', (tester) async {
    await _open(tester, '/settings');
    await tester.tap(find.byKey(const ValueKey('settings-services')));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const ValueKey('services-my-moves')));
    await tester.tap(find.byKey(const ValueKey('services-my-moves')));
    await tester.pumpAndSettle();
    expect(find.byType(MovesScreen), findsOneWidget);
    expect(find.byKey(const ValueKey('moves-empty')), findsOneWidget);
  });

  testWidgets('My home has a Services button', (tester) async {
    await _open(tester, '/my-home');
    await tester.tap(find.byKey(const ValueKey('my-home-services')));
    await tester.pumpAndSettle();
    expect(find.byType(ServicesScreen), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('services-bill-history')));
    await tester.pumpAndSettle();
    expect(find.byType(BillHistoryScreen), findsOneWidget);
  });

  testWidgets('Services is in Settings when logged out too', (tester) async {
    await _open(tester, '/settings', loggedIn: false);
    expect(find.byKey(const ValueKey('settings-services')), findsOneWidget);
  });

  testWidgets('logged out, a service asks for login first', (tester) async {
    await _open(tester, '/services', loggedIn: false);
    await tester.tap(find.byKey(const ValueKey('services-bills-open')));
    await tester.pumpAndSettle();
    expect(find.byType(_FakeLogin), findsOneWidget);

    // Giving up on the login stays on the hub.
    await tester.tap(find.byKey(const ValueKey('login-cancel')));
    await tester.pumpAndSettle();
    expect(find.byType(ServicesScreen), findsOneWidget);
    expect(find.byType(BillPayScreen), findsNothing);

    await tester.tap(find.byKey(const ValueKey('services-bills-open')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('login-ok')));
    await tester.pumpAndSettle();
    expect(find.byType(BillPayScreen), findsOneWidget);
  });

  testWidgets('Swahili labels', (tester) async {
    await _open(tester, '/services', locale: const Locale('sw'));
    expect(find.text('Huduma'), findsOneWidget);
    expect(find.text('LUKU na bili ya maji'), findsOneWidget);
    expect(find.text('Malipo yangu ya bili'), findsOneWidget);
  });
}
