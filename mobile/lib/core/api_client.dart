import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'config.dart';

Dio buildDio({String? baseUrl}) {
  return Dio(
    BaseOptions(
      baseUrl: '${baseUrl ?? AppConfig.apiBaseUrl}/api/v1/',
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 20),
      headers: {'Accept': 'application/json'},
    ),
  );
}

final dioProvider = Provider<Dio>((ref) => buildDio());

/// Thrown by repositories with a user-presentable reason.
class ApiException implements Exception {
  ApiException(this.code, [this.message, this.statusCode]);

  final String code;
  final String? message;
  final int? statusCode;

  bool get isNetwork => code == 'network';
  bool get isNotFound => statusCode == 404;

  factory ApiException.fromDio(DioException e) {
    final response = e.response;
    if (response == null) return ApiException('network', e.message);
    final data = response.data;
    if (data is Map) {
      return ApiException(
        (data['code'] ?? 'error').toString(),
        data['detail']?.toString(),
        response.statusCode,
      );
    }
    return ApiException('error', null, response.statusCode);
  }

  @override
  String toString() => 'ApiException($code, $statusCode, $message)';
}
