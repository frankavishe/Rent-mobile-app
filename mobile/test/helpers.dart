import 'dart:io';

import 'package:dalali/core/api_client.dart';
import 'package:dalali/core/capture_service.dart';
import 'package:dalali/core/location_service.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/auth/models.dart';
import 'package:dalali/features/bills/bills_repository.dart';
import 'package:dalali/features/bills/models.dart' as bl;
import 'package:dalali/features/favourites/favourites_repository.dart';
import 'package:dalali/features/financing/financing_repository.dart';
import 'package:dalali/features/financing/models.dart' as fin;
import 'package:dalali/features/landlord_request/landlord_request_repository.dart';
import 'package:dalali/features/landlord_request/models.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/features/moving/models.dart' as mv;
import 'package:dalali/features/moving/moving_repository.dart';
import 'package:dalali/features/scout/models.dart';
import 'package:dalali/features/scout/scout_repository.dart';
import 'package:dalali/features/deals/deals_repository.dart';
import 'package:dalali/features/deals/models.dart' as dl;
import 'package:dalali/features/deposits/deposits_repository.dart';
import 'package:dalali/features/deposits/models.dart' as dep;
import 'package:dalali/features/rent/models.dart' as rt;
import 'package:dalali/features/rent/rent_repository.dart';
import 'package:dalali/features/signs/models.dart';
import 'package:dalali/features/signs/signs_repository.dart';
import 'package:dalali/features/viewings/models.dart';
import 'package:dalali/features/viewings/viewings_repository.dart';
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
}) => {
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
  FakeListingsRepository({this.cards = const [], this.detail, this.error, this.pageSize = 20}) : super(Dio());

  final List<ListingCard> cards;
  final ListingDetail? detail;
  final ApiException? error;
  final int pageSize;
  final List<ListingFilter> requestedFilters = [];

  @override
  Future<List<Neighborhood>> neighborhoods() async => [
    const Neighborhood(
      slug: 'sinza-mori',
      name: 'Sinza Mori',
      ward: 'Sinza',
      district: 'Ubungo',
      verifiedListingCount: 2,
    ),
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
  final List<String> updatedNames = [];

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
    if (fullName != null) {
      updatedNames.add(fullName);
      user = AppUser(
        id: user.id,
        phone: user.phone,
        fullName: fullName,
        role: user.role,
        preferredLanguage: user.preferredLanguage,
      );
      return user;
    }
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
}) => {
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
    created.add({
      'lat': lat,
      'lng': lng,
      'contact_phone': contactPhone,
      'listing_type': listingType,
      'note': note,
    });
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
final pinFix = LocationFix(lat: -6.7766, lng: 39.2250, accuracyM: 8, timestamp: DateTime.utc(2026, 12, 4, 9));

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
}) => {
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
  EarningsPage earningsPage = const EarningsPage(
    items: [],
    hasNext: false,
    pendingTotalTsh: 0,
    paidTotalTsh: 0,
  );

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
    return VisitResult(
      visitId: submitted.length,
      status: 'submitted',
      distanceM: 10,
      locationMismatch: false,
    );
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

// --- Phase 3: viewings ---

const namedUser = AppUser(
  id: 1,
  phone: '+255712345678',
  fullName: 'Asha Mwinyi',
  role: 'tenant',
  preferredLanguage: 'en',
);

Map<String, dynamic> slotJson(String day, String time) => {
  'starts_at': '${day}T$time:00+03:00',
  'ends_at': '${day}T$time:30+03:00',
};

/// Two days of free slots (Dar es Salaam time).
List<SlotDay> sampleSlots() => [
  SlotDay.fromJson({
    'date': '2026-12-07',
    'slots': [slotJson('2026-12-07', '09:00'), slotJson('2026-12-07', '10:00')],
  }),
  SlotDay.fromJson({
    'date': '2026-12-08',
    'slots': [slotJson('2026-12-08', '15:00')],
  }),
];

/// A booking; [startsAt] defaults to 3 days from now so it is always upcoming.
Map<String, dynamic> viewingJson({
  int id = 31,
  String status = 'confirmed',
  String? startsAt,
  bool canCancel = true,
  bool revealed = false,
  int listingId = 1,
  Map<String, dynamic>? deposit,
  String? holdExpiresAt,
  bool canTakeRoom = false,
  int? dealId,
}) {
  final start = startsAt != null
      ? DateTime.parse(startsAt)
      : DateTime.now().toUtc().add(const Duration(days: 3));
  return {
    'id': id,
    'status': status,
    'starts_at': startsAt ?? start.toIso8601String(),
    'ends_at': start.add(const Duration(minutes: 30)).toIso8601String(),
    'listing': {
      'id': listingId,
      'title': 'Room $listingId',
      'neighborhood': {'slug': 'sinza-mori', 'name': 'Sinza Mori'},
      'landmark': '3 mins from Shekilango Rd',
      'thumbnail_url': null,
    },
    'can_cancel': canCancel,
    'location_revealed': revealed,
    'exact_lat': revealed ? -6.776543 : null,
    'exact_lng': revealed ? 39.224987 : null,
    'hold_expires_at': holdExpiresAt,
    'deposit': deposit,
    'can_take_room': canTakeRoom,
    'deal_id': dealId,
    'created_at': '2026-12-04T09:00:00+03:00',
  };
}

/// A booking's deposit summary as the API returns it.
Map<String, dynamic> depositSummaryJson({
  int id = 12,
  String status = 'held',
  int amount = 5000,
  String provider = 'mpesa',
}) => {
  'id': id,
  'status': status,
  'amount_tsh': amount,
  'provider': provider,
  'payer_phone_masked': '•••• 456',
};

/// In-memory viewings API. [bookError]/[cancelError] make those calls fail.
class FakeViewingsRepository extends ViewingsRepository {
  FakeViewingsRepository({List<SlotDay>? days, List<MyViewing>? upcoming, List<MyViewing>? past})
    : days = days ?? sampleSlots(),
      upcoming = upcoming ?? [],
      past = past ?? [],
      super(Dio());

  List<SlotDay> days;
  int depositAmountTsh = 5000;
  final List<MyViewing> upcoming;
  final List<MyViewing> past;
  ApiException? bookError;
  ApiException? cancelError;
  final List<(int, String)> booked = [];
  final List<(WalletProvider, String)> payments = [];
  final List<int> cancelled = [];
  int slotCalls = 0;

  @override
  Future<SlotsResult> slots(int listingId) async {
    slotCalls++;
    return SlotsResult(days: days, depositAmountTsh: depositAmountTsh);
  }

  @override
  Future<MyViewing> book({
    required int listingId,
    required String startsAt,
    required WalletProvider provider,
    required String payerPhone,
  }) async {
    final error = bookError;
    if (error != null) {
      bookError = null;
      throw error;
    }
    booked.add((listingId, startsAt));
    payments.add((provider, payerPhone));
    final v = MyViewing.fromJson(
      viewingJson(
        id: 100 + booked.length,
        status: 'awaiting_payment',
        startsAt: startsAt,
        listingId: listingId,
        holdExpiresAt: DateTime.now().toUtc().add(const Duration(minutes: 10)).toIso8601String(),
        deposit: depositSummaryJson(
          id: 100 + booked.length,
          status: 'awaiting_payment',
          amount: depositAmountTsh,
          provider: provider.api,
        ),
      ),
    );
    upcoming.add(v);
    return v;
  }

  /// Settles a booking's deposit as the provider would: confirmed or expired.
  void settle(int id, {bool ok = true}) {
    final current = upcoming.firstWhere((v) => v.id == id);
    final settled = MyViewing.fromJson(
      viewingJson(
        id: id,
        status: ok ? 'confirmed' : 'expired',
        startsAt: current.startsAt.toIso8601String(),
        listingId: current.listing.id,
        canCancel: ok,
        deposit: depositSummaryJson(
          id: id,
          status: ok ? 'held' : 'payment_failed',
          amount: current.deposit?.amountTsh ?? 5000,
        ),
      ),
    );
    upcoming[upcoming.indexOf(current)] = settled;
  }

  @override
  Future<PageResult<MyViewing>> mine({required String scope, int page = 1}) async {
    final items = scope == 'past' ? past : upcoming;
    return PageResult(items: List.of(items), hasNext: false, count: items.length);
  }

  @override
  Future<MyViewing> viewing(int id) async => [
    ...upcoming,
    ...past,
  ].firstWhere((v) => v.id == id, orElse: () => throw ApiException('not_found', null, 404));

  @override
  Future<MyViewing> cancel(int id) async {
    if (cancelError != null) throw cancelError!;
    cancelled.add(id);
    final current = upcoming.firstWhere((v) => v.id == id);
    upcoming.remove(current);
    final json = viewingJson(
      id: id,
      status: 'cancelled_tenant',
      startsAt: current.startsAt.toIso8601String(),
      canCancel: false,
    );
    final cancelledViewing = MyViewing.fromJson(json);
    past.insert(0, cancelledViewing);
    return cancelledViewing;
  }
}

// --- Phase 4: deposits ---

/// One deposit as `GET /me/deposits/` returns it.
Map<String, dynamic> depositJson({
  int id = 12,
  String status = 'held',
  int amount = 5000,
  String provider = 'mpesa',
  int viewingId = 31,
  String title = 'Master room near Shekilango',
}) => {
  'id': id,
  'status': status,
  'amount_tsh': amount,
  'provider': provider,
  'payer_phone_masked': '•••• 456',
  'created_at': '2026-12-04T09:00:00+03:00',
  'settled_at': null,
  'viewing': {'id': viewingId, 'starts_at': '2026-12-07T10:00:00+03:00', 'status': 'confirmed'},
  'listing': {
    'id': 1,
    'title': title,
    'neighborhood': {'slug': 'sinza-mori', 'name': 'Sinza Mori'},
  },
};

/// In-memory deposits API.
class FakeDepositsRepository extends DepositsRepository {
  FakeDepositsRepository({List<Map<String, dynamic>>? deposits, this.creditTotalTsh = 0})
    : deposits = deposits ?? [],
      super(Dio());

  final List<Map<String, dynamic>> deposits;
  int creditTotalTsh;
  int calls = 0;

  @override
  Future<dep.DepositsPage> mine({int page = 1}) async {
    calls++;
    return dep.DepositsPage(
      items: [for (final d in deposits) dep.Deposit.fromJson(d)],
      hasNext: false,
      creditTotalTsh: creditTotalTsh,
    );
  }
}

// --- Phase 5: deals ---

const testNida = '19900101123450000123';

/// A deal as `GET /me/deals/<id>/` returns it. Amounts are null while `requested`.
Map<String, dynamic> dealJson({
  int id = 7,
  String status = 'offered',
  int rent = 150000,
  int months = 6,
  int commission = 37500,
  int credit = 5000,
  Map<String, dynamic>? payment,
  Map<String, dynamic>? refund,
  String leaseStatus = 'draft',
  String? cancelReason,
  String? landlordSignBy,
  String? fundedBy,
  String lenderName = '',
}) {
  final requested = status == 'requested';
  return {
    'id': id,
    'reference': 'DL-2026-${id.toString().padLeft(6, '0')}',
    'status': status,
    'listing': {
      'id': 1,
      'title': 'Master room near Shekilango',
      'neighborhood': {'slug': 'sinza-mori', 'name': 'Sinza Mori'},
      'landmark': '3 mins from Shekilango Rd',
      'thumbnail_url': null,
    },
    'move_in_date': requested ? null : '2026-12-21',
    'rent_tsh': requested ? null : rent,
    'advance_months': requested ? null : months,
    'commission_tsh': requested ? null : commission,
    'credit_tsh': requested ? null : credit,
    'total_tsh': requested ? null : rent * months + commission - credit,
    'offer_expires_at': requested
        ? null
        : DateTime.now().toUtc().add(const Duration(hours: 40)).toIso8601String(),
    'landlord_sign_by': landlordSignBy,
    'lease': requested
        ? null
        : {
            'status': leaseStatus,
            'body_sw': 'MKATABA WA PANGO\nKodi: TSh 150,000 kwa mwezi.',
            'body_en': 'TENANCY AGREEMENT\nRent: TSh 150,000 per month.',
            'url': 'http://testserver/lease/abc/',
            'signatures': <dynamic>[],
          },
    'payment': payment,
    'refund': refund,
    'cancel_reason': cancelReason,
    'created_at': '2026-12-04T09:00:00+03:00',
    'funded_by': fundedBy,
    'lender_name': lenderName,
  };
}

Map<String, dynamic> dealPaymentJson({
  String status = 'pending',
  String method = 'mpesa',
  int amount = 932500,
}) => {
  'status': status,
  'method': method,
  'payer_phone_masked': method == 'bank' ? null : '•••• 678',
  'bank': method == 'bank'
      ? {
          'bank_name': 'CRDB Bank',
          'account_name': 'Digital Dalali Ltd',
          'account_number': '0150000000000',
          'reference': 'DD-7-AB12',
        }
      : null,
  'amount_tsh': amount,
};

/// In-memory deals API. Accepts code `123456`; NIDA numbers come from [nidaRegistry].
class FakeDealsRepository extends DealsRepository {
  FakeDealsRepository({List<Map<String, dynamic>>? deals, this.profileName = 'Asha Mwinyi'})
    : deals = {for (final d in deals ?? <Map<String, dynamic>>[]) d['id'] as int: d},
      super(Dio());

  final Map<int, Map<String, dynamic>> deals;
  final Map<String, String> nidaRegistry = {testNida: 'Asha Mwinyi'};
  final String profileName;
  final Set<int> _verified = {};
  final List<int> created = [];
  final List<(int, dl.DealMethod, String?)> payments = [];
  ApiException? createError;
  ApiException? payError;

  Map<String, dynamic> _find(int id) => deals[id] ?? (throw ApiException('not_found', 'Not found.', 404));

  @override
  Future<PageResult<dl.DealSummary>> list({int page = 1}) async {
    final items = deals.values.toList()..sort((a, b) => (b['id'] as int).compareTo(a['id'] as int));
    return PageResult(
      items: [for (final d in items) dl.DealSummary.fromJson(d)],
      hasNext: false,
      count: items.length,
    );
  }

  @override
  Future<dl.Deal> get(int id) async => dl.Deal.fromJson(_find(id));

  @override
  Future<dl.Deal> create(int bookingId) async {
    if (createError != null) throw createError!;
    created.add(bookingId);
    final id = 500 + created.length;
    deals[id] = dealJson(id: id, status: 'requested');
    return dl.Deal.fromJson(deals[id]!);
  }

  @override
  Future<dl.SignStart> signStart(int id, String nida) async {
    _find(id);
    final digits = nida.replaceAll(RegExp(r'[\s-]'), '');
    if (!RegExp(r'^\d{20}$').hasMatch(digits)) throw ApiException('invalid_nida', null, 400);
    final name = nidaRegistry[digits];
    if (name == null) throw ApiException('nida_not_found', null, 404);
    if (name.split(' ').last != profileName.split(' ').last) {
      throw ApiException('nida_name_mismatch', null, 409);
    }
    _verified.add(id);
    return dl.SignStart(verifiedName: name, codeSent: true);
  }

  @override
  Future<dl.Deal> sign(int id, String code) async {
    final d = _find(id);
    if (!_verified.contains(id)) throw ApiException('not_verified', null, 409);
    if (code != '123456') throw ApiException('invalid_code', null, 400);
    d['status'] = 'tenant_signed';
    (d['lease'] as Map)['status'] = 'tenant_signed';
    return dl.Deal.fromJson(d);
  }

  @override
  Future<dl.Deal> pay(int id, dl.DealMethod method, String? payerPhone) async {
    if (payError != null) throw payError!;
    final d = _find(id);
    payments.add((id, method, payerPhone));
    d['payment'] = dealPaymentJson(method: method.api, amount: d['total_tsh'] as int);
    return dl.Deal.fromJson(d);
  }

  /// Settles the pending payment as the provider would.
  void settle(int id, {bool ok = true}) {
    final d = _find(id);
    (d['payment'] as Map)['status'] = ok ? 'succeeded' : 'failed';
    if (ok) {
      d['status'] = 'paid';
      d['landlord_sign_by'] = DateTime.now().toUtc().add(const Duration(days: 3)).toIso8601String();
    }
  }
}

// --- Phase 6: gate signs ---

Map<String, dynamic> signJson({
  String code = 'ABCD-EFGH',
  String state = 'available',
  int? listingId = 7,
  List<Map<String, dynamic>> suggestions = const [],
}) => {
  'code': code,
  'state': state,
  'listing_id': state == 'available' ? listingId : null,
  'suggestions': suggestions,
};

/// In-memory sign lookups keyed by normalized code; records each call's `scan` flag.
class FakeSignsRepository extends SignsRepository {
  FakeSignsRepository([Map<String, Map<String, dynamic>>? signs])
    : signs = signs ?? {'ABCDEFGH': signJson()},
      super(Dio());

  final Map<String, Map<String, dynamic>> signs;
  final List<(String, bool)> calls = [];
  ApiException? error;

  @override
  Future<SignResolution> resolve(String code, {bool scan = false}) async {
    calls.add((code, scan));
    if (error != null) throw error!;
    final key = code.toUpperCase().replaceAll(RegExp(r'[\s-]'), '');
    final json = signs[key];
    if (json == null) throw ApiException('sign_not_found', 'Sign not found.', 404);
    return SignResolution.fromJson(json);
  }
}

// --- Phase 6: rent management ---

Map<String, dynamic> rentMonthJson({
  int id = 41,
  String dueDate = '2027-03-01',
  int amount = 250000,
  String status = 'open',
  String displayStatus = 'due',
  String? paidAt,
  String method = '',
  int daysLeft = 2,
  int daysLate = 0,
  bool payable = true,
}) => {
  'id': id,
  'due_date': dueDate,
  'amount_tsh': amount,
  'status': status,
  'display_status': displayStatus,
  'paid_at': paidAt,
  'method': method,
  'days_left': daysLeft,
  'days_late': daysLate,
  'payable': payable,
};

Map<String, dynamic> rentJson({
  int id = 3,
  String status = 'active',
  int rent = 250000,
  Map<String, dynamic>? nextMonth,
  bool noNextMonth = false,
}) => {
  'id': id,
  'deal_id': 9,
  'deal_reference': 'DL-2026-000009',
  'listing': {
    'id': 7,
    'title': 'Master room near Shekilango',
    'neighborhood': {'slug': 'sinza-mori', 'name': 'Sinza Mori'},
    'landmark': '',
    'thumbnail_url': null,
  },
  'status': status,
  'rent_tsh': rent,
  'next_month': noNextMonth ? null : (nextMonth ?? rentMonthJson()),
  'ended_at': status == 'ended' ? '2027-04-01T09:00:00+03:00' : null,
};

Map<String, dynamic> rentPaymentJson({
  int id = 55,
  int monthId = 41,
  String status = 'pending',
  String monthStatus = 'open',
  String method = 'mpesa',
  int amount = 250000,
}) => {
  'id': id,
  'month_id': monthId,
  'status': status,
  'month_status': monthStatus,
  'method': method,
  'amount_tsh': amount,
  'payer_phone_masked': method == 'bank' ? null : '+255 7•• ••• 678',
  'bank': method == 'bank'
      ? {
          'bank_name': 'CRDB Bank',
          'account_name': 'Digital Dalali Ltd',
          'account_number': '0150000000000',
          'reference': 'RM-41-9F2C',
        }
      : null,
  'created_at': '2027-02-27T09:00:00+03:00',
};

/// In-memory rent API: tenancies, their months and payments; [settle] plays the provider.
class FakeRentRepository extends RentRepository {
  FakeRentRepository({List<Map<String, dynamic>>? tenancies, Map<int, List<Map<String, dynamic>>>? months})
    : tenancies = tenancies ?? [rentJson()],
      monthsByTenancy = months ?? {},
      super(Dio());

  final List<Map<String, dynamic>> tenancies;
  final Map<int, List<Map<String, dynamic>>> monthsByTenancy;
  final Map<int, Map<String, dynamic>> paymentsById = {};
  final List<(int, dl.DealMethod, String?)> payments = [];
  ApiException? payError;

  @override
  Future<PageResult<rt.ManagedTenancy>> myRent({int page = 1}) async => PageResult(
    items: [for (final t in tenancies) rt.ManagedTenancy.fromJson(t)],
    hasNext: false,
    count: tenancies.length,
  );

  @override
  Future<PageResult<rt.RentMonth>> months(int tenancyId, {int page = 1}) async {
    final items = monthsByTenancy[tenancyId] ?? const [];
    return PageResult(
      items: [for (final m in items) rt.RentMonth.fromJson(m)],
      hasNext: false,
      count: items.length,
    );
  }

  @override
  Future<rt.RentPayment> pay(int monthId, dl.DealMethod method, String? payerPhone) async {
    if (payError != null) throw payError!;
    payments.add((monthId, method, payerPhone));
    final id = 55 + paymentsById.length;
    final amount =
        tenancies
                .map((t) => t['next_month'] as Map<String, dynamic>?)
                .firstWhere((m) => m?['id'] == monthId, orElse: () => null)?['amount_tsh']
            as int? ??
        250000;
    paymentsById[id] = rentPaymentJson(id: id, monthId: monthId, method: method.api, amount: amount);
    return rt.RentPayment.fromJson(paymentsById[id]!);
  }

  @override
  Future<rt.RentPayment> payment(int id) async =>
      rt.RentPayment.fromJson(paymentsById[id] ?? (throw ApiException('not_found', null, 404)));

  /// Settles a pending payment; a success marks its month paid.
  void settle(int id, {bool ok = true}) {
    final p = paymentsById[id]!;
    p['status'] = ok ? 'succeeded' : 'failed';
    if (ok) {
      p['month_status'] = 'paid';
      for (final t in tenancies) {
        final next = t['next_month'] as Map<String, dynamic>?;
        if (next?['id'] == p['month_id']) t['next_month'] = null;
      }
    }
  }
}

// --- Phase 7: bill pay ---

Map<String, dynamic> billPurchaseJson({
  int id = 31,
  String kind = 'luku',
  String number = '01234567890',
  int amount = 10000,
  int fee = 500,
  String status = 'awaiting_payment',
  String token = '',
  String units = '',
  String receipt = '',
  String provider = 'mpesa',
}) => {
  'id': id,
  'kind': kind,
  'number': number,
  'customer_name': 'ASHA MWINYI',
  'amount_tsh': amount,
  'fee_tsh': fee,
  'total_tsh': amount + fee,
  'status': status,
  'token': token,
  'units': units,
  'receipt': receipt,
  'provider': provider,
  'payer_phone_masked': '+255 7•• ••• 678',
  'created_at': '2026-12-10T10:00:00+03:00',
  'delivered_at': null,
  'refunded_at': null,
};

Map<String, dynamic> savedAccountJson({
  int id = 3,
  String kind = 'luku',
  String number = '01234567890',
  String nickname = 'Nyumbani',
}) => {'id': id, 'kind': kind, 'number': number, 'nickname': nickname, 'customer_name': 'ASHA MWINYI'};

/// In-memory bill pay. Known numbers: anything in [customers]; [outstanding] is the DAWASA bill.
class FakeBillsRepository extends BillsRepository {
  FakeBillsRepository({
    List<Map<String, dynamic>>? accounts,
    List<Map<String, dynamic>>? purchases,
    this.outstanding = 23500,
    this.lookupError,
  }) : accountsJson = accounts ?? [],
       super(Dio()) {
    for (final p in purchases ?? const <Map<String, dynamic>>[]) {
      purchasesById[p['id'] as int] = p;
    }
  }

  final List<Map<String, dynamic>> accountsJson;
  final Map<int, Map<String, dynamic>> purchasesById = {};
  int outstanding;
  ApiException? lookupError;
  ApiException? buyError;

  /// (kind, number, amount, wallet, phone) of every purchase started.
  final List<(String, String, int, String, String)> bought = [];

  /// (purchase id, wallet, phone) of every retried payment.
  final List<(int, String, String)> payments = [];
  final List<(String, String, String)> saved = [];

  @override
  Future<bl.BillSettings> settings() async => bl.BillSettings.fromJson(const {
    'fee_tsh': 500,
    'luku_min_tsh': 1000,
    'luku_max_tsh': 500000,
    'dawasa_min_tsh': 1000,
  });

  @override
  Future<bl.BillLookup> lookup(bl.BillKind kind, String number) async {
    if (lookupError != null) throw lookupError!;
    return bl.BillLookup.fromJson({
      'kind': kind.api,
      'number': number.replaceAll(RegExp(r'\D'), ''),
      'customer_name': 'ASHA MWINYI',
      'outstanding_tsh': kind == bl.BillKind.dawasa ? outstanding : null,
    });
  }

  @override
  Future<bl.BillPurchase> buy({
    required bl.BillKind kind,
    required String number,
    required int amountTsh,
    required WalletProvider wallet,
    required String payerPhone,
  }) async {
    if (buyError != null) throw buyError!;
    bought.add((kind.api, number, amountTsh, wallet.api, payerPhone));
    final id = 31 + purchasesById.length;
    purchasesById[id] = billPurchaseJson(
      id: id,
      kind: kind.api,
      number: number,
      amount: amountTsh,
      provider: wallet.api,
    );
    return bl.BillPurchase.fromJson(purchasesById[id]!);
  }

  @override
  Future<bl.BillPurchase> pay(int id, WalletProvider wallet, String payerPhone) async {
    payments.add((id, wallet.api, payerPhone));
    final p = purchasesById[id]!;
    p['status'] = 'awaiting_payment';
    p['provider'] = wallet.api;
    return bl.BillPurchase.fromJson(p);
  }

  @override
  Future<bl.BillPurchase> purchase(int id) async =>
      bl.BillPurchase.fromJson(purchasesById[id] ?? (throw ApiException('not_found', null, 404)));

  @override
  Future<PageResult<bl.BillPurchase>> purchases({int page = 1}) async {
    final items = purchasesById.values.toList().reversed.toList();
    return PageResult(
      items: [for (final p in items) bl.BillPurchase.fromJson(p)],
      hasNext: false,
      count: items.length,
    );
  }

  @override
  Future<List<bl.SavedAccount>> accounts() async => [
    for (final a in accountsJson) bl.SavedAccount.fromJson(a),
  ];

  @override
  Future<bl.SavedAccount> saveAccount(bl.BillKind kind, String number, String nickname) async {
    saved.add((kind.api, number, nickname));
    final json = savedAccountJson(
      id: 3 + accountsJson.length,
      kind: kind.api,
      number: number,
      nickname: nickname,
    );
    accountsJson.add(json);
    return bl.SavedAccount.fromJson(json);
  }

  @override
  Future<void> deleteAccount(int id) async => accountsJson.removeWhere((a) => a['id'] == id);

  /// Settles the wallet prompt: ok delivers (LUKU token / DAWASA receipt), else payment_failed.
  void settle(int id, {bool ok = true}) {
    final p = purchasesById[id]!;
    if (!ok) {
      p['status'] = 'payment_failed';
      return;
    }
    p['status'] = 'delivered';
    if (p['kind'] == 'luku') {
      p['token'] = '12345678901234567890';
      p['units'] = '28.4';
    } else {
      p['receipt'] = 'DW-778899';
    }
  }
}

// --- Phase 7: moving ---

Map<String, dynamic> moveDefaultsJson({Map<String, double>? destination}) => {
  'destination': destination,
  'sizes': ['kirikuu', 'canter'],
  'windows': [
    {'key': 'morning', 'start': '08:00', 'end': '11:00'},
    {'key': 'midday', 'start': '11:00', 'end': '14:00'},
    {'key': 'afternoon', 'start': '14:00', 'end': '17:00'},
  ],
  'max_days_ahead': 30,
  'max_helpers': 4,
};

Map<String, dynamic> moveJson({
  int id = 4,
  String status = 'requested',
  int? price,
  String? expiresAt,
  Map<String, String>? mover,
  bool canPay = false,
  bool canCancel = false,
  Map<String, dynamic>? payment,
  String cancelReason = '',
}) => {
  'id': id,
  'size': 'kirikuu',
  'move_date': '2026-12-20',
  'window': 'morning',
  'window_start': '2026-12-20T08:00:00+03:00',
  'window_end': '2026-12-20T11:00:00+03:00',
  'pickup': {'lat': -6.79, 'lng': 39.21},
  'pickup_note': 'Blue gate',
  'destination': {'lat': -6.77, 'lng': 39.22},
  'destination_note': '',
  'helpers': 2,
  'tenant_note': '',
  'status': status,
  'price_tsh': price,
  'quote_expires_at': expiresAt,
  'mover': mover,
  'can_pay': canPay,
  'can_cancel': canCancel,
  'cancel_reason': cancelReason,
  'payment': payment,
  'created_at': '2026-12-17T10:00:00+03:00',
};

/// A quote of TSh 80,000 that expires in 5 hours.
Map<String, dynamic> quotedMoveJson({int id = 4}) => moveJson(
  id: id,
  status: 'quoted',
  price: 80000,
  expiresAt: DateTime.now().add(const Duration(hours: 5)).toUtc().toIso8601String(),
  canPay: true,
);

/// In-memory moving. [settle] plays the provider answering the wallet prompt.
class FakeMovingRepository extends MovingRepository {
  FakeMovingRepository({List<Map<String, dynamic>>? moves, this.destination}) : super(Dio()) {
    for (final m in moves ?? const <Map<String, dynamic>>[]) {
      movesById[m['id'] as int] = m;
    }
  }

  final Map<int, Map<String, dynamic>> movesById = {};
  Map<String, double>? destination;
  ApiException? payError;
  ApiException? cancelError;

  /// The body of every `POST /me/moves/`.
  final List<Map<String, dynamic>> created = [];

  /// (move id, wallet, phone) of every payment started.
  final List<(int, String, String)> payments = [];
  final List<int> cancelled = [];

  @override
  Future<mv.MoveDefaults> defaults() async =>
      mv.MoveDefaults.fromJson(moveDefaultsJson(destination: destination));

  @override
  Future<mv.Move> create(mv.MoveDraft draft) async {
    final body = draft.toJson();
    created.add(body);
    final id = 4 + movesById.length;
    movesById[id] = {...moveJson(id: id), ...body};
    return mv.Move.fromJson(movesById[id]!);
  }

  @override
  Future<mv.Move> move(int id) async =>
      mv.Move.fromJson(movesById[id] ?? (throw ApiException('not_found', null, 404)));

  @override
  Future<PageResult<mv.Move>> moves({int page = 1}) async {
    final items = movesById.values.toList().reversed.toList();
    return PageResult(
      items: [for (final m in items) mv.Move.fromJson(m)],
      hasNext: false,
      count: items.length,
    );
  }

  @override
  Future<mv.Move> pay(int id, WalletProvider wallet, String payerPhone) async {
    if (payError != null) throw payError!;
    payments.add((id, wallet.api, payerPhone));
    final m = movesById[id]!;
    m['payment'] = {'id': 9, 'status': 'pending', 'provider': wallet.api, 'payer_phone_masked': '•••• 678'};
    return mv.Move.fromJson(m);
  }

  @override
  Future<mv.Move> cancel(int id) async {
    if (cancelError != null) throw cancelError!;
    cancelled.add(id);
    final m = movesById[id]!;
    final paid = m['status'] == 'booked';
    m['status'] = 'cancelled_tenant';
    m['can_cancel'] = false;
    m['can_pay'] = false;
    if (paid) (m['payment'] as Map)['status'] = 'refund_in_progress';
    return mv.Move.fromJson(m);
  }

  /// ok books the move with a mover; otherwise the payment failed and the quote stays payable.
  void settle(int id, {bool ok = true}) {
    final m = movesById[id]!;
    (m['payment'] as Map)['status'] = ok ? 'succeeded' : 'failed';
    if (ok) {
      m['status'] = 'booked';
      m['can_pay'] = false;
      m['can_cancel'] = true;
      m['mover'] = {'name': 'Juma Movers', 'phone': '+255765000111'};
    }
  }
}

// --- Phase 7: rent-split financing ---

const testLender = 'Demo Lender';

/// `GET /me/deals/<id>/financing/` with an optional [application] (from [financingApplicationJson]).
Map<String, dynamic> financingJson({
  bool available = true,
  int amount = 932500,
  Map<String, dynamic>? application,
}) => {
  'available': available,
  'lender_name': available || application != null ? testLender : '',
  'consent_text': available
      ? 'I agree that Digital Dalali shares my name and phone with $testLender. $testLender is the lender, not Digital Dalali.'
      : '',
  'consent_version': available ? 'v1' : '',
  'amount_tsh': amount,
  'application': application,
};

Map<String, dynamic> financingApplicationJson({
  int id = 9,
  String status = 'sent',
  bool canAccept = false,
  int amount = 932500,
}) {
  final hasPlan = const {'approved', 'accepted', 'funded'}.contains(status);
  return {
    'id': id,
    'status': status,
    'lender_name': testLender,
    'amount_tsh': amount,
    'plan': hasPlan ? {'instalments': 6, 'instalment_tsh': 175000, 'total_repayable_tsh': 1050000} : null,
    'decision_reason': '',
    'created_at': '2026-12-10T09:00:00+03:00',
    'decided_at': hasPlan ? '2026-12-10T12:00:00+03:00' : null,
    'funded_at': status == 'funded' ? '2026-12-11T09:00:00+03:00' : null,
    'can_accept': canAccept,
    'can_withdraw': const {'sent', 'approved', 'accepted'}.contains(status),
  };
}

/// In-memory financing API keyed by deal id. Records every call.
class FakeFinancingRepository extends FinancingRepository {
  FakeFinancingRepository({Map<int, Map<String, dynamic>>? byDeal})
    : byDeal = byDeal ?? {},
      super(Dio());

  final Map<int, Map<String, dynamic>> byDeal;
  final List<(int, Map<String, dynamic>)> applied = [];
  final List<int> accepted = [];
  final List<int> withdrawn = [];
  final List<String> langs = [];
  ApiException? applyError;

  Map<String, dynamic> _find(int dealId) =>
      byDeal[dealId] ?? (throw ApiException('not_found', 'Not found.', 404));

  @override
  Future<fin.DealFinancing> forDeal(int dealId, {String lang = 'sw'}) async {
    langs.add(lang);
    return fin.DealFinancing.fromJson(_find(dealId));
  }

  @override
  Future<fin.FinancingApplication> apply(int dealId, fin.FinancingRequest request) async {
    if (applyError != null) throw applyError!;
    applied.add((dealId, request.toJson()));
    final app = financingApplicationJson();
    byDeal[dealId] = {...financingJson(available: false), 'application': app};
    return fin.FinancingApplication.fromJson(app);
  }

  Map<String, dynamic> _update(int applicationId, String status) {
    for (final entry in byDeal.entries) {
      final app = entry.value['application'] as Map<String, dynamic>?;
      if (app != null && app['id'] == applicationId) {
        final next = financingApplicationJson(id: applicationId, status: status);
        byDeal[entry.key] = {...entry.value, 'application': next};
        return next;
      }
    }
    throw ApiException('not_found', 'Not found.', 404);
  }

  @override
  Future<fin.FinancingApplication> accept(int applicationId) async {
    accepted.add(applicationId);
    return fin.FinancingApplication.fromJson(_update(applicationId, 'accepted'));
  }

  @override
  Future<fin.FinancingApplication> withdraw(int applicationId) async {
    withdrawn.add(applicationId);
    return fin.FinancingApplication.fromJson(_update(applicationId, 'withdrawn'));
  }
}
