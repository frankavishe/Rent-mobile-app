import 'package:latlong2/latlong.dart';

/// Kirikuu (small, a room) or Canter (large, a house). Unknown values fall back to [kirikuu].
enum TruckSize {
  kirikuu('kirikuu'),
  canter('canter');

  const TruckSize(this.api);

  final String api;

  static TruckSize fromApi(String? value) =>
      TruckSize.values.firstWhere((s) => s.api == value, orElse: () => TruckSize.kirikuu);
}

/// Fixed time windows in Dar es Salaam time. Unknown values fall back to [morning].
enum MoveWindow {
  morning('morning'),
  midday('midday'),
  afternoon('afternoon');

  const MoveWindow(this.api);

  final String api;

  static MoveWindow fromApi(String? value) =>
      MoveWindow.values.firstWhere((w) => w.api == value, orElse: () => MoveWindow.morning);
}

/// Where a move is in its life (contracts/api.md). Unknown values fall back to [requested].
enum MoveStatus {
  requested('requested'),
  quoted('quoted'),
  quoteExpired('quote_expired'),
  booked('booked'),
  completed('completed'),
  cancelledTenant('cancelled_tenant'),
  cancelledStaff('cancelled_staff');

  const MoveStatus(this.api);

  final String api;

  static MoveStatus fromApi(String? value) =>
      MoveStatus.values.firstWhere((s) => s.api == value, orElse: () => MoveStatus.requested);

  /// The tenant may still drop the move without any refund (nothing is paid yet).
  bool get canWithdraw => this == requested || this == quoted;
}

LatLng? _point(Object? json) {
  if (json is! Map) return null;
  final lat = json['lat'], lng = json['lng'];
  if (lat is! num || lng is! num) return null;
  return LatLng(lat.toDouble(), lng.toDouble());
}

Map<String, double> pointJson(LatLng p) => {
  'lat': double.parse(p.latitude.toStringAsFixed(6)),
  'lng': double.parse(p.longitude.toStringAsFixed(6)),
};

class WindowTimes {
  const WindowTimes({required this.window, required this.start, required this.end});

  final MoveWindow window;
  final String start;
  final String end;
}

/// What the request form needs (`GET /me/moves/defaults/`).
class MoveDefaults {
  const MoveDefaults({
    required this.destination,
    required this.windows,
    required this.maxDaysAhead,
    required this.maxHelpers,
  });

  /// The tenant's newest closed-deal home, or null.
  final LatLng? destination;
  final List<WindowTimes> windows;
  final int maxDaysAhead;
  final int maxHelpers;

  factory MoveDefaults.fromJson(Map<String, dynamic> json) => MoveDefaults(
    destination: _point(json['destination']),
    windows: [
      for (final w in (json['windows'] as List? ?? const []))
        WindowTimes(
          window: MoveWindow.fromApi((w as Map)['key'] as String?),
          start: w['start'] as String? ?? '',
          end: w['end'] as String? ?? '',
        ),
    ],
    maxDaysAhead: json['max_days_ahead'] as int? ?? 30,
    maxHelpers: json['max_helpers'] as int? ?? 4,
  );
}

class Mover {
  const Mover({required this.name, required this.phone});

  final String name;
  final String phone;
}

/// The latest collect for a move. [status] is `pending`, `succeeded`, `failed`,
/// `refund_in_progress` or `refunded`.
class MovePaymentInfo {
  const MovePaymentInfo({required this.id, required this.status, required this.provider});

  final int id;
  final String status;
  final String provider;

  bool get pending => status == 'pending';
}

class Move {
  const Move({
    required this.id,
    required this.size,
    required this.moveDate,
    required this.window,
    required this.windowStart,
    required this.windowEnd,
    required this.pickup,
    required this.pickupNote,
    required this.destination,
    required this.destinationNote,
    required this.helpers,
    required this.tenantNote,
    required this.status,
    required this.priceTsh,
    required this.quoteExpiresAt,
    required this.mover,
    required this.canPay,
    required this.canCancel,
    required this.cancelReason,
    required this.payment,
  });

  final int id;
  final TruckSize size;
  final DateTime moveDate;
  final MoveWindow window;
  final DateTime windowStart;
  final DateTime windowEnd;
  final LatLng? pickup;
  final String pickupNote;
  final LatLng? destination;
  final String destinationNote;
  final int helpers;
  final String tenantNote;
  final MoveStatus status;
  final int? priceTsh;
  final DateTime? quoteExpiresAt;

  /// Only once booked.
  final Mover? mover;
  final bool canPay;

  /// A booked move outside the cancel cut-off.
  final bool canCancel;
  final String cancelReason;
  final MovePaymentInfo? payment;

  /// The tenant approved a wallet prompt and we are waiting for the provider.
  bool get paying => status == MoveStatus.quoted && (payment?.pending ?? false);

  factory Move.fromJson(Map<String, dynamic> json) {
    final mover = json['mover'];
    final payment = json['payment'];
    return Move(
      id: json['id'] as int,
      size: TruckSize.fromApi(json['size'] as String?),
      moveDate: DateTime.tryParse(json['move_date'] as String? ?? '') ?? DateTime(1970),
      window: MoveWindow.fromApi(json['window'] as String?),
      windowStart: DateTime.tryParse(json['window_start'] as String? ?? '') ?? DateTime(1970),
      windowEnd: DateTime.tryParse(json['window_end'] as String? ?? '') ?? DateTime(1970),
      pickup: _point(json['pickup']),
      pickupNote: json['pickup_note'] as String? ?? '',
      destination: _point(json['destination']),
      destinationNote: json['destination_note'] as String? ?? '',
      helpers: json['helpers'] as int? ?? 0,
      tenantNote: json['tenant_note'] as String? ?? '',
      status: MoveStatus.fromApi(json['status'] as String?),
      priceTsh: json['price_tsh'] as int?,
      quoteExpiresAt: DateTime.tryParse(json['quote_expires_at'] as String? ?? ''),
      mover: mover is Map
          ? Mover(name: mover['name'] as String? ?? '', phone: mover['phone'] as String? ?? '')
          : null,
      canPay: json['can_pay'] as bool? ?? false,
      canCancel: json['can_cancel'] as bool? ?? false,
      cancelReason: json['cancel_reason'] as String? ?? '',
      payment: payment is Map
          ? MovePaymentInfo(
              id: payment['id'] as int,
              status: payment['status'] as String? ?? '',
              provider: payment['provider'] as String? ?? '',
            )
          : null,
    );
  }
}

/// The form's answers for `POST /me/moves/`.
class MoveDraft {
  const MoveDraft({
    required this.size,
    required this.moveDate,
    required this.window,
    required this.pickup,
    required this.destination,
    this.pickupNote = '',
    this.destinationNote = '',
    this.helpers = 0,
    this.tenantNote = '',
  });

  final TruckSize size;
  final DateTime moveDate;
  final MoveWindow window;
  final LatLng pickup;
  final LatLng destination;
  final String pickupNote;
  final String destinationNote;
  final int helpers;
  final String tenantNote;

  Map<String, dynamic> toJson() => {
    'size': size.api,
    'move_date':
        '${moveDate.year.toString().padLeft(4, '0')}-${moveDate.month.toString().padLeft(2, '0')}-'
        '${moveDate.day.toString().padLeft(2, '0')}',
    'window': window.api,
    'pickup': pointJson(pickup),
    'pickup_note': pickupNote,
    'destination': pointJson(destination),
    'destination_note': destinationNote,
    'helpers': helpers,
    'tenant_note': tenantNote,
  };
}
