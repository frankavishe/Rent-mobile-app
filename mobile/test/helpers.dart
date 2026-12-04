import 'dart:io';

import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/capture_service.dart';
import 'package:dalali/core/location_service.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/auth/models.dart';
import 'package:dalali/features/favourites/favourites_repository.dart';
import 'package:dalali/features/landlord_request/landlord_request_repository.dart';
import 'package:dalali/features/landlord_request/models.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/features/scout/models.dart';
import 'package:dalali/features/scout/scout_repository.dart';
import 'package:dalali/l10n/app_localizations.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

Map<String, dynamic> cardJson({
  int id = 1,
  String type = 'master',
  int rent = 150000,
  String neighborhood = 'Sinza Mori',
  bool favourite = false,
}) =>
    {
      'id': id,
      'title': 'Room $id',
      'listing_type': type,
      'rent_tsh': rent,
      'advance_months': 6,
      'neighborhood': {'slug': neighborhood.toLowerCase().replaceAll(' ', '-'), 'name': neighborhood},
      'landmark': '3 mins from Shekilango Rd',
      'thumbnail_url': null,
      'has_video': true,
      'verified_at': '2026-12-01T10:00:00+03:00',
      'is_favourite': favourite,
    };

Map<String, dynamic> detailJson({int id = 1}) => {
      ...cardJson(id: id),
      'description': 'Clean room near the main road',
      'amenities': ['tiles', 'private_toilet'],
      'luku_meter': 'own',
      'dawasa_water': true,
      'water_tank': true,
      'approx_lat': -6.777,
      'approx_lng': 39.225,
      'media': <dynamic>[],
    };

class FakeListingsRepository extends ListingsRepository {
  FakeListingsRepository({
    this.cards = const [],
    this.detail,
    this.error,
    this.pageSize = 20,
  }) : super(Dio());

  final List<ListingCard> cards;
  final ListingDetail? detail;
  final ApiException? error;
  final int pageSize;
  final List<ListingFilter> requestedFilters = [];

  @override
  Future<List<Neighborhood>> neighborhoods() async => [
        const Neighborhood(slug: 'sinza-mori', name: 'Sinza Mori', ward: 'Sinza', district: 'Ubungo', verifiedListingCount: 2),
      ];

  @override
  Future<PageResult<ListingCard>> listings(ListingFilter filter, {int page = 1}) async {
    requestedFilters.add(filter);
    if (error != null) throw error!;
    final matching = cards
        .where((c) => filter.types.isEmpty || filter.types.contains(c.listingType))
        .where((c) => filter.maxRent == null || c.rentTsh <= filter.maxRent!)
        .toList();
    final start = (page - 1) * pageSize;
    final items = matching.skip(start).take(pageSize).toList();
    return PageResult(items: items, hasNext: start + pageSize < matching.length, count: matching.length);
  }

  @override
  Future<ListingDetail> listing(int id) async {
    if (error != null) throw error!;
    return detail!;
  }
}

const testUser = AppUser(
  id: 1,
  phone: '+255712345678',
  fullName: '',
  role: 'tenant',
  preferredLanguage: 'sw',
);

/// Accepts code "123456"; anything else is `invalid_code`.
class FakeAuthRepository extends AuthRepository {
  FakeAuthRepository({this.requestError, this.meError, this.user = testUser}) : super(Dio());

  /// Returned by `me()`; change it to simulate a role change on the server.
  AppUser user;
  final ApiException? requestError;
  final ApiException? meError;
  final List<String> requestedPhones = [];
  final List<String> updatedLanguages = [];

  @override
  Future<OtpRequestResult> requestOtp(String phone) async {
    requestedPhones.add(phone);
    if (requestError != null) throw requestError!;
    return const OtpRequestResult(phone: '+255712345678', expiresIn: 300, resendIn: 60);
  }

  @override
  Future<AuthSession> verifyOtp(String phone, String code) async {
    if (code != '123456') throw ApiException('invalid_code', 'wrong', 400);
    return const AuthSession(access: 'access-1', refresh: 'refresh-1', user: testUser);
  }

  @override
  Future<AppUser> me() async {
    if (meError != null) throw meError!;
    return user;
  }

  @override
  Future<AppUser> updateMe({String? fullName, String? preferredLanguage}) async {
    if (preferredLanguage != null) updatedLanguages.add(preferredLanguage);
    return testUser;
  }
}

class FakeFavouritesRepository extends FavouritesRepository {
  FakeFavouritesRepository({List<FavouriteItem>? items, this.failWrites = false})
      : items = items ?? [],
        super(Dio());

  final List<FavouriteItem> items;
  final bool failWrites;
  final List<int> added = [];
  final List<int> removed = [];

  @override
  Future<PageResult<FavouriteItem>> list({int page = 1}) async =>
      PageResult(items: items, hasNext: false, count: items.length);

  @override
  Future<void> add(int listingId) async {
    if (failWrites) throw ApiException('network');
    added.add(listingId);
  }

  @override
  Future<void> remove(int listingId) async {
    if (failWrites) throw ApiException('network');
    removed.add(listingId);
    items.removeWhere((f) => f.listing.id == listingId);
  }
}

Map<String, dynamic> myRequestJson({
  int id = 1,
  String status = 'new',
  String type = 'master',
  String note = '',
  String rejectionReason = '',
}) =>
    {
      'id': id,
      'status': status,
      'listing_type': type,
      'note': note,
      'contact_phone': '+255712345678',
      'lat': -6.7766,
      'lng': 39.225,
      'created_at': '2026-12-04T09:00:00+03:00',
      'rejection_reason': rejectionReason,
    };

/// Records created requests; [createError] makes `create` fail with that error.
class FakeLandlordRequestRepository extends LandlordRequestRepository {
  FakeLandlordRequestRepository({List<MyRequest>? items, this.createError})
      : items = items ?? [],
        super(Dio());

  final List<MyRequest> items;
  ApiException? createError;
  final List<Map<String, dynamic>> created = [];

  @override
  Future<MyRequest> create({
    required double lat,
    required double lng,
    String? contactPhone,
    String? listingType,
    String? note,
  }) async {
    if (createError != null) throw createError!;
    created.add({'lat': lat, 'lng': lng, 'contact_phone': contactPhone, 'listing_type': listingType, 'note': note});
    final request = MyRequest.fromJson(
      myRequestJson(id: 100 + created.length, type: listingType ?? '', note: note ?? ''),
    );
    items.insert(0, request);
    return request;
  }

  @override
  Future<PageResult<MyRequest>> listMine({int page = 1}) async =>
      PageResult(items: List.of(items), hasNext: false, count: items.length);
}

/// Fix at the default request pin used by the backend fixtures (Sinza Mori).
final pinFix = LocationFix(
  lat: -6.7766,
  lng: 39.2250,
  accuracyM: 8,
  timestamp: DateTime.utc(2026, 12, 4, 9),
);

class FakeLocationService implements LocationService {
  FakeLocationService({LocationFix? fix, this.error}) : fix = fix ?? pinFix;

  LocationFix fix;
  LocationUnavailable? error;
  int calls = 0;

  @override
  Future<LocationFix> currentFix() async {
    calls++;
    if (error != null) throw error!;
    return fix;
  }
}

/// Writes tiny files to a temp folder instead of using the camera.
class FakeCaptureService implements CaptureService {
  FakeCaptureService({this.failInit = false});

  final bool failInit;
  final Directory dir = Directory.systemTemp.createTempSync('dalali_capture_');
  bool recording = false;
  bool disposed = false;
  int _n = 0;

  String _write(String ext) {
    final file = File('${dir.path}/capture_${_n++}.$ext')..writeAsBytesSync([0, 1, 2, 3]);
    return file.path;
  }

  @override
  Future<void> initialize() async {
    if (failInit) throw const CameraUnavailable('fake');
  }

  @override
  Widget preview() => const ColoredBox(color: Colors.black, child: SizedBox.expand());

  @override
  Future<String> takePoster() async => _write('jpg');

  @override
  Future<void> startRecording() async => recording = true;

  @override
  Future<String> stopRecording() async {
    recording = false;
    return _write('mp4');
  }

  @override
  Future<String> takePhoto() async => _write('jpg');

  @override
  Future<void> dispose() async => disposed = true;
}

const _delegates = [
  AppLocalizations.delegate,
  GlobalMaterialLocalizations.delegate,
  GlobalWidgetsLocalizations.delegate,
  GlobalCupertinoLocalizations.delegate,
];

/// Like [testApp] but with a GoRouter, for screens that navigate.
Widget testRouterApp(GoRouter router, {List overrides = const [], Locale locale = const Locale('en')}) {
  return ProviderScope(
    retry: (_, _) => null,
    overrides: [...overrides],
    child: MaterialApp.router(
      locale: locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: _delegates,
      routerConfig: router,
    ),
  );
}

Widget testApp(Widget child, {List overrides = const [], Locale locale = const Locale('en')}) {
  return ProviderScope(
    retry: (_, _) => null,
    overrides: [...overrides],
    child: MaterialApp(
      locale: locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: _delegates,
      home: child,
    ),
  );
}

const scoutUser = AppUser(
  id: 2,
  phone: '+255711000002',
  fullName: 'Asha Scout',
  role: 'scout',
  preferredLanguage: 'en',
);

Map<String, dynamic> assignmentJson({
  int id = 1,
  String status = 'assigned',
  String type = 'master',
  bool consent = true,
  String? area = 'Sinza Mori',
  String rejectionReason = '',
}) =>
    {
      'id': id,
      'status': status,
      'contact_phone': '+255754111222',
      'listing_type': type,
      'note': 'Blue gate',
      'pin_lat': -6.7766,
      'pin_lng': 39.2250,
      'area': area,
      'consent': consent ? {'method': 'sms', 'collected_at': '2026-12-04T09:10:00+03:00'} : null,
      'rejection_reason': rejectionReason,
      'assigned_at': '2026-12-04T08:00:00+03:00',
    };

const fakeConsentCode = '123456';

/// Serves [items]; records every uploaded draft. Set [listError] / [submitError] to fail.
class FakeScoutRepository extends ScoutRepository {
  FakeScoutRepository({List<Assignment>? items, this.listError, this.submitError})
      : items = items ?? [Assignment.fromJson(assignmentJson())],
        super(Dio());

  List<Assignment> items;
  ApiException? listError;
  ApiException? submitError;
  final List<VisitDraft> submitted = [];

  @override
  Future<PageResult<Assignment>> list({int page = 1}) async {
    if (listError != null) throw listError!;
    return PageResult(items: List.of(items), hasNext: false, count: items.length);
  }

  @override
  Future<Assignment> detail(int id) async => items.firstWhere((a) => a.id == id);

  /// Earnings returned by [earnings] (US5); empty by default.
  EarningsPage earningsPage = const EarningsPage(items: [], hasNext: false, pendingTotalTsh: 0, paidTotalTsh: 0);

  @override
  Future<EarningsPage> earnings({int page = 1}) async => earningsPage;

  /// Set to fail "send consent code" (e.g. `network`, `otp_rate_limited`).
  ApiException? sendError;
  final List<int> consentSends = [];
  final List<String> consentCodes = [];

  /// Accepts [fakeConsentCode] like the real server accepts the SMS'd code; marks the
  /// assignment as consented so a refresh shows it.
  @override
  Future<ConsentCodeSent> sendConsentCode(int assignmentId) async {
    if (sendError != null) throw sendError!;
    consentSends.add(assignmentId);
    return const ConsentCodeSent(phone: '+255754111222', expiresIn: 300, resendIn: 60);
  }

  @override
  Future<AssignmentConsent> verifyConsentCode(int assignmentId, String code) async {
    consentCodes.add(code);
    if (code != fakeConsentCode) throw ApiException('invalid_code', 'wrong', 400);
    final consent = AssignmentConsent(method: 'sms', collectedAt: DateTime.utc(2026, 12, 4, 7));
    items = [for (final a in items) a.id == assignmentId ? a.withConsent(consent) : a];
    return consent;
  }

  @override
  Future<VisitResult> submitVisit(VisitDraft draft) async {
    if (submitError != null) throw submitError!;
    submitted.add(draft.copy());
    return VisitResult(visitId: submitted.length, status: 'submitted', distanceM: 10, locationMismatch: false);
  }
}

/// A draft with one recorded video, ready for the checklist.
VisitDraft recordedDraft({int assignmentId = 1, DraftState state = DraftState.editing}) => VisitDraft(
      assignmentId: assignmentId,
      clientVisitId: 'visit-$assignmentId',
      videos: [const CapturedVideo(path: '/tmp/v.mp4', posterPath: '/tmp/p.jpg')],
      fix: pinFix,
      title: 'Master room',
      landlordName: 'Mama Rehema',
      listingType: 'master',
      neighborhood: 'sinza-mori',
      rentTsh: 180000,
      state: state,
    );
