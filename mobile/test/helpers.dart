import 'package:dalali/core/api_client.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/auth/models.dart';
import 'package:dalali/features/favourites/favourites_repository.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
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
  FakeAuthRepository({this.requestError, this.meError}) : super(Dio());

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
    return testUser;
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
