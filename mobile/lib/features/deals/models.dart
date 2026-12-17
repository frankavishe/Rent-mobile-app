import '../viewings/models.dart';

/// Where a deal is (contracts/api.md). Unknown values fall back to [cancelled].
enum DealStatus {
  requested('requested'),
  offered('offered'),
  tenantSigned('tenant_signed'),
  paid('paid'),
  signed('signed'),
  closed('closed'),
  expired('expired'),
  cancelled('cancelled');

  const DealStatus(this.api);

  final String api;

  static DealStatus fromApi(String? value) => DealStatus.values
      .firstWhere((s) => s.api == value, orElse: () => DealStatus.cancelled);

  /// The landlord has signed: the room is the tenant's.
  bool get isDone => this == signed || this == closed;

  bool get isOver => this == expired || this == cancelled;
}

/// How the tenant pays a deal: a mobile wallet or a bank transfer.
enum DealMethod {
  mpesa('mpesa'),
  airtel('airtel'),
  mixx('mixx'),
  bank('bank');

  const DealMethod(this.api);

  final String api;

  static DealMethod? fromApi(String? value) =>
      DealMethod.values.where((m) => m.api == value).firstOrNull;

  static DealMethod fromWallet(WalletProvider wallet) => switch (wallet) {
    WalletProvider.mpesa => DealMethod.mpesa,
    WalletProvider.airtel => DealMethod.airtel,
    WalletProvider.mixx => DealMethod.mixx,
  };

  WalletProvider? get wallet => WalletProvider.fromApi(api);
}

/// The platform's bank account and the reference the tenant must quote.
class BankInstructions {
  const BankInstructions({
    required this.bankName,
    required this.accountName,
    required this.accountNumber,
    required this.reference,
  });

  final String bankName;
  final String accountName;
  final String accountNumber;
  final String reference;

  factory BankInstructions.fromJson(Map<String, dynamic> json) => BankInstructions(
    bankName: json['bank_name'] as String? ?? '',
    accountName: json['account_name'] as String? ?? '',
    accountNumber: json['account_number'] as String? ?? '',
    reference: json['reference'] as String? ?? '',
  );
}

/// The latest payment request of a deal. [status] is `pending`, `succeeded` or `failed`.
class DealPaymentInfo {
  const DealPaymentInfo({
    required this.status,
    required this.method,
    required this.payerPhoneMasked,
    required this.bank,
    required this.amountTsh,
    this.isLender = false,
  });

  final String status;

  /// Null for a partner-lender collect ([isLender]): tenants never pay by that method.
  final DealMethod? method;

  /// The partner lender pays this one (Phase 7 rent-split financing).
  final bool isLender;
  final String? payerPhoneMasked;
  final BankInstructions? bank;
  final int amountTsh;

  bool get isPending => status == 'pending';
  bool get isFailed => status == 'failed';

  factory DealPaymentInfo.fromJson(Map<String, dynamic> json) => DealPaymentInfo(
    status: json['status'] as String? ?? 'pending',
    method: DealMethod.fromApi(json['method'] as String?),
    payerPhoneMasked: json['payer_phone_masked'] as String?,
    bank: json['bank'] == null
        ? null
        : BankInstructions.fromJson(json['bank'] as Map<String, dynamic>),
    amountTsh: json['amount_tsh'] as int? ?? 0,
    isLender: json['method'] == 'lender',
  );
}

class LeaseSignatureInfo {
  const LeaseSignatureInfo({
    required this.role,
    required this.verifiedName,
    required this.nidaMasked,
    required this.signedAt,
  });

  final String role;
  final String verifiedName;
  final String nidaMasked;
  final DateTime? signedAt;

  factory LeaseSignatureInfo.fromJson(Map<String, dynamic> json) => LeaseSignatureInfo(
    role: json['role'] as String? ?? '',
    verifiedName: json['verified_name'] as String? ?? '',
    nidaMasked: json['nida_masked'] as String? ?? '',
    signedAt: json['signed_at'] == null
        ? null
        : DateTime.parse(json['signed_at'] as String),
  );
}

class LeaseInfo {
  const LeaseInfo({
    required this.status,
    required this.bodySw,
    required this.bodyEn,
    required this.url,
    required this.signatures,
  });

  final String status;
  final String bodySw;
  final String bodyEn;
  final String url;
  final List<LeaseSignatureInfo> signatures;

  String body(String language) => language == 'sw' ? bodySw : bodyEn;

  factory LeaseInfo.fromJson(Map<String, dynamic> json) => LeaseInfo(
    status: json['status'] as String? ?? 'draft',
    bodySw: json['body_sw'] as String? ?? '',
    bodyEn: json['body_en'] as String? ?? '',
    url: json['url'] as String? ?? '',
    signatures: [
      for (final s in json['signatures'] as List? ?? const [])
        LeaseSignatureInfo.fromJson(s as Map<String, dynamic>),
    ],
  );
}

/// Money going back to the tenant: `in_progress` or `refunded`.
class DealRefund {
  const DealRefund({required this.status, required this.amountTsh});

  final String status;
  final int amountTsh;

  bool get isDone => status == 'refunded';

  factory DealRefund.fromJson(Map<String, dynamic> json) => DealRefund(
    status: json['status'] as String? ?? 'in_progress',
    amountTsh: json['amount_tsh'] as int? ?? 0,
  );
}

DateTime? _date(Object? value) =>
    value == null ? null : DateTime.parse(value as String);

/// One row of `GET /me/deals/`.
class DealSummary {
  const DealSummary({
    required this.id,
    required this.reference,
    required this.status,
    required this.listing,
    required this.totalTsh,
    required this.offerExpiresAt,
    required this.createdAt,
  });

  final int id;
  final String reference;
  final DealStatus status;
  final ViewingListing listing;

  /// Null while [DealStatus.requested].
  final int? totalTsh;
  final DateTime? offerExpiresAt;
  final DateTime createdAt;

  factory DealSummary.fromJson(Map<String, dynamic> json) => DealSummary(
    id: json['id'] as int,
    reference: json['reference'] as String? ?? '',
    status: DealStatus.fromApi(json['status'] as String?),
    listing: ViewingListing.fromJson(json['listing'] as Map<String, dynamic>),
    totalTsh: json['total_tsh'] as int?,
    offerExpiresAt: _date(json['offer_expires_at']),
    createdAt: DateTime.parse(json['created_at'] as String),
  );
}

/// A deal in full (`GET /me/deals/<id>/`). Amounts are null while [DealStatus.requested].
class Deal {
  const Deal({
    required this.id,
    required this.reference,
    required this.status,
    required this.listing,
    required this.moveInDate,
    required this.rentTsh,
    required this.advanceMonths,
    required this.commissionTsh,
    required this.creditTsh,
    required this.totalTsh,
    required this.offerExpiresAt,
    required this.landlordSignBy,
    required this.lease,
    required this.payment,
    required this.refund,
    required this.cancelReason,
    required this.createdAt,
    this.fundedBy,
    this.lenderName = '',
  });

  final int id;
  final String reference;
  final DealStatus status;
  final ViewingListing listing;

  /// `tenant` or `lender` once paid, else null (Phase 7).
  final String? fundedBy;

  /// The partner lender's name when [fundedBy] is `lender`.
  final String lenderName;

  bool get fundedByLender => fundedBy == 'lender';

  /// `yyyy-mm-dd`.
  final String? moveInDate;
  final int? rentTsh;
  final int? advanceMonths;
  final int? commissionTsh;
  final int? creditTsh;
  final int? totalTsh;
  final DateTime? offerExpiresAt;
  final DateTime? landlordSignBy;
  final LeaseInfo? lease;
  final DealPaymentInfo? payment;
  final DealRefund? refund;
  final String? cancelReason;
  final DateTime createdAt;

  int? get rentTotalTsh =>
      rentTsh == null || advanceMonths == null ? null : rentTsh! * advanceMonths!;

  factory Deal.fromJson(Map<String, dynamic> json) => Deal(
    id: json['id'] as int,
    reference: json['reference'] as String? ?? '',
    status: DealStatus.fromApi(json['status'] as String?),
    listing: ViewingListing.fromJson(json['listing'] as Map<String, dynamic>),
    moveInDate: json['move_in_date'] as String?,
    rentTsh: json['rent_tsh'] as int?,
    advanceMonths: json['advance_months'] as int?,
    commissionTsh: json['commission_tsh'] as int?,
    creditTsh: json['credit_tsh'] as int?,
    totalTsh: json['total_tsh'] as int?,
    offerExpiresAt: _date(json['offer_expires_at']),
    landlordSignBy: _date(json['landlord_sign_by']),
    lease: json['lease'] == null
        ? null
        : LeaseInfo.fromJson(json['lease'] as Map<String, dynamic>),
    payment: json['payment'] == null
        ? null
        : DealPaymentInfo.fromJson(json['payment'] as Map<String, dynamic>),
    refund: json['refund'] == null
        ? null
        : DealRefund.fromJson(json['refund'] as Map<String, dynamic>),
    cancelReason: json['cancel_reason'] as String?,
    createdAt: DateTime.parse(json['created_at'] as String),
    fundedBy: json['funded_by'] as String?,
    lenderName: json['lender_name'] as String? ?? '',
  );
}

/// `POST sign/start/` answer.
class SignStart {
  const SignStart({required this.verifiedName, required this.codeSent});

  final String verifiedName;
  final bool codeSent;

  factory SignStart.fromJson(Map<String, dynamic> json) => SignStart(
    verifiedName: json['verified_name'] as String? ?? '',
    codeSent: json['code_sent'] as bool? ?? false,
  );
}
