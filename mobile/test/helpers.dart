import 'package:dalali/core/api_client.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/l10n/app_localizations.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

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

Widget testApp(Widget child, {List overrides = const [], Locale locale = const Locale('en')}) {
  return ProviderScope(
    retry: (_, _) => null,
    overrides: [...overrides],
    child: MaterialApp(
      locale: locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      home: child,
    ),
  );
}
