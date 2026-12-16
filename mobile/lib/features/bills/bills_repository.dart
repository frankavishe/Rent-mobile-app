import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../listings/models.dart';
import '../viewings/models.dart';
import 'models.dart';

/// The tenant's bill-pay endpoints (`/me/bills/**`). Every call throws [ApiException].
class BillsRepository {
  BillsRepository(this._dio);

  final Dio _dio;

  Future<BillSettings> settings() => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('me/bills/settings/');
    return BillSettings.fromJson(res.data!);
  });

  Future<BillLookup> lookup(BillKind kind, String number) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/bills/lookup/',
      data: {'kind': kind.api, 'number': number},
    );
    return BillLookup.fromJson(res.data!);
  });

  /// Creates the purchase and starts the wallet collect in one step.
  Future<BillPurchase> buy({
    required BillKind kind,
    required String number,
    required int amountTsh,
    required WalletProvider wallet,
    required String payerPhone,
  }) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/bills/purchases/',
      data: {
        'kind': kind.api,
        'number': number,
        'amount_tsh': amountTsh,
        'provider': wallet.api,
        'payer_phone': payerPhone,
      },
    );
    return BillPurchase.fromJson(res.data!);
  });

  /// Pays again after a failed payment.
  Future<BillPurchase> pay(int id, WalletProvider wallet, String payerPhone) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'me/bills/purchases/$id/pay/',
      data: {'provider': wallet.api, 'payer_phone': payerPhone},
    );
    return BillPurchase.fromJson(res.data!);
  });

  Future<BillPurchase> purchase(int id) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('me/bills/purchases/$id/');
    return BillPurchase.fromJson(res.data!);
  });

  /// The tenant's purchases, newest first.
  Future<PageResult<BillPurchase>> purchases({int page = 1}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>(
      'me/bills/purchases/',
      queryParameters: {'page': page},
    );
    final data = res.data!;
    return PageResult(
      items: [
        for (final p in data['results'] as List) BillPurchase.fromJson(p as Map<String, dynamic>),
      ],
      hasNext: data['next'] != null,
      count: data['count'] as int,
    );
  });

  Future<List<SavedAccount>> accounts() => _guard(() async {
    final res = await _dio.get<List<dynamic>>('me/bills/accounts/');
    return [for (final a in res.data!) SavedAccount.fromJson(a as Map<String, dynamic>)];
  });

  Future<SavedAccount> saveAccount(BillKind kind, String number, String nickname) =>
      _guard(() async {
        final res = await _dio.post<Map<String, dynamic>>(
          'me/bills/accounts/',
          data: {'kind': kind.api, 'number': number, 'nickname': nickname},
        );
        return SavedAccount.fromJson(res.data!);
      });

  Future<void> deleteAccount(int id) => _guard(() async {
    await _dio.delete<void>('me/bills/accounts/$id/');
  });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final billsRepositoryProvider = Provider<BillsRepository>(
  (ref) => BillsRepository(ref.watch(dioProvider)),
);
