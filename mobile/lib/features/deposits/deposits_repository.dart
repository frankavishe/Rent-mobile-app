import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import 'models.dart';

class DepositsRepository {
  DepositsRepository(this._dio);

  final Dio _dio;

  /// The logged-in user's deposits, newest first. Throws [ApiException].
  Future<DepositsPage> mine({int page = 1}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        'me/deposits/',
        queryParameters: {'page': page},
      );
      final data = res.data!;
      return DepositsPage(
        items: [
          for (final d in data['results'] as List)
            Deposit.fromJson(d as Map<String, dynamic>),
        ],
        hasNext: data['next'] != null,
        creditTotalTsh: data['credit_total_tsh'] as int? ?? 0,
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final depositsRepositoryProvider = Provider<DepositsRepository>(
  (ref) => DepositsRepository(ref.watch(dioProvider)),
);
