import '../../core/location_service.dart';
import '../landlord_request/models.dart';

/// How the landlord agreed to the listing (contracts/api.md `Assignment.consent`).
class AssignmentConsent {
  const AssignmentConsent({required this.method, required this.collectedAt});

  /// `sms` or `manual`.
  final String method;
  final DateTime? collectedAt;

  factory AssignmentConsent.fromJson(Map<String, dynamic> json) => AssignmentConsent(
    method: json['method'] as String,
    collectedAt: DateTime.tryParse((json['collected_at'] ?? '') as String),
  );

  Map<String, dynamic> toJson() => {'method': method, 'collected_at': collectedAt?.toIso8601String()};
}

/// A landlord request assigned to the current scout. Holds the exact pin and the contact
/// phone, so it is cached on the device only while the scout keeps the assignment (FR-017a).
class Assignment {
  const Assignment({
    required this.id,
    required this.status,
    required this.contactPhone,
    required this.listingType,
    required this.note,
    required this.pinLat,
    required this.pinLng,
    required this.area,
    required this.consent,
    required this.rejectionReason,
    required this.assignedAt,
  });

  final int id;
  final RequestStatus status;
  final String contactPhone;

  /// Empty when the landlord didn't pick a type.
  final String listingType;
  final String note;
  final double pinLat;
  final double pinLng;

  /// Nearest neighbourhood name, if any.
  final String? area;
  final AssignmentConsent? consent;
  final String rejectionReason;
  final DateTime? assignedAt;

  factory Assignment.fromJson(Map<String, dynamic> json) => Assignment(
    id: json['id'] as int,
    status: RequestStatus.fromApi(json['status'] as String?),
    contactPhone: (json['contact_phone'] ?? '') as String,
    listingType: (json['listing_type'] ?? '') as String,
    note: (json['note'] ?? '') as String,
    pinLat: (json['pin_lat'] as num).toDouble(),
    pinLng: (json['pin_lng'] as num).toDouble(),
    area: json['area'] as String?,
    consent: json['consent'] == null
        ? null
        : AssignmentConsent.fromJson(json['consent'] as Map<String, dynamic>),
    rejectionReason: (json['rejection_reason'] ?? '') as String,
    assignedAt: DateTime.tryParse((json['assigned_at'] ?? '') as String),
  );

  Assignment withConsent(AssignmentConsent value) =>
      Assignment.fromJson({...toJson(), 'consent': value.toJson()});

  Map<String, dynamic> toJson() => {
    'id': id,
    'status': status.api,
    'contact_phone': contactPhone,
    'listing_type': listingType,
    'note': note,
    'pin_lat': pinLat,
    'pin_lng': pinLng,
    'area': area,
    'consent': consent?.toJson(),
    'rejection_reason': rejectionReason,
    'assigned_at': assignedAt?.toIso8601String(),
  };
}

/// `editing`: the scout is still capturing or filling in; `waiting`: queued for upload;
/// `uploading`: in flight; `failed`: the last attempt failed and will be retried (R7).
enum DraftState { editing, waiting, uploading, failed }

class CapturedVideo {
  const CapturedVideo({required this.path, required this.posterPath});

  final String path;
  final String posterPath;

  factory CapturedVideo.fromJson(Map<String, dynamic> json) =>
      CapturedVideo(path: json['path'] as String, posterPath: json['poster_path'] as String);

  Map<String, dynamic> toJson() => {'path': path, 'poster_path': posterPath};
}

/// Everything a scout captures for one assignment. Persisted as JSON next to the media files
/// so it survives a failed upload and an app restart (FR-017).
///
/// Mutable on purpose: change a [copy] and hand it back to the queue.
class VisitDraft {
  VisitDraft({
    required this.assignmentId,
    required this.clientVisitId,
    List<CapturedVideo>? videos,
    List<String>? photos,
    this.fix,
    this.mismatchExplanation = '',
    this.title = '',
    this.description = '',
    this.landlordName = '',
    this.listingType = '',
    this.neighborhood = '',
    this.rentTsh,
    this.advanceMonths = 6,
    this.lukuMeter = 'own',
    this.waterSource = 'piped_inside',
    this.waterTank = false,
    List<String>? amenities,
    this.landmark = '',
    this.consentSlipPath,
    this.state = DraftState.editing,
    this.lastError,
  }) : videos = videos ?? [],
       photos = photos ?? [],
       amenities = amenities ?? [];

  final int assignmentId;

  /// Idempotency key: the same id is sent on every retry so the server never makes a second visit.
  final String clientVisitId;
  final List<CapturedVideo> videos;
  final List<String> photos;

  /// Location at the latest recording start (FR-012).
  LocationFix? fix;
  String mismatchExplanation;
  String title;
  String description;
  String landlordName;
  String listingType;

  /// Neighbourhood slug.
  String neighborhood;
  int? rentTsh;
  int advanceMonths;
  String lukuMeter;
  String waterSource;
  bool waterTank;
  final List<String> amenities;
  String landmark;

  /// Photo of a signed paper consent slip, when SMS consent isn't possible (FR-020a).
  String? consentSlipPath;
  DraftState state;

  /// API error code of the last failed upload (e.g. `network`, `consent_required`).
  String? lastError;

  bool get isQueued => state != DraftState.editing;

  VisitDraft copy() => VisitDraft.fromJson(toJson());

  factory VisitDraft.fromJson(Map<String, dynamic> json) => VisitDraft(
    assignmentId: json['assignment_id'] as int,
    clientVisitId: json['client_visit_id'] as String,
    videos: [
      for (final v in (json['videos'] ?? const []) as List) CapturedVideo.fromJson(v as Map<String, dynamic>),
    ],
    photos: [for (final p in (json['photos'] ?? const []) as List) p as String],
    fix: json['fix'] == null ? null : LocationFix.fromJson(json['fix'] as Map<String, dynamic>),
    mismatchExplanation: (json['mismatch_explanation'] ?? '') as String,
    title: (json['title'] ?? '') as String,
    description: (json['description'] ?? '') as String,
    landlordName: (json['landlord_name'] ?? '') as String,
    listingType: (json['listing_type'] ?? '') as String,
    neighborhood: (json['neighborhood'] ?? '') as String,
    rentTsh: json['rent_tsh'] as int?,
    advanceMonths: (json['advance_months'] ?? 6) as int,
    lukuMeter: (json['luku_meter'] ?? 'own') as String,
    waterSource: (json['water_source'] ?? 'piped_inside') as String,
    waterTank: (json['water_tank'] ?? false) as bool,
    amenities: [for (final a in (json['amenities'] ?? const []) as List) a as String],
    landmark: (json['landmark'] ?? '') as String,
    consentSlipPath: json['consent_slip_path'] as String?,
    state: DraftState.values.byName((json['state'] ?? 'editing') as String),
    lastError: json['last_error'] as String?,
  );

  Map<String, dynamic> toJson() => {
    'assignment_id': assignmentId,
    'client_visit_id': clientVisitId,
    'videos': [for (final v in videos) v.toJson()],
    'photos': photos,
    'fix': fix?.toJson(),
    'mismatch_explanation': mismatchExplanation,
    'title': title,
    'description': description,
    'landlord_name': landlordName,
    'listing_type': listingType,
    'neighborhood': neighborhood,
    'rent_tsh': rentTsh,
    'advance_months': advanceMonths,
    'luku_meter': lukuMeter,
    'water_source': waterSource,
    'water_tank': waterTank,
    'amenities': amenities,
    'landmark': landmark,
    'consent_slip_path': consentSlipPath,
    'state': state.name,
    'last_error': lastError,
  };
}

/// Server answer to "send consent code" (contracts/api.md).
class ConsentCodeSent {
  const ConsentCodeSent({required this.phone, required this.expiresIn, required this.resendIn});

  final String phone;
  final int expiresIn;

  /// Seconds before another code may be sent.
  final int resendIn;

  factory ConsentCodeSent.fromJson(Map<String, dynamic> json) => ConsentCodeSent(
    phone: json['phone'] as String,
    expiresIn: json['expires_in'] as int,
    resendIn: json['resend_in'] as int,
  );
}

/// Server answer to a visit upload.
class VisitResult {
  const VisitResult({
    required this.visitId,
    required this.status,
    required this.distanceM,
    required this.locationMismatch,
  });

  final int visitId;
  final String status;
  final int distanceM;
  final bool locationMismatch;

  factory VisitResult.fromJson(Map<String, dynamic> json) => VisitResult(
    visitId: json['visit_id'] as int,
    status: json['status'] as String,
    distanceM: json['distance_m'] as int,
    locationMismatch: json['location_mismatch'] as bool,
  );
}

/// Captures farther than this from the pin need an explanation (FR-013; server is authoritative).
const scoutMatchRadiusM = 150;
const scoutMaxVideos = 2;
const scoutMaxPhotos = 10;

enum PayoutStatus { pending, paid }

/// One payout ledger line (`GET /scout/earnings/`).
class EarningsEntry {
  const EarningsEntry({
    required this.id,
    required this.listingTitle,
    required this.amountTsh,
    required this.status,
    this.createdAt,
    this.paidAt,
  });

  factory EarningsEntry.fromJson(Map<String, dynamic> json) => EarningsEntry(
    id: json['id'] as int,
    listingTitle: (json['listing_title'] ?? '') as String,
    amountTsh: json['amount_tsh'] as int,
    status: json['status'] == 'paid' ? PayoutStatus.paid : PayoutStatus.pending,
    createdAt: DateTime.tryParse((json['created_at'] ?? '') as String),
    paidAt: DateTime.tryParse((json['paid_at'] ?? '') as String),
  );

  final int id;
  final String listingTitle;
  final int amountTsh;
  final PayoutStatus status;
  final DateTime? createdAt;
  final DateTime? paidAt;
}

/// A page of earnings plus totals over all of the scout's entries.
class EarningsPage {
  const EarningsPage({
    required this.items,
    required this.hasNext,
    required this.pendingTotalTsh,
    required this.paidTotalTsh,
  });

  factory EarningsPage.fromJson(Map<String, dynamic> json) => EarningsPage(
    items: [for (final e in json['results'] as List) EarningsEntry.fromJson(e as Map<String, dynamic>)],
    hasNext: json['next'] != null,
    pendingTotalTsh: (json['pending_total_tsh'] ?? 0) as int,
    paidTotalTsh: (json['paid_total_tsh'] ?? 0) as int,
  );

  final List<EarningsEntry> items;
  final bool hasNext;
  final int pendingTotalTsh;
  final int paidTotalTsh;
}
