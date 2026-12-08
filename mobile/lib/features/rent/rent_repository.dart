import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../deals/models.dart';
import '../listings/models.dart';
import 'models.dart';

/// The tenant's rent endpoints (`/me/rent/**`). Every call throws [ApiException].
class RentRepository {
  RentRepository(this._dio);

  final Dio _dio;

  /// Homes under rent-collection management, newest first.
  Future<PageResult<ManagedTenancy>> myRent({int page = 1}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>(
      'me/rent/',
      queryParameters: {'page': page},
    );
    final data = res.data!;
    return PageResult(
      items: [
        for (final t in data['results'] as List)
          ManagedTenancy.fromJson(t as Map<String, dynamic>),
      ],
      hasNext: data['next'] != null,
      count: data['count'] as int,
    );
  });

  /// One tenancy's months, newest due date first.
  Future<PageResult<RentMonth>> months(int tenancyId, {int page = 1}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>(
      'me/rent/$tenancyId/months/',
      queryParameters: {'page': page},
    );
    final data = res.data!;
    return PageResult(
      items: [
        for (final m in data['results'] as List) RentMonth.fromJson(m as Map<String, dynamic>),
      ],
      hasNext: data['next'] != null,
      count: data['count'] as int,
    );
  });

  /// Starts paying a month; [payerPhone] is ignored for [DealMethod.bank].
  Future<RentPayment> pay(int monthId, DealMethod method, String? payerPhone) =>
      _guard(() async {
        final res = await _dio.post<Map<String, dynamic>>(
          'me/rent/months/$monthId/pay/',
          data: {
            'method': method.api,
            if (method != DealMethod.bank) 'payer_phone': payerPhone ?? '',
          },
        );
        return RentPayment.fromJson(res.data!);
      });

  Future<RentPayment> payment(int id) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('me/rent/payments/$id/');
    return RentPayment.fromJson(res.data!);
  });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final rentRepositoryProvider = Provider<RentRepository>(
  (ref) => RentRepository(ref.watch(dioProvider)),
);
