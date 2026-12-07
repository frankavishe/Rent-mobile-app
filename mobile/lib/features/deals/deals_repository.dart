import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../listings/models.dart';
import 'models.dart';

/// The tenant's deal endpoints (`/me/deals/**`). Every call throws [ApiException].
class DealsRepository {
  DealsRepository(this._dio);

  final Dio _dio;

  Future<PageResult<DealSummary>> list({int page = 1}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>(
      'me/deals/',
      queryParameters: {'page': page},
    );
    final data = res.data!;
    return PageResult(
      items: [
        for (final d in data['results'] as List)
          DealSummary.fromJson(d as Map<String, dynamic>),
      ],
      hasNext: data['next'] != null,
      count: data['count'] as int,
    );
  });

  Future<Deal> get(int id) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('me/deals/$id/');
    return Deal.fromJson(res.data!);
  });

  /// "Take this room" for an attended viewing (`not_attended`, `deal_exists`).
  Future<Deal> create(int bookingId) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/deals/',
      data: {'booking': bookingId},
    );
    return Deal.fromJson(res.data!);
  });

  /// Checks the NIDA number and sends the lease code by SMS.
  Future<SignStart> signStart(int id, String nida) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/deals/$id/sign/start/',
      data: {'nida_number': nida},
    );
    return SignStart.fromJson(res.data!);
  });

  Future<Deal> sign(int id, String code) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/deals/$id/sign/',
      data: {'code': code},
    );
    return Deal.fromJson(res.data!);
  });

  /// Starts a payment; [payerPhone] is ignored for [DealMethod.bank].
  Future<Deal> pay(int id, DealMethod method, String? payerPhone) =>
      _guard(() async {
        final res = await _dio.post<Map<String, dynamic>>(
          'me/deals/$id/pay/',
          data: {
            'method': method.api,
            if (method != DealMethod.bank) 'payer_phone': payerPhone ?? '',
          },
        );
        return Deal.fromJson(res.data!);
      });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final dealsRepositoryProvider = Provider<DealsRepository>(
  (ref) => DealsRepository(ref.watch(dioProvider)),
);
