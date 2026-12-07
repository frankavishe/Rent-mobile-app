enum ViewingStatus {
  awaitingPayment('awaiting_payment'),
  confirmed('confirmed'),
  cancelledTenant('cancelled_tenant'),
  cancelledStaff('cancelled_staff'),
  attended('attended'),
  noShow('no_show'),
  expired('expired');

  const ViewingStatus(this.api);

  final String api;

  /// Unknown values fall back to [expired] so an unrecognised state never looks confirmed.
  static ViewingStatus fromApi(String? value) => ViewingStatus.values
      .firstWhere((s) => s.api == value, orElse: () => ViewingStatus.expired);
}

/// Mobile-money wallets the deposit can be paid from.
enum WalletProvider {
  mpesa('mpesa'),
  airtel('airtel'),
  mixx('mixx');

  const WalletProvider(this.api);

  final String api;

  static WalletProvider? fromApi(String? value) =>
      WalletProvider.values.where((w) => w.api == value).firstOrNull;
}

/// The deposit status a tenant sees (refund pending and failed both read "in progress").
enum DepositStatus {
  awaitingPayment('awaiting_payment'),
  paymentFailed('payment_failed'),
  held('held'),
  refundInProgress('refund_in_progress'),
  refunded('refunded'),
  forfeited('forfeited'),
  credited('credited');

  const DepositStatus(this.api);

  final String api;

  static DepositStatus fromApi(String? value) => DepositStatus.values
      .firstWhere((s) => s.api == value, orElse: () => DepositStatus.paymentFailed);
}

class DepositSummary {
  const DepositSummary({
    required this.id,
    required this.status,
    required this.amountTsh,
    required this.provider,
    required this.payerPhoneMasked,
  });

  final int id;
  final DepositStatus status;
  final int amountTsh;
  final WalletProvider? provider;
  final String payerPhoneMasked;

  factory DepositSummary.fromJson(Map<String, dynamic> json) => DepositSummary(
    id: json['id'] as int,
    status: DepositStatus.fromApi(json['status'] as String?),
    amountTsh: json['amount_tsh'] as int,
    provider: WalletProvider.fromApi(json['provider'] as String?),
    payerPhoneMasked: json['payer_phone_masked'] as String? ?? '',
  );
}

/// Free slots plus the deposit asked for when booking one.
class SlotsResult {
  const SlotsResult({required this.days, required this.depositAmountTsh});

  final List<SlotDay> days;
  final int depositAmountTsh;
}

/// A free slot. [startsAtRaw] is sent back to the server unchanged.
class Slot {
  const Slot({
    required this.startsAtRaw,
    required this.startsAt,
    required this.endsAt,
  });

  final String startsAtRaw;
  final DateTime startsAt;
  final DateTime endsAt;

  factory Slot.fromJson(Map<String, dynamic> json) => Slot(
    startsAtRaw: json['starts_at'] as String,
    startsAt: DateTime.parse(json['starts_at'] as String),
    endsAt: DateTime.parse(json['ends_at'] as String),
  );
}

class SlotDay {
  const SlotDay({required this.date, required this.slots});

  /// Local date in Dar es Salaam, `yyyy-mm-dd`.
  final String date;
  final List<Slot> slots;

  factory SlotDay.fromJson(Map<String, dynamic> json) => SlotDay(
    date: json['date'] as String,
    slots: [
      for (final s in json['slots'] as List)
        Slot.fromJson(s as Map<String, dynamic>),
    ],
  );
}

class ViewingListing {
  const ViewingListing({
    required this.id,
    required this.title,
    required this.neighborhood,
    required this.landmark,
    required this.thumbnailUrl,
  });

  final int id;
  final String title;
  final String neighborhood;
  final String landmark;
  final String? thumbnailUrl;

  factory ViewingListing.fromJson(Map<String, dynamic> json) => ViewingListing(
    id: json['id'] as int,
    title: json['title'] as String? ?? '',
    neighborhood: (json['neighborhood'] as Map?)?['name'] as String? ?? '',
    landmark: json['landmark'] as String? ?? '',
    thumbnailUrl: json['thumbnail_url'] as String?,
  );
}

class MyViewing {
  const MyViewing({
    required this.id,
    required this.status,
    required this.startsAt,
    required this.endsAt,
    required this.listing,
    required this.canCancel,
    required this.locationRevealed,
    this.exactLat,
    this.exactLng,
    this.holdExpiresAt,
    this.deposit,
    this.canTakeRoom = false,
    this.dealId,
  });

  final int id;
  final ViewingStatus status;
  final DateTime startsAt;
  final DateTime endsAt;
  final ViewingListing listing;
  final bool canCancel;

  /// True only on the viewing day while confirmed; then [exactLat]/[exactLng] are set.
  final bool locationRevealed;
  final double? exactLat;
  final double? exactLng;

  /// While [ViewingStatus.awaitingPayment]: when the slot hold ends.
  final DateTime? holdExpiresAt;

  /// Null for bookings made before deposits existed.
  final DepositSummary? deposit;

  /// Phase 5: the tenant attended and may start a deal for this room.
  final bool canTakeRoom;

  /// Phase 5: the tenant's latest deal started from this viewing, if any.
  final int? dealId;

  factory MyViewing.fromJson(Map<String, dynamic> json) => MyViewing(
    id: json['id'] as int,
    status: ViewingStatus.fromApi(json['status'] as String?),
    startsAt: DateTime.parse(json['starts_at'] as String),
    endsAt: DateTime.parse(json['ends_at'] as String),
    listing: ViewingListing.fromJson(json['listing'] as Map<String, dynamic>),
    canCancel: json['can_cancel'] as bool? ?? false,
    locationRevealed: json['location_revealed'] as bool? ?? false,
    exactLat: (json['exact_lat'] as num?)?.toDouble(),
    exactLng: (json['exact_lng'] as num?)?.toDouble(),
    holdExpiresAt: json['hold_expires_at'] == null
        ? null
        : DateTime.parse(json['hold_expires_at'] as String),
    deposit: json['deposit'] == null
        ? null
        : DepositSummary.fromJson(json['deposit'] as Map<String, dynamic>),
    canTakeRoom: json['can_take_room'] as bool? ?? false,
    dealId: json['deal_id'] as int?,
  );
}
