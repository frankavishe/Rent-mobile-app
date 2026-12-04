import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/capture_service.dart';
import 'package:dalali/core/location_service.dart';
import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/scout/capture_screen.dart';
import 'package:dalali/features/scout/checklist_screen.dart';
import 'package:dalali/features/scout/models.dart';
import 'package:dalali/features/scout/scout_providers.dart';
import 'package:dalali/features/scout/scout_repository.dart';
import 'package:dalali/features/scout/visit_queue.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'helpers.dart';

class _Setup {
  _Setup({LocationFix? fix, LocationUnavailable? locationError})
    : location = FakeLocationService(fix: fix, error: locationError);

  final store = MemoryQueueStore();
  final repo = FakeScoutRepository();
  final capture = FakeCaptureService();
  final FakeLocationService location;

  /// Opens [screen] (`capture` or `checklist`) on top of a home page so it can pop.
  Future<void> pump(WidgetTester tester, String screen) async {
    tester.view.physicalSize = const Size(800, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final router = GoRouter(
      initialLocation: '/$screen',
      routes: [
        GoRoute(
          path: '/',
          // Like AssignmentScreen underneath: it keeps the assignments loaded.
          builder: (_, _) => Consumer(
            builder: (_, ref, _) {
              ref.watch(assignmentsProvider);
              return const Scaffold(body: Text('assignment page'));
            },
          ),
          routes: [
            GoRoute(path: 'capture', builder: (_, _) => const CaptureScreen(assignmentId: 1)),
            GoRoute(path: 'checklist', builder: (_, _) => const ChecklistScreen(assignmentId: 1)),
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
          locationServiceProvider.overrideWithValue(location),
          captureServiceProvider.overrideWith((ref) => capture),
        ],
      ),
    );
    await tester.pumpAndSettle();
  }

  VisitDraft? get draft => store.drafts[1] == null ? null : VisitDraft.fromJson(store.drafts[1]!);
}

/// A fix [metres] north of the request pin (1° latitude ≈ 110,574 m here).
LocationFix fixNorth(double metres, {double accuracy = 8}) => LocationFix(
  lat: pinFix.lat + metres / 110574,
  lng: pinFix.lng,
  accuracyM: accuracy,
  timestamp: pinFix.timestamp,
);

Future<void> _tapRecord(WidgetTester tester) async {
  await tester.tap(find.byKey(const ValueKey('scout-record')));
  // Not pumpAndSettle: a running recording ticks every second.
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 500));
}

Future<void> _stop(WidgetTester tester) async {
  await tester.tap(find.byKey(const ValueKey('scout-stop')));
  await tester.pumpAndSettle();
}

void main() {
  group('capture', () {
    testWidgets('recording is blocked when location is off', (tester) async {
      final s = _Setup(locationError: const LocationUnavailable(LocationProblem.serviceOff));
      await s.pump(tester, 'capture');
      await _tapRecord(tester);
      expect(find.byKey(const ValueKey('scout-capture-blocked')), findsOneWidget);
      expect(find.textContaining('Turn on location'), findsOneWidget);
      expect(s.capture.recording, isFalse);
      expect(s.draft, isNull);
    });

    testWidgets('recording is blocked when permission is denied', (tester) async {
      final s = _Setup(locationError: const LocationUnavailable(LocationProblem.denied));
      await s.pump(tester, 'capture');
      await _tapRecord(tester);
      expect(find.textContaining('Allow location access'), findsOneWidget);
      expect(s.capture.recording, isFalse);
    });

    testWidgets('a good fix at the pin records a video with poster and fix', (tester) async {
      final s = _Setup();
      await s.pump(tester, 'capture');
      await _tapRecord(tester);
      expect(s.capture.recording, isTrue);
      expect(find.byKey(const ValueKey('scout-countdown')), findsOneWidget);
      expect(find.text('3:00 left'), findsOneWidget);
      await tester.pump(const Duration(seconds: 1));
      expect(find.text('2:59 left'), findsOneWidget);

      await _stop(tester);
      expect(s.capture.recording, isFalse);
      final draft = s.draft!;
      expect(draft.videos, hasLength(1));
      expect(draft.videos.single.path, endsWith('.mp4'));
      expect(draft.videos.single.posterPath, endsWith('.jpg'));
      expect(draft.fix!.lat, pinFix.lat);
      expect(draft.mismatchExplanation, isEmpty);
      expect(draft.state, DraftState.editing);
    });

    testWidgets('recording stops by itself after 3 minutes', (tester) async {
      final s = _Setup();
      await s.pump(tester, 'capture');
      await _tapRecord(tester);
      await tester.pump(const Duration(minutes: 3));
      await tester.pumpAndSettle();
      expect(s.capture.recording, isFalse);
      expect(s.draft!.videos, hasLength(1));
    });

    testWidgets('a poor fix asks to wait, and "record anyway" records', (tester) async {
      final s = _Setup(fix: fixNorth(0, accuracy: 250));
      await s.pump(tester, 'capture');
      await _tapRecord(tester);
      expect(find.text('Weak GPS signal'), findsOneWidget);
      expect(find.textContaining('about 250 m'), findsOneWidget);

      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(s.capture.recording, isFalse);

      await _tapRecord(tester);
      await tester.tap(find.byKey(const ValueKey('scout-record-anyway')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(s.capture.recording, isTrue);
      await _stop(tester);
      expect(s.draft!.fix!.accuracyM, 250);
    });

    testWidgets('far from the pin requires an explanation', (tester) async {
      final s = _Setup(fix: fixNorth(400));
      await s.pump(tester, 'capture');
      await _tapRecord(tester);
      expect(find.text('Far from the pin'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('scout-mismatch-continue')));
      await tester.pump();
      expect(find.text('Required'), findsOneWidget);
      expect(s.capture.recording, isFalse);

      await tester.enterText(find.byKey(const ValueKey('scout-mismatch-explanation')), 'Pin is on the main road');
      await tester.tap(find.byKey(const ValueKey('scout-mismatch-continue')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(s.capture.recording, isTrue);
      await _stop(tester);
      expect(s.draft!.mismatchExplanation, 'Pin is on the main road');
    });

    testWidgets('cancelling the explanation does not record', (tester) async {
      final s = _Setup(fix: fixNorth(400));
      await s.pump(tester, 'capture');
      await _tapRecord(tester);
      await tester.tap(find.text('Cancel'));
      await tester.pumpAndSettle();
      expect(s.capture.recording, isFalse);
    });

    testWidgets('within 150 m needs no explanation', (tester) async {
      final s = _Setup(fix: fixNorth(140));
      await s.pump(tester, 'capture');
      await _tapRecord(tester);
      expect(find.text('Far from the pin'), findsNothing);
      expect(s.capture.recording, isTrue);
      await _stop(tester);
    });

    testWidgets('at most 2 videos; photos are optional', (tester) async {
      final s = _Setup();
      await s.pump(tester, 'capture');
      for (var i = 0; i < 2; i++) {
        await _tapRecord(tester);
        await _stop(tester);
      }
      final record = tester.widget<FilledButton>(find.byKey(const ValueKey('scout-record')));
      expect(record.onPressed, isNull);
      expect(find.textContaining('most videos allowed'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('scout-take-photo')));
      await tester.pumpAndSettle();
      expect(s.draft!.photos, hasLength(1));
      expect(find.text('2 of 2 videos, 1 photos'), findsOneWidget);
    });
  });

  group('checklist', () {
    testWidgets('validates required fields and the rent range', (tester) async {
      final s = _Setup();
      await s.store.saveDraft(VisitDraft(assignmentId: 1, clientVisitId: 'visit-1', videos: recordedDraft().videos));
      await s.pump(tester, 'checklist');

      await tester.tap(find.byKey(const ValueKey('checklist-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Required'), findsNWidgets(2)); // title, landlord name
      expect(find.textContaining('10,000 to 10,000,000'), findsOneWidget);

      await tester.enterText(find.byKey(const ValueKey('checklist-rent')), '9999');
      await tester.tap(find.byKey(const ValueKey('checklist-submit')));
      await tester.pumpAndSettle();
      expect(find.textContaining('10,000 to 10,000,000'), findsOneWidget);
      expect(s.repo.submitted, isEmpty);
    });

    testWidgets('submitting queues the draft and uploads it', (tester) async {
      final s = _Setup();
      await s.store.saveDraft(VisitDraft(assignmentId: 1, clientVisitId: 'visit-1', videos: recordedDraft().videos, fix: pinFix));
      await s.pump(tester, 'checklist');

      // Prefilled from the assignment: type master, neighbourhood Sinza Mori.
      expect(find.text('Sinza Mori'), findsOneWidget);
      await tester.enterText(find.byKey(const ValueKey('checklist-title')), 'Master room, Sinza Mori');
      await tester.enterText(find.byKey(const ValueKey('checklist-landlord')), 'Mama Rehema');
      await tester.enterText(find.byKey(const ValueKey('checklist-rent')), '180000');
      await tester.tap(find.byKey(const ValueKey('checklist-water-shared_tap')));
      await tester.tap(find.text('Tiles'));
      await tester.tap(find.byKey(const ValueKey('checklist-submit')));
      await tester.pumpAndSettle();

      expect(find.text('assignment page'), findsOneWidget);
      final sent = s.repo.submitted.single;
      expect(sent.clientVisitId, 'visit-1');
      expect(sent.title, 'Master room, Sinza Mori');
      expect(sent.landlordName, 'Mama Rehema');
      expect(sent.rentTsh, 180000);
      expect(sent.listingType, 'master');
      expect(sent.neighborhood, 'sinza-mori');
      expect(sent.waterSource, 'shared_tap');
      expect(sent.amenities, ['tiles']);
      expect(s.store.drafts, isEmpty);
    });

    testWidgets('offline submit keeps the draft waiting', (tester) async {
      final s = _Setup();
      s.repo.submitError = ApiException('network');
      await s.store.saveDraft(recordedDraft());
      await s.pump(tester, 'checklist');
      await tester.tap(find.byKey(const ValueKey('checklist-submit')));
      await tester.pumpAndSettle();
      expect(find.text('assignment page'), findsOneWidget);
      expect(s.draft!.state, DraftState.failed);
      expect(s.draft!.lastError, 'network');
    });
  });
}
