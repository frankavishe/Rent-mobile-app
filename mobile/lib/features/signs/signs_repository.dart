import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import 'models.dart';

/// Gate sign lookups (`GET /signs/<code>/`). An unknown code throws [ApiException]
/// with code `sign_not_found`.
class SignsRepository {
  SignsRepository(this._dio);

  final Dio _dio;

  /// [scan] counts one app scan of the sign (research R4).
  Future<SignResolution> resolve(String code, {bool scan = false}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        'signs/${Uri.encodeComponent(code)}/',
        queryParameters: {if (scan) 'scan': 1},
      );
      return SignResolution.fromJson(res.data!);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final signsRepositoryProvider = Provider<SignsRepository>(
  (ref) => SignsRepository(ref.watch(dioProvider)),
);
