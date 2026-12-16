/// LUKU (prepaid electricity) or DAWASA (water). Unknown values fall back to [luku].
enum BillKind {
  luku('luku'),
  dawasa('dawasa');

  const BillKind(this.api);

  final String api;

  static BillKind fromApi(String? value) =>
      BillKind.values.firstWhere((k) => k.api == value, orElse: () => BillKind.luku);
}

/// The tenant's view of a purchase (contracts/api.md). Unknown values fall back to [processing].
enum BillStatus {
  awaitingPayment('awaiting_payment'),
  paymentFailed('payment_failed'),
  processing('processing'),
  delivered('delivered'),
  refundInProgress('refund_in_progress'),
  refunded('refunded');

  const BillStatus(this.api);

  final String api;

  static BillStatus fromApi(String? value) =>
      BillStatus.values.firstWhere((s) => s.api == value, orElse: () => BillStatus.processing);

  /// No more changes expected without the tenant doing something.
  bool get isFinal => this == delivered || this == refunded || this == paymentFailed;
}

/// Amount limits and the convenience fee (`GET /me/bills/settings/`).
class BillSettings {
  const BillSettings({
    required this.feeTsh,
    required this.lukuMinTsh,
    required this.lukuMaxTsh,
    required this.dawasaMinTsh,
  });

  final int feeTsh;
  final int lukuMinTsh;
  final int lukuMaxTsh;
  final int dawasaMinTsh;

  factory BillSettings.fromJson(Map<String, dynamic> json) => BillSettings(
    feeTsh: json['fee_tsh'] as int? ?? 0,
    lukuMinTsh: json['luku_min_tsh'] as int? ?? 0,
    lukuMaxTsh: json['luku_max_tsh'] as int? ?? 0,
    dawasaMinTsh: json['dawasa_min_tsh'] as int? ?? 0,
  );

  int minFor(BillKind kind) => kind == BillKind.luku ? lukuMinTsh : dawasaMinTsh;

  /// LUKU has a fixed maximum; DAWASA is capped by the outstanding bill.
  int? maxFor(BillKind kind, {int? outstandingTsh}) =>
      kind == BillKind.luku ? lukuMaxTsh : outstandingTsh;
}

/// What the provider knows about a meter or account.
class BillLookup {
  const BillLookup({
    required this.kind,
    required this.number,
    required this.customerName,
    required this.outstandingTsh,
  });

  final BillKind kind;

  /// The number as the server normalized it (digits only).
  final String number;
  final String customerName;

  /// DAWASA only.
  final int? outstandingTsh;

  factory BillLookup.fromJson(Map<String, dynamic> json) => BillLookup(
    kind: BillKind.fromApi(json['kind'] as String?),
    number: json['number'] as String? ?? '',
    customerName: json['customer_name'] as String? ?? '',
    outstandingTsh: json['outstanding_tsh'] as int?,
  );
}

class SavedAccount {
  const SavedAccount({
    required this.id,
    required this.kind,
    required this.number,
    required this.nickname,
    required this.customerName,
  });

  final int id;
  final BillKind kind;
  final String number;
  final String nickname;
  final String customerName;

  factory SavedAccount.fromJson(Map<String, dynamic> json) => SavedAccount(
    id: json['id'] as int,
    kind: BillKind.fromApi(json['kind'] as String?),
    number: json['number'] as String? ?? '',
    nickname: json['nickname'] as String? ?? '',
    customerName: json['customer_name'] as String? ?? '',
  );
}

class BillPurchase {
  const BillPurchase({
    required this.id,
    required this.kind,
    required this.number,
    required this.customerName,
    required this.amountTsh,
    required this.feeTsh,
    required this.totalTsh,
    required this.status,
    required this.token,
    required this.units,
    required this.receipt,
    required this.provider,
    required this.payerPhoneMasked,
    required this.createdAt,
  });

  final int id;
  final BillKind kind;
  final String number;
  final String customerName;
  final int amountTsh;
  final int feeTsh;
  final int totalTsh;
  final BillStatus status;

  /// Filled only once [BillStatus.delivered].
  final String token;
  final String units;
  final String receipt;

  /// `mpesa`, `airtel` or `mixx`.
  final String provider;
  final String payerPhoneMasked;
  final DateTime createdAt;

  factory BillPurchase.fromJson(Map<String, dynamic> json) => BillPurchase(
    id: json['id'] as int,
    kind: BillKind.fromApi(json['kind'] as String?),
    number: json['number'] as String? ?? '',
    customerName: json['customer_name'] as String? ?? '',
    amountTsh: json['amount_tsh'] as int? ?? 0,
    feeTsh: json['fee_tsh'] as int? ?? 0,
    totalTsh: json['total_tsh'] as int? ?? 0,
    status: BillStatus.fromApi(json['status'] as String?),
    token: json['token'] as String? ?? '',
    units: json['units'] as String? ?? '',
    receipt: json['receipt'] as String? ?? '',
    provider: json['provider'] as String? ?? '',
    payerPhoneMasked: json['payer_phone_masked'] as String? ?? '',
    createdAt: DateTime.tryParse(json['created_at'] as String? ?? '') ?? DateTime(1970),
  );
}

/// A LUKU token shown in groups of 4 digits, as printed on vending receipts.
String groupToken(String token) {
  final digits = token.replaceAll(RegExp(r'\s'), '');
  final groups = <String>[
    for (var i = 0; i < digits.length; i += 4)
      digits.substring(i, i + 4 > digits.length ? digits.length : i + 4),
  ];
  return groups.join(' ');
}
