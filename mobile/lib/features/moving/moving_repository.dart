import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../listings/models.dart';
import '../viewings/models.dart';
import 'models.dart';

/// The tenant's moving endpoints (`/me/moves/**`). Every call throws [ApiException].
class MovingRepository {
  MovingRepository(this._dio);

  final Dio _dio;

  Future<MoveDefaults> defaults() => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('me/moves/defaults/');
    return MoveDefaults.fromJson(res.data!);
  });

  Future<Move> create(MoveDraft draft) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>('me/moves/', data: draft.toJson());
    return Move.fromJson(res.data!);
  });

  Future<Move> move(int id) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('me/moves/$id/');
    return Move.fromJson(res.data!);
  });

  /// The tenant's moves, newest first.
  Future<PageResult<Move>> moves({int page = 1}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('me/moves/', queryParameters: {'page': page});
    final data = res.data!;
    return PageResult(
      items: [for (final m in data['results'] as List) Move.fromJson(m as Map<String, dynamic>)],
      hasNext: data['next'] != null,
      count: data['count'] as int,
    );
  });

  /// Accepts the quote and starts the wallet collect.
  Future<Move> pay(int id, WalletProvider wallet, String payerPhone) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/moves/$id/pay/',
      data: {'provider': wallet.api, 'payer_phone': payerPhone},
    );
    return Move.fromJson(res.data!);
  });

  /// Cancels a booked move (refund) or withdraws an unpaid one.
  Future<Move> cancel(int id) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>('me/moves/$id/cancel/');
    return Move.fromJson(res.data!);
  });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final movingRepositoryProvider = Provider<MovingRepository>(
  (ref) => MovingRepository(ref.watch(dioProvider)),
);
