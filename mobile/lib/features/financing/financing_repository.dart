import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import 'models.dart';

/// The tenant's financing endpoints. Every call throws [ApiException].
class FinancingRepository {
  FinancingRepository(this._dio);

  final Dio _dio;

  /// [lang] picks the consent text the tenant reads (and agrees to).
  Future<DealFinancing> forDeal(int dealId, {String lang = 'sw'}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>(
      'me/deals/$dealId/financing/',
      queryParameters: {'lang': lang},
    );
    return DealFinancing.fromJson(res.data!);
  });

  Future<FinancingApplication> apply(int dealId, FinancingRequest request) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/deals/$dealId/financing/apply/',
      data: request.toJson(),
    );
    return FinancingApplication.fromJson(res.data!);
  });

  Future<FinancingApplication> accept(int applicationId) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>('me/financing/$applicationId/accept/');
    return FinancingApplication.fromJson(res.data!);
  });

  Future<FinancingApplication> withdraw(int applicationId) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>('me/financing/$applicationId/withdraw/');
    return FinancingApplication.fromJson(res.data!);
  });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final financingRepositoryProvider = Provider<FinancingRepository>(
  (ref) => FinancingRepository(ref.watch(dioProvider)),
);
