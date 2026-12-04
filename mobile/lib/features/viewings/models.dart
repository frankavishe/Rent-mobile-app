enum ViewingStatus {
  confirmed('confirmed'),
  cancelledTenant('cancelled_tenant'),
  cancelledStaff('cancelled_staff'),
  attended('attended'),
  noShow('no_show');

  const ViewingStatus(this.api);

  final String api;

  static ViewingStatus fromApi(String? value) => ViewingStatus.values
      .firstWhere((s) => s.api == value, orElse: () => ViewingStatus.confirmed);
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
  );
}
