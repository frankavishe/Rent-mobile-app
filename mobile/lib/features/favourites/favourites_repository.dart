import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../listings/models.dart';

class FavouriteItem {
  const FavouriteItem({required this.listing, required this.available, required this.createdAt});

  final ListingCard listing;

  /// False once the room is rented or unpublished; the card stays visible, dimmed.
  final bool available;
  final DateTime? createdAt;

  factory FavouriteItem.fromJson(Map<String, dynamic> json) => FavouriteItem(
        listing: ListingCard.fromJson(json['listing'] as Map<String, dynamic>),
        available: (json['available'] ?? true) as bool,
        createdAt: DateTime.tryParse((json['created_at'] ?? '') as String),
      );
}

class FavouritesRepository {
  FavouritesRepository(this._dio);

  final Dio _dio;

  Future<PageResult<FavouriteItem>> list({int page = 1}) => _guard(() async {
        final res = await _dio.get<Map<String, dynamic>>('me/favourites/', queryParameters: {'page': page});
        final data = res.data!;
        return PageResult(
          items: [
            for (final f in data['results'] as List) FavouriteItem.fromJson(f as Map<String, dynamic>)
          ],
          hasNext: data['next'] != null,
          count: data['count'] as int,
        );
      });

  Future<void> add(int listingId) => _guard(() => _dio.put<void>('me/favourites/$listingId/'));

  Future<void> remove(int listingId) => _guard(() => _dio.delete<void>('me/favourites/$listingId/'));

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final favouritesRepositoryProvider =
    Provider<FavouritesRepository>((ref) => FavouritesRepository(ref.watch(dioProvider)));
