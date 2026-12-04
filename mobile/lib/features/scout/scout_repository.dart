import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../listings/models.dart';
import 'models.dart';

class ScoutRepository {
  ScoutRepository(this._dio);

  final Dio _dio;

  /// Throws [ApiException] (`not_scout`, `network`, ...).
  Future<PageResult<Assignment>> list({int page = 1}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('scout/assignments/', queryParameters: {'page': page});
    final data = res.data!;
    return PageResult(
      items: [for (final a in data['results'] as List) Assignment.fromJson(a as Map<String, dynamic>)],
      hasNext: data['next'] != null,
      count: data['count'] as int,
    );
  });

  Future<Assignment> detail(int id) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('scout/assignments/$id/');
    return Assignment.fromJson(res.data!);
  });

  /// Sends a consent code by SMS to the landlord (FR-018).
  ///
  /// Throws [ApiException]: 429 `otp_rate_limited`, 404, 409 `request_closed` / `consent_recorded`.
  Future<ConsentCodeSent> sendConsentCode(int assignmentId) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>('scout/assignments/$assignmentId/consent/sms/');
    return ConsentCodeSent.fromJson(res.data!);
  });

  /// Throws [ApiException]: 400 `invalid_code` / `code_expired` / `too_many_attempts`.
  Future<AssignmentConsent> verifyConsentCode(int assignmentId, String code) => _guard(() async {
    final res = await _dio.post<Map<String, dynamic>>(
      'scout/assignments/$assignmentId/consent/sms/verify/',
      data: {'code': code},
    );
    return AssignmentConsent.fromJson(res.data!);
  });

  /// One multipart request with the checklist, capture metadata and media (research R7).
  ///
  /// Throws [ApiException]: 400 `consent_required` / `mismatch_explanation_required` /
  /// `video_required`, 404 when no longer assigned, 409 `request_closed` / `already_approved`.
  Future<VisitResult> submitVisit(VisitDraft draft) => _guard(() async {
    final fix = draft.fix;
    final form = FormData();
    form.fields.addAll([
      MapEntry('client_visit_id', draft.clientVisitId),
      if (fix != null) ...[
        MapEntry('capture_lat', fix.lat.toStringAsFixed(6)),
        MapEntry('capture_lng', fix.lng.toStringAsFixed(6)),
        MapEntry('capture_accuracy_m', fix.accuracyM.round().toString()),
        MapEntry('captured_at', fix.timestamp.toUtc().toIso8601String()),
        MapEntry('is_mocked_location', fix.isMocked.toString()),
      ],
      if (draft.mismatchExplanation.trim().isNotEmpty)
        MapEntry('mismatch_explanation', draft.mismatchExplanation.trim()),
      MapEntry('title', draft.title.trim()),
      MapEntry('description', draft.description.trim()),
      MapEntry('landlord_name', draft.landlordName.trim()),
      MapEntry('listing_type', draft.listingType),
      MapEntry('neighborhood', draft.neighborhood),
      MapEntry('rent_tsh', '${draft.rentTsh ?? ''}'),
      MapEntry('advance_months', '${draft.advanceMonths}'),
      MapEntry('luku_meter', draft.lukuMeter),
      MapEntry('water_source', draft.waterSource),
      MapEntry('water_tank', draft.waterTank.toString()),
      for (final a in draft.amenities) MapEntry('amenities', a),
      MapEntry('landmark', draft.landmark.trim()),
    ]);
    for (final v in draft.videos) {
      form.files.add(MapEntry('video', await MultipartFile.fromFile(v.path, filename: _name(v.path, 'mp4'))));
      form.files.add(
        MapEntry('video_poster', await MultipartFile.fromFile(v.posterPath, filename: _name(v.posterPath, 'jpg'))),
      );
    }
    for (final p in draft.photos) {
      form.files.add(MapEntry('photo', await MultipartFile.fromFile(p, filename: _name(p, 'jpg'))));
    }
    final slip = draft.consentSlipPath;
    if (slip != null) {
      form.files.add(MapEntry('consent_slip', await MultipartFile.fromFile(slip, filename: _name(slip, 'jpg'))));
    }
    final res = await _dio.post<Map<String, dynamic>>(
      'scout/assignments/${draft.assignmentId}/visit/',
      data: form,
      // A 3-minute walkthrough can be tens of MB on a slow connection.
      options: Options(sendTimeout: const Duration(minutes: 15), receiveTimeout: const Duration(minutes: 2)),
    );
    return VisitResult.fromJson(res.data!);
  });

  /// My payout entries and totals (US5). Throws [ApiException].
  Future<EarningsPage> earnings({int page = 1}) => _guard(() async {
    final res = await _dio.get<Map<String, dynamic>>('scout/earnings/', queryParameters: {'page': page});
    return EarningsPage.fromJson(res.data!);
  });

  static String _name(String path, String fallbackExt) {
    final name = path.split(RegExp(r'[/\\]')).last;
    return name.contains('.') ? name : '$name.$fallbackExt';
  }

  Future<T> _guard<T>(Future<T> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final scoutRepositoryProvider = Provider<ScoutRepository>((ref) => ScoutRepository(ref.watch(dioProvider)));
