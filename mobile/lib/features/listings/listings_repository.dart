import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import 'models.dart';

class ListingsRepository {
  ListingsRepository(this._dio);

  final Dio _dio;

  Future<List<Neighborhood>> neighborhoods() => _guard(() async {
        final res = await _dio.get<List<dynamic>>('neighborhoods/');
        return [for (final n in res.data!) Neighborhood.fromJson(n as Map<String, dynamic>)];
      });

  Future<PageResult<ListingCard>> listings(ListingFilter filter, {int page = 1}) => _guard(() async {
        final res = await _dio.get<Map<String, dynamic>>(
          'listings/',
          queryParameters: {...filter.toQuery(), 'page': page},
        );
        final data = res.data!;
        return PageResult(
          items: [
            for (final l in data['results'] as List) ListingCard.fromJson(l as Map<String, dynamic>)
          ],
          hasNext: data['next'] != null,
          count: data['count'] as int,
        );
      });

  Future<ListingDetail> listing(int id) => _guard(() async {
        final res = await _dio.get<Map<String, dynamic>>('listings/$id/');
        return ListingDetail.fromJson(res.data!);
      });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final listingsRepositoryProvider =
    Provider<ListingsRepository>((ref) => ListingsRepository(ref.watch(dioProvider)));
