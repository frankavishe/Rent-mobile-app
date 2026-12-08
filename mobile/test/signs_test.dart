import 'package:dalali/core/api_client.dart';
import 'package:dalali/features/signs/sign_screen.dart';
import 'package:dalali/features/signs/signs_providers.dart';
import 'package:dalali/features/signs/signs_repository.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

GoRouter _router([String initial = '/s/ABCDEFGH']) => GoRouter(
  initialLocation: initial,
  routes: [
    GoRoute(path: '/', builder: (_, _) => const Scaffold(body: Text('FEED'))),
    GoRoute(
      path: '/listing/:id',
      builder: (_, s) => Scaffold(body: Text('LISTING ${s.pathParameters['id']}')),
    ),
    GoRoute(path: '/s/:code', builder: (_, s) => SignScreen(code: s.pathParameters['code']!)),
  ],
);

List _overrides(FakeSignsRepository repo, {DateTime Function()? clock, Map<String, DateTime>? memory}) => [
  signsRepositoryProvider.overrideWithValue(repo),
  if (clock != null) signClockProvider.overrideWithValue(clock),
  if (memory != null) signScanMemoryProvider.overrideWithValue(memory),
];

void main() {
  testWidgets('an available sign opens its listing', (tester) async {
    final repo = FakeSignsRepository();
    await tester.pumpWidget(testRouterApp(_router(), overrides: _overrides(repo)));
    await tester.pumpAndSettle();
    expect(find.text('LISTING 7'), findsOneWidget);
    expect(repo.calls.single, ('ABCDEFGH', true));
  });

  testWidgets('dashed lowercase codes resolve too', (tester) async {
    final repo = FakeSignsRepository();
    await tester.pumpWidget(testRouterApp(_router('/s/abcd-efgh'), overrides: _overrides(repo)));
    await tester.pumpAndSettle();
    expect(find.text('LISTING 7'), findsOneWidget);
  });

  testWidgets('a second open within 10 minutes is not counted again', (tester) async {
    final repo = FakeSignsRepository();
    final memory = <String, DateTime>{};
    var now = DateTime(2027, 1, 1, 9);
    final overrides = _overrides(repo, clock: () => now, memory: memory);

    await tester.pumpWidget(testRouterApp(_router(), overrides: overrides));
    await tester.pumpAndSettle();
    await tester.pumpWidget(const SizedBox());
    now = now.add(const Duration(minutes: 9));
    await tester.pumpWidget(testRouterApp(_router(), overrides: overrides));
    await tester.pumpAndSettle();
    await tester.pumpWidget(const SizedBox());
    now = now.add(const Duration(minutes: 2));
    await tester.pumpWidget(testRouterApp(_router(), overrides: overrides));
    await tester.pumpAndSettle();

    expect(repo.calls.map((c) => c.$2).toList(), [true, false, true]);
  });

  testWidgets('an unavailable room shows nearby suggestions', (tester) async {
    tester.view.physicalSize = const Size(800, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final repo = FakeSignsRepository({
      'ABCDEFGH': signJson(
        state: 'unavailable',
        suggestions: [cardJson(id: 11, rent: 111000), cardJson(id: 12, rent: 122000)],
      ),
    });
    await tester.pumpWidget(testRouterApp(_router(), overrides: _overrides(repo)));
    await tester.pumpAndSettle();
    expect(find.text('This room is no longer available'), findsOneWidget);
    expect(find.textContaining('111,000'), findsOneWidget);
    await tester.tap(find.textContaining('122,000'));
    await tester.pumpAndSettle();
    expect(find.text('LISTING 12'), findsOneWidget);
  });

  testWidgets('an unavailable room with no neighbours offers browsing', (tester) async {
    final repo = FakeSignsRepository({'ABCDEFGH': signJson(state: 'unavailable')});
    await tester.pumpWidget(testRouterApp(_router(), overrides: _overrides(repo)));
    await tester.pumpAndSettle();
    expect(find.text('It has been rented or taken off the app.'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('sign-browse')));
    await tester.pumpAndSettle();
    expect(find.text('FEED'), findsOneWidget);
  });

  testWidgets('a revoked sign says so', (tester) async {
    final repo = FakeSignsRepository({'ABCDEFGH': signJson(state: 'revoked')});
    await tester.pumpWidget(testRouterApp(_router(), overrides: _overrides(repo)));
    await tester.pumpAndSettle();
    expect(find.text('This sign is no longer active'), findsOneWidget);
    expect(find.byKey(const ValueKey('sign-browse')), findsOneWidget);
  });

  testWidgets('an unknown code says it was not found', (tester) async {
    final repo = FakeSignsRepository({});
    await tester.pumpWidget(testRouterApp(_router('/s/ZZZZZZZZ'), overrides: _overrides(repo)));
    await tester.pumpAndSettle();
    expect(find.text("We couldn't find this sign"), findsOneWidget);
  });

  testWidgets('a network error offers a retry', (tester) async {
    final repo = FakeSignsRepository()..error = ApiException('network');
    await tester.pumpWidget(testRouterApp(_router(), overrides: _overrides(repo)));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('sign-error')), findsOneWidget);
    repo.error = null;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('LISTING 7'), findsOneWidget);
  });

  testWidgets('Swahili strings', (tester) async {
    final repo = FakeSignsRepository({'ABCDEFGH': signJson(state: 'revoked')});
    await tester.pumpWidget(
      testRouterApp(_router(), overrides: _overrides(repo), locale: const Locale('sw')),
    );
    await tester.pumpAndSettle();
    expect(find.text('Bango hili halitumiki tena'), findsOneWidget);
  });
}
