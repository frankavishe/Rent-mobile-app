import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../listings/models.dart';
import 'models.dart';

class LandlordRequestRepository {
  LandlordRequestRepository(this._dio);

  final Dio _dio;

  /// Throws [ApiException] (`request_rate_limited`, `invalid_phone`, `network`, ...).
  Future<MyRequest> create({
    required double lat,
    required double lng,
    String? contactPhone,
    String? listingType,
    String? note,
  }) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'landlord-requests/',
      data: {
        'lat': double.parse(lat.toStringAsFixed(6)),
        'lng': double.parse(lng.toStringAsFixed(6)),
        if (contactPhone != null && contactPhone.trim().isNotEmpty) 'contact_phone': contactPhone.trim(),
        if (listingType != null && listingType.isNotEmpty) 'listing_type': listingType,
        if (note != null && note.trim().isNotEmpty) 'note': note.trim(),
      },
    );
    return MyRequest.fromJson(res.data!);
  });

  Future<PageResult<MyRequest>> listMine({int page = 1}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>(
      'me/landlord-requests/',
      queryParameters: {'page': page},
    );
    final data = res.data!;
    return PageResult(
      items: [for (final r in data['results'] as List) MyRequest.fromJson(r as Map<String, dynamic>)],
      hasNext: data['next'] != null,
      count: data['count'] as int,
    );
  });

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final landlordRequestRepositoryProvider = Provider<LandlordRequestRepository>(
  (ref) => LandlordRequestRepository(ref.watch(dioProvider)),
);
