/// Data classes mirroring contracts/api.md (Phase 1).
library;

class NeighborhoodRef {
  const NeighborhoodRef({required this.slug, required this.name});

  final String slug;
  final String name;

  factory NeighborhoodRef.fromJson(Map<String, dynamic> json) =>
      NeighborhoodRef(slug: json['slug'] as String, name: json['name'] as String);
}

class Neighborhood {
  const Neighborhood({
    required this.slug,
    required this.name,
    required this.ward,
    required this.district,
    required this.verifiedListingCount,
  });

  final String slug;
  final String name;
  final String ward;
  final String district;
  final int verifiedListingCount;

  factory Neighborhood.fromJson(Map<String, dynamic> json) => Neighborhood(
        slug: json['slug'] as String,
        name: json['name'] as String,
        ward: (json['ward'] ?? '') as String,
        district: (json['district'] ?? '') as String,
        verifiedListingCount: (json['verified_listing_count'] ?? 0) as int,
      );
}

class ListingCard {
  const ListingCard({
    required this.id,
    required this.title,
    required this.listingType,
    required this.rentTsh,
    required this.advanceMonths,
    required this.neighborhood,
    required this.landmark,
    required this.thumbnailUrl,
    required this.hasVideo,
    required this.verifiedAt,
    required this.isFavourite,
  });

  final int id;
  final String title;
  final String listingType;
  final int rentTsh;
  final int advanceMonths;
  final NeighborhoodRef neighborhood;
  final String landmark;
  final String? thumbnailUrl;
  final bool hasVideo;
  final DateTime? verifiedAt;
  final bool isFavourite;

  ListingCard copyWithFavourite(bool value) => ListingCard(
        id: id,
        title: title,
        listingType: listingType,
        rentTsh: rentTsh,
        advanceMonths: advanceMonths,
        neighborhood: neighborhood,
        landmark: landmark,
        thumbnailUrl: thumbnailUrl,
        hasVideo: hasVideo,
        verifiedAt: verifiedAt,
        isFavourite: value,
      );

  /// e.g. "Sinza Mori · 3 mins from Shekilango Rd"
  String get locationTag =>
      landmark.isEmpty ? neighborhood.name : '${neighborhood.name} · $landmark';

  factory ListingCard.fromJson(Map<String, dynamic> json) => ListingCard(
        id: json['id'] as int,
        title: json['title'] as String,
        listingType: json['listing_type'] as String,
        rentTsh: json['rent_tsh'] as int,
        advanceMonths: json['advance_months'] as int,
        neighborhood: NeighborhoodRef.fromJson(json['neighborhood'] as Map<String, dynamic>),
        landmark: (json['landmark'] ?? '') as String,
        thumbnailUrl: json['thumbnail_url'] as String?,
        hasVideo: (json['has_video'] ?? false) as bool,
        verifiedAt: DateTime.tryParse((json['verified_at'] ?? '') as String),
        isFavourite: (json['is_favourite'] ?? false) as bool,
      );
}

enum MediaKind { video, photo }

class Media {
  const Media({required this.id, required this.kind, required this.url, this.thumbnailUrl});

  final int id;
  final MediaKind kind;
  final String url;
  final String? thumbnailUrl;

  factory Media.fromJson(Map<String, dynamic> json) => Media(
        id: json['id'] as int,
        kind: json['kind'] == 'video' ? MediaKind.video : MediaKind.photo,
        url: json['url'] as String,
        thumbnailUrl: json['thumbnail_url'] as String?,
      );
}

class ListingDetail {
  const ListingDetail({
    required this.card,
    required this.description,
    required this.amenities,
    required this.lukuMeter,
    required this.dawasaWater,
    required this.waterTank,
    required this.approxLat,
    required this.approxLng,
    required this.media,
  });

  final ListingCard card;
  final String description;
  final List<String> amenities;
  final String lukuMeter;
  final bool dawasaWater;
  final bool waterTank;
  final double approxLat;
  final double approxLng;
  final List<Media> media;

  factory ListingDetail.fromJson(Map<String, dynamic> json) => ListingDetail(
        card: ListingCard.fromJson(json),
        description: (json['description'] ?? '') as String,
        amenities: List<String>.from((json['amenities'] ?? const []) as List),
        lukuMeter: (json['luku_meter'] ?? 'none') as String,
        dawasaWater: (json['dawasa_water'] ?? false) as bool,
        waterTank: (json['water_tank'] ?? false) as bool,
        approxLat: (json['approx_lat'] as num).toDouble(),
        approxLng: (json['approx_lng'] as num).toDouble(),
        media: [
          for (final m in (json['media'] ?? const []) as List) Media.fromJson(m as Map<String, dynamic>)
        ],
      );
}

class ListingFilter {
  const ListingFilter({
    this.neighborhoods = const {},
    this.types = const {},
    this.minRent,
    this.maxRent,
  });

  final Set<String> neighborhoods;
  final Set<String> types;
  final int? minRent;
  final int? maxRent;

  bool get isEmpty => activeCount == 0;

  int get activeCount =>
      (neighborhoods.isNotEmpty ? 1 : 0) +
      (types.isNotEmpty ? 1 : 0) +
      (minRent != null || maxRent != null ? 1 : 0);

  bool get isValid => minRent == null || maxRent == null || minRent! <= maxRent!;

  Map<String, dynamic> toQuery() => {
        if (neighborhoods.isNotEmpty) 'neighborhood': (neighborhoods.toList()..sort()).join(','),
        if (types.isNotEmpty) 'type': (types.toList()..sort()).join(','),
        'min_rent': ?minRent,
        'max_rent': ?maxRent,
      };

  @override
  bool operator ==(Object other) =>
      other is ListingFilter &&
      _setEq(other.neighborhoods, neighborhoods) &&
      _setEq(other.types, types) &&
      other.minRent == minRent &&
      other.maxRent == maxRent;

  @override
  int get hashCode => Object.hash(
        Object.hashAllUnordered(neighborhoods),
        Object.hashAllUnordered(types),
        minRent,
        maxRent,
      );

  static bool _setEq(Set<String> a, Set<String> b) => a.length == b.length && a.containsAll(b);
}

class PageResult<T> {
  const PageResult({required this.items, required this.hasNext, required this.count});

  final List<T> items;
  final bool hasNext;
  final int count;
}

const listingTypes = ['single_room', 'master', 'self_contained', 'house'];
