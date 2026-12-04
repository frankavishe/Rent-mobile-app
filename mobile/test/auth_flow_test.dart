import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_providers.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/auth/models.dart';
import 'package:dalali/features/auth/otp_screen.dart';
import 'package:dalali/features/auth/phone_screen.dart';
import 'package:dalali/core/api_client.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

/// Home screen that opens login and shows what it popped with.
class _Launcher extends StatefulWidget {
  const _Launcher();

  @override
  State<_Launcher> createState() => _LauncherState();
}

class _LauncherState extends State<_Launcher> {
  String result = 'none';

  @override
  Widget build(BuildContext context) => Scaffold(
        body: Column(children: [
          Text('result: $result'),
          TextButton(
            onPressed: () async {
              final r = await context.push<bool>('/login');
              setState(() => result = '$r');
            },
            child: const Text('open login'),
          ),
        ]),
      );
}

GoRouter _router() => GoRouter(routes: [
      GoRoute(path: '/', builder: (_, _) => const _Launcher()),
      GoRoute(path: '/login', builder: (_, _) => const PhoneScreen()),
      GoRoute(
        path: '/login/otp',
        builder: (_, state) => OtpScreen(
          phone: state.uri.queryParameters['phone']!,
          resendIn: int.parse(state.uri.queryParameters['resend']!),
        ),
      ),
    ]);

void main() {
  group('isValidTzMobile', () {
    test('accepts local and international formats', () {
      for (final p in ['0712 345 678', '0712345678', '+255712345678', '255 687 123 456', '712345678']) {
        expect(isValidTzMobile(p), isTrue, reason: p);
      }
    });

    test('rejects landlines, short numbers and other countries', () {
      for (final p in ['', '0222 123 456', '12345', '+254712345678', '07123456789']) {
        expect(isValidTzMobile(p), isFalse, reason: p);
      }
    });
  });

  late FakeAuthRepository repo;
  late MemoryTokenStorage storage;

  Future<void> pumpLogin(WidgetTester tester, {FakeAuthRepository? auth}) async {
    repo = auth ?? FakeAuthRepository();
    storage = MemoryTokenStorage();
    await tester.pumpWidget(testRouterApp(_router(), overrides: [
      authRepositoryProvider.overrideWithValue(repo),
      tokenStorageProvider.overrideWithValue(storage),
    ]));
    await tester.tap(find.text('open login'));
    await tester.pumpAndSettle();
  }

  testWidgets('invalid phone shows an error and sends nothing', (tester) async {
    await pumpLogin(tester);
    await tester.enterText(find.byKey(const ValueKey('phone-field')), '0222 123 456');
    await tester.tap(find.byKey(const ValueKey('send-code')));
    await tester.pumpAndSettle();
    expect(find.text('Enter a valid Tanzanian mobile number'), findsOneWidget);
    expect(repo.requestedPhones, isEmpty);
  });

  testWidgets('rate limit from the server is shown', (tester) async {
    await pumpLogin(
      tester,
      auth: FakeAuthRepository(requestError: ApiException('otp_rate_limited', 'wait', 429)),
    );
    await tester.enterText(find.byKey(const ValueKey('phone-field')), '0712 345 678');
    await tester.tap(find.byKey(const ValueKey('send-code')));
    await tester.pumpAndSettle();
    expect(find.text('Please wait before requesting another code'), findsOneWidget);
  });

  testWidgets('valid phone opens OTP; wrong then right code logs in', (tester) async {
    await pumpLogin(tester);
    await tester.enterText(find.byKey(const ValueKey('phone-field')), '0712 345 678');
    await tester.tap(find.byKey(const ValueKey('send-code')));
    await tester.pumpAndSettle();

    expect(repo.requestedPhones, ['0712 345 678']);
    expect(find.text('Sent to +255712345678'), findsOneWidget);
    expect(find.text('Resend in 60s'), findsOneWidget);

    await tester.enterText(find.byKey(const ValueKey('otp-field')), '000000');
    await tester.pumpAndSettle();
    expect(find.text('Wrong code. Please try again'), findsOneWidget);
    expect(storage.tokens, isNull);

    await tester.enterText(find.byKey(const ValueKey('otp-field')), '123456');
    await tester.pumpAndSettle();

    expect(storage.tokens?.access, 'access-1');
    expect(storage.tokens?.refresh, 'refresh-1');
    expect(find.text('result: true'), findsOneWidget);
    final container = ProviderScope.containerOf(tester.element(find.byType(Scaffold)));
    expect(container.read(authProvider).value?.phone, '+255712345678');
  });

  testWidgets('resend becomes available after the countdown', (tester) async {
    await pumpLogin(tester);
    await tester.enterText(find.byKey(const ValueKey('phone-field')), '0712345678');
    await tester.tap(find.byKey(const ValueKey('send-code')));
    await tester.pumpAndSettle();
    await tester.pump(const Duration(seconds: 61));
    expect(find.text('Resend code'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('resend')));
    await tester.pumpAndSettle();
    expect(repo.requestedPhones, ['0712345678', '+255712345678']);
    expect(find.text('Resend in 60s'), findsOneWidget);
  });

  group('AuthNotifier', () {
    test('restores the user from stored tokens', () async {
      final container = ProviderContainer(overrides: [
        authRepositoryProvider.overrideWithValue(FakeAuthRepository()),
        tokenStorageProvider.overrideWithValue(
          MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r')),
        ),
      ]);
      addTearDown(container.dispose);
      expect((await container.read(authProvider.future))?.id, testUser.id);
    });

    test('drops a session the server rejects', () async {
      final storage = MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r'));
      final container = ProviderContainer(overrides: [
        authRepositoryProvider.overrideWithValue(
          FakeAuthRepository(meError: ApiException('token_not_valid', null, 401)),
        ),
        tokenStorageProvider.overrideWithValue(storage),
      ]);
      addTearDown(container.dispose);
      expect(await container.read(authProvider.future), isNull);
      expect(storage.tokens, isNull);
    });

    test('logs out when the API client reports an expired session', () async {
      final container = ProviderContainer(overrides: [
        authRepositoryProvider.overrideWithValue(FakeAuthRepository()),
        tokenStorageProvider.overrideWithValue(
          MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r')),
        ),
      ]);
      addTearDown(container.dispose);
      await container.read(authProvider.future);
      container.read(sessionExpiryProvider.notifier).expire();
      expect(container.read(authProvider).value, isNull);
    });
  });
}
