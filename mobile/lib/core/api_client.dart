import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'config.dart';
import 'token_storage.dart';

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

final dioProvider = Provider<Dio>((ref) {
  final dio = buildDio();
  dio.interceptors.add(AuthInterceptor(
    refreshDio: buildDio(),
    storage: ref.watch(tokenStorageProvider),
    onSessionExpired: () => ref.read(sessionExpiryProvider.notifier).expire(),
  ));
  return dio;
});

/// Adds the bearer token and, on a 401, refreshes the token pair once and retries.
/// Queued so concurrent 401s don't each spend the (rotating) refresh token.
class AuthInterceptor extends QueuedInterceptor {
  AuthInterceptor({
    required this.refreshDio,
    required this.storage,
    required this.onSessionExpired,
  });

  /// Interceptor-free client used for the refresh call and the single retry (retrying
  /// through the queued interceptor itself would deadlock on a second 401).
  final Dio refreshDio;
  final TokenStorage storage;
  final void Function() onSessionExpired;

  static const _retried = 'auth.retried';

  @override
  Future<void> onRequest(RequestOptions options, RequestInterceptorHandler handler) async {
    final tokens = await storage.readTokens();
    if (tokens != null) options.headers['Authorization'] = 'Bearer ${tokens.access}';
    handler.next(options);
  }

  @override
  Future<void> onError(DioException err, ErrorInterceptorHandler handler) async {
    final options = err.requestOptions;
    final sentAuth = options.headers['Authorization'] as String?;
    if (err.response?.statusCode != 401 || sentAuth == null || options.extra[_retried] == true) {
      return handler.next(err);
    }
    final tokens = await storage.readTokens();
    if (tokens == null) return handler.next(err);

    var access = tokens.access;
    // Another request may already have refreshed while this one was queued.
    if (sentAuth == 'Bearer ${tokens.access}') {
      try {
        final res = await refreshDio.post<Map<String, dynamic>>(
          'auth/token/refresh/',
          data: {'refresh': tokens.refresh},
        );
        final data = res.data!;
        access = data['access'] as String;
        await storage.writeTokens(
          Tokens(access: access, refresh: (data['refresh'] ?? tokens.refresh) as String),
        );
      } on DioException catch (e) {
        if (e.response?.statusCode == 401 || e.response?.statusCode == 400) {
          await storage.clear();
          onSessionExpired();
        }
        return handler.next(err);
      }
    }

    try {
      options.headers['Authorization'] = 'Bearer $access';
      options.extra[_retried] = true;
      handler.resolve(await refreshDio.fetch<dynamic>(options));
    } on DioException catch (e) {
      handler.next(e);
    }
  }
}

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
