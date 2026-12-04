import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import 'models.dart';

class AuthRepository {
  AuthRepository(this._dio);

  final Dio _dio;

  Future<OtpRequestResult> requestOtp(String phone) => _guard(() async {
        final res = await _dio.post<Map<String, dynamic>>('auth/otp/request/', data: {'phone': phone});
        return OtpRequestResult.fromJson(res.data!);
      });

  Future<AuthSession> verifyOtp(String phone, String code) => _guard(() async {
        final res = await _dio.post<Map<String, dynamic>>(
          'auth/otp/verify/',
          data: {'phone': phone, 'code': code},
        );
        return AuthSession.fromJson(res.data!);
      });

  Future<AppUser> me() => _guard(() async {
        final res = await _dio.get<Map<String, dynamic>>('me/');
        return AppUser.fromJson(res.data!);
      });

  Future<AppUser> updateMe({String? fullName, String? preferredLanguage}) => _guard(() async {
        final res = await _dio.patch<Map<String, dynamic>>('me/', data: {
          'full_name': ?fullName,
          'preferred_language': ?preferredLanguage,
        });
        return AppUser.fromJson(res.data!);
      });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final authRepositoryProvider = Provider<AuthRepository>((ref) => AuthRepository(ref.watch(dioProvider)));
