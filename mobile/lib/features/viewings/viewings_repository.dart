import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../listings/models.dart';
import 'models.dart';

class ViewingsRepository {
  ViewingsRepository(this._dio);

  final Dio _dio;

  /// Days with free slots for a verified listing (public).
  Future<List<SlotDay>> slots(int listingId) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>(
      'listings/$listingId/viewing-slots/',
    );
    return [
      for (final d in res.data!['days'] as List)
        SlotDay.fromJson(d as Map<String, dynamic>),
    ];
  });

  /// Throws [ApiException] (`slot_taken`, `name_required`, `too_many_bookings`, ...).
  Future<MyViewing> book({required int listingId, required String startsAt}) =>
      _guard(() async {
        final res = await _dio.post<Map<String, dynamic>>(
          'viewings/',
          data: {'listing': listingId, 'starts_at': startsAt},
        );
        return MyViewing.fromJson(res.data!);
      });

  /// `scope` is `upcoming` or `past`.
  Future<PageResult<MyViewing>> mine({required String scope, int page = 1}) =>
      _guard(() async {
        final res = await _dio.get<Map<String, dynamic>>(
          'me/viewings/',
          queryParameters: {'scope': scope, 'page': page},
        );
        final data = res.data!;
        return PageResult(
          items: [
            for (final v in data['results'] as List)
              MyViewing.fromJson(v as Map<String, dynamic>),
          ],
          hasNext: data['next'] != null,
          count: data['count'] as int,
        );
      });

  Future<MyViewing> viewing(int id) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('me/viewings/$id/');
    return MyViewing.fromJson(res.data!);
  });

  /// Throws [ApiException] (`cancel_cutoff_passed`, `not_cancellable`, ...).
  Future<MyViewing> cancel(int id) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/viewings/$id/cancel/',
    );
    return MyViewing.fromJson(res.data!);
  });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final viewingsRepositoryProvider = Provider<ViewingsRepository>(
  (ref) => ViewingsRepository(ref.watch(dioProvider)),
);
