import '../listings/models.dart';

/// What a gate sign points at (`GET /signs/<code>/`, contracts/api.md).
enum SignState {
  available('available'),
  unavailable('unavailable'),
  revoked('revoked');

  const SignState(this.api);

  final String api;

  static SignState fromApi(String? value) =>
      SignState.values.firstWhere((s) => s.api == value, orElse: () => SignState.revoked);
}

class SignResolution {
  const SignResolution({
    required this.code,
    required this.state,
    required this.listingId,
    required this.suggestions,
  });

  /// The code as printed, e.g. `ABCD-EFGH`.
  final String code;
  final SignState state;

  /// Set only when [state] is [SignState.available].
  final int? listingId;

  /// Up to 3 verified listings nearby when the room is no longer available.
  final List<ListingCard> suggestions;

  factory SignResolution.fromJson(Map<String, dynamic> json) => SignResolution(
    code: json['code'] as String? ?? '',
    state: SignState.fromApi(json['state'] as String?),
    listingId: json['listing_id'] as int?,
    suggestions: [
      for (final s in (json['suggestions'] ?? const []) as List)
        ListingCard.fromJson(s as Map<String, dynamic>),
    ],
  );
}
