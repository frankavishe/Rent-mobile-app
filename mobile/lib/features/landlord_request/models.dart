enum RequestStatus {
  newRequest('new'),
  assigned('assigned'),
  visited('visited'),
  submitted('submitted'),
  approved('approved'),
  rejected('rejected');

  const RequestStatus(this.api);

  final String api;

  static RequestStatus fromApi(String? value) =>
      RequestStatus.values.firstWhere((s) => s.api == value, orElse: () => RequestStatus.newRequest);
}

/// A "Nina Chumba / Nyumba" request as its sender sees it (no scout details).
class MyRequest {
  const MyRequest({
    required this.id,
    required this.status,
    required this.listingType,
    required this.note,
    required this.contactPhone,
    required this.lat,
    required this.lng,
    required this.createdAt,
    required this.rejectionReason,
  });

  final int id;
  final RequestStatus status;

  /// Empty when the sender didn't pick a type.
  final String listingType;
  final String note;
  final String contactPhone;
  final double lat;
  final double lng;
  final DateTime? createdAt;
  final String rejectionReason;

  factory MyRequest.fromJson(Map<String, dynamic> json) => MyRequest(
    id: json['id'] as int,
    status: RequestStatus.fromApi(json['status'] as String?),
    listingType: (json['listing_type'] ?? '') as String,
    note: (json['note'] ?? '') as String,
    contactPhone: (json['contact_phone'] ?? '') as String,
    lat: (json['lat'] as num).toDouble(),
    lng: (json['lng'] as num).toDouble(),
    createdAt: DateTime.tryParse((json['created_at'] ?? '') as String),
    rejectionReason: (json['rejection_reason'] ?? '') as String,
  );
}
