import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/capture_service.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/landlord_request/request_screen.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/scout/assignment_screen.dart';
import 'package:dalali/features/scout/checklist_screen.dart';
import 'package:dalali/features/scout/models.dart';
import 'package:dalali/features/scout/scout_repository.dart';
import 'package:dalali/features/scout/slip_capture_screen.dart';
import 'package:dalali/features/scout/visit_queue.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

class _Setup {
  _Setup({bool offline = false, bool cameraFails = false})
    : capture = FakeCaptureService(failInit: cameraFails),
      repo = FakeScoutRepository(
        items: [Assignment.fromJson(assignmentJson(consent: false))],
        listError: offline ? ApiException('network') : null,
      ) {
    if (offline) store.assignments = [Assignment.fromJson(assignmentJson(consent: false))];
  }

  final store = MemoryQueueStore();
  final FakeScoutRepository repo;
  final FakeCaptureService capture;

  Future<void> pump(WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 3000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    int id(GoRouterState s) => int.parse(s.pathParameters['id']!);
    final router = GoRouter(
      initialLocation: '/scout/1',
      routes: [
        GoRoute(
          path: '/scout/:id',
          builder: (_, s) => AssignmentScreen(assignmentId: id(s)),
          routes: [
            GoRoute(path: 'slip', builder: (_, s) => SlipCaptureScreen(assignmentId: id(s))),
            GoRoute(path: 'checklist', builder: (_, s) => ChecklistScreen(assignmentId: id(s))),
          ],
        ),
      ],
    );
    await tester.pumpWidget(
      testRouterApp(
        router,
        overrides: [
          tokenStorageProvider.overrideWithValue(MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r'))),
          authRepositoryProvider.overrideWithValue(FakeAuthRepository(user: scoutUser)),
          listingsRepositoryProvider.overrideWithValue(FakeListingsRepository()),
          scoutRepositoryProvider.overrideWithValue(repo),
          queueStoreProvider.overrideWithValue(store),
          captureServiceProvider.overrideWith((ref) => capture),
          requestMapTileLayerProvider.overrideWithValue(const SizedBox.shrink()),
        ],
      ),
    );
    await tester.pumpAndSettle();
  }

  VisitDraft? get draft => store.drafts[1] == null ? null : VisitDraft.fromJson(store.drafts[1]!);
}

Finder _key(String key) => find.byKey(ValueKey(key));

Future<void> _tap(WidgetTester tester, String key) async {
  await tester.tap(_key(key));
  await tester.pumpAndSettle();
}

void main() {
  group('SMS consent', () {
    testWidgets('send, wrong code, then the right code records consent', (tester) async {
      final s = _Setup();
      await s.pump(tester);
      expect(find.text('Consent not recorded yet'), findsOneWidget);
      expect(_key('consent-code'), findsNothing);

      await _tap(tester, 'consent-send');
      expect(s.repo.consentSends, [1]);
      expect(find.text('Code sent to +255754111222. Ask the landlord to read it to you.'), findsOneWidget);
      // Resend waits for the server's resend window.
      expect(find.text('Resend in 60s'), findsOneWidget);
      expect(tester.widget<ButtonStyleButton>(_key('consent-send')).onPressed, isNull);

      await tester.enterText(_key('consent-code'), '000000');
      await _tap(tester, 'consent-verify');
      expect(find.text('Wrong code. Please try again'), findsOneWidget);
      expect(_key('consent-received'), findsNothing);

      await tester.enterText(_key('consent-code'), fakeConsentCode);
      await _tap(tester, 'consent-verify');
      expect(find.text('Consent received'), findsOneWidget);
      expect(find.text('Confirmed by SMS code'), findsOneWidget);
      expect(_key('consent-send'), findsNothing);
      // Kept in the offline cache too.
      expect(s.store.assignments!.single.consent?.method, 'sms');
    });

    testWidgets('resend becomes available after the countdown', (tester) async {
      final s = _Setup();
      await s.pump(tester);
      await _tap(tester, 'consent-send');
      await tester.pump(const Duration(seconds: 61));
      await tester.pumpAndSettle();
      expect(find.text('Resend code'), findsOneWidget);
      await _tap(tester, 'consent-send');
      expect(s.repo.consentSends, [1, 1]);
    });

    testWidgets('no connection points to manual consent', (tester) async {
      final s = _Setup();
      s.repo.sendError = ApiException('network');
      await s.pump(tester);
      await _tap(tester, 'consent-send');
      expect(
        find.text('Sending a code needs a connection. Without data, use manual consent.'),
        findsOneWidget,
      );
      expect(_key('consent-manual'), findsOneWidget);
    });

    testWidgets('rate limit shows the wait message', (tester) async {
      final s = _Setup();
      s.repo.sendError = ApiException('otp_rate_limited', 'wait', 429);
      await s.pump(tester);
      await _tap(tester, 'consent-send');
      expect(find.text('Please wait before requesting another code'), findsOneWidget);
    });

    testWidgets('removing a slip brings back SMS consent', (tester) async {
      final s = _Setup();
      await s.store.saveDraft(recordedDraft()..consentSlipPath = '/tmp/slip.jpg');
      await s.pump(tester);
      expect(_key('consent-slip-taken'), findsOneWidget);
      await _tap(tester, 'consent-slip-remove');
      await _tap(tester, 'consent-send');
      await tester.enterText(_key('consent-code'), fakeConsentCode);
      await _tap(tester, 'consent-verify');
      expect(find.text('Consent received'), findsOneWidget);
      expect(s.draft!.consentSlipPath, isNull);
    });
  });

  group('manual consent', () {
    testWidgets('a slip photo works offline and lets the visit be queued and uploaded', (tester) async {
      final s = _Setup(offline: true);
      s.repo.submitError = ApiException('network');
      await s.store.saveDraft(recordedDraft());
      await s.pump(tester);

      await _tap(tester, 'consent-manual');
      expect(find.byType(SlipCaptureScreen), findsOneWidget);
      await _tap(tester, 'slip-photograph');

      expect(find.byType(AssignmentScreen), findsOneWidget);
      expect(_key('consent-slip-taken'), findsOneWidget);
      final slip = s.draft!.consentSlipPath;
      expect(slip, isNotNull);
      expect(slip, startsWith(s.capture.dir.path));
      // The other draft fields survived.
      expect(s.draft!.videos, hasLength(1));

      await _tap(tester, 'scout-open-checklist');
      await _tap(tester, 'checklist-submit');
      expect(find.byType(AssignmentScreen), findsOneWidget);
      expect(s.draft!.state, DraftState.failed);
      expect(s.draft!.lastError, 'network');
      expect(s.draft!.consentSlipPath, slip);

      // Back online: the upload carries the slip.
      s.repo.submitError = null;
      await _tap(tester, 'scout-upload-now');
      expect(s.repo.submitted.single.consentSlipPath, slip);
      expect(s.store.drafts, isEmpty);
    });

    testWidgets('the slip can be removed again', (tester) async {
      final s = _Setup();
      await s.store.saveDraft(recordedDraft()..consentSlipPath = '/tmp/slip.jpg');
      await s.pump(tester);
      await _tap(tester, 'consent-slip-remove');
      expect(_key('consent-manual'), findsOneWidget);
      expect(s.draft!.consentSlipPath, isNull);
    });

    testWidgets('camera failure is explained on the slip screen', (tester) async {
      final s = _Setup(cameraFails: true);
      await s.pump(tester);
      await _tap(tester, 'consent-manual');
      expect(find.text("The camera isn't available."), findsOneWidget);
      expect(tester.widget<ButtonStyleButton>(_key('slip-photograph')).onPressed, isNull);
    });
  });

  testWidgets('the checklist refuses to queue without consent or a slip', (tester) async {
    final s = _Setup();
    await s.store.saveDraft(recordedDraft());
    await s.pump(tester);
    await _tap(tester, 'scout-open-checklist');
    await _tap(tester, 'checklist-submit');
    expect(find.text("Record the landlord's consent before submitting."), findsOneWidget);
    expect(find.byType(ChecklistScreen), findsOneWidget);
    expect(s.draft!.state, DraftState.editing);
    expect(s.repo.submitted, isEmpty);
  });
}
