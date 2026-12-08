import '../deals/models.dart';

/// Where rent collection for a home is (contracts/api.md). Unknown values fall back to [ended].
enum TenancyStatus {
  active('active'),
  paused('paused'),
  ended('ended');

  const TenancyStatus(this.api);

  final String api;

  static TenancyStatus fromApi(String? value) =>
      TenancyStatus.values.firstWhere((s) => s.api == value, orElse: () => TenancyStatus.ended);
}

/// How a month looks to the tenant: open months are upcoming, due or overdue.
enum RentMonthStatus {
  upcoming('upcoming'),
  due('due'),
  overdue('overdue'),
  paid('paid'),
  paidOutside('paid_outside'),
  cancelled('cancelled');

  const RentMonthStatus(this.api);

  final String api;

  static RentMonthStatus fromApi(String? value) => RentMonthStatus.values
      .firstWhere((s) => s.api == value, orElse: () => RentMonthStatus.upcoming);

  bool get isOpen => this == upcoming || this == due || this == overdue;
}

DateTime _date(String? value) => DateTime.tryParse(value ?? '') ?? DateTime(1970);

class RentMonth {
  const RentMonth({
    required this.id,
    required this.dueDate,
    required this.amountTsh,
    required this.status,
    required this.paidAt,
    required this.method,
    required this.daysLeft,
    required this.daysLate,
    required this.payable,
  });

  final int id;

  /// A Dar es Salaam calendar date (no time).
  final DateTime dueDate;
  final int amountTsh;
  final RentMonthStatus status;
  final DateTime? paidAt;

  /// `mpesa`, `airtel`, `mixx`, `bank` or `outside`; empty while open.
  final String method;
  final int daysLeft;
  final int daysLate;
  final bool payable;

  factory RentMonth.fromJson(Map<String, dynamic> json) => RentMonth(
    id: json['id'] as int,
    dueDate: _date(json['due_date'] as String?),
    amountTsh: json['amount_tsh'] as int? ?? 0,
    status: RentMonthStatus.fromApi(json['display_status'] as String?),
    paidAt: DateTime.tryParse((json['paid_at'] ?? '') as String),
    method: json['method'] as String? ?? '',
    daysLeft: json['days_left'] as int? ?? 0,
    daysLate: json['days_late'] as int? ?? 0,
    payable: json['payable'] as bool? ?? false,
  );
}

/// A home whose rent the platform collects for the landlord.
class ManagedTenancy {
  const ManagedTenancy({
    required this.id,
    required this.dealId,
    required this.dealReference,
    required this.listingId,
    required this.listingTitle,
    required this.neighborhood,
    required this.status,
    required this.rentTsh,
    required this.nextMonth,
  });

  final int id;
  final int dealId;
  final String dealReference;
  final int listingId;
  final String listingTitle;
  final String neighborhood;
  final TenancyStatus status;
  final int rentTsh;
  final RentMonth? nextMonth;

  factory ManagedTenancy.fromJson(Map<String, dynamic> json) => ManagedTenancy(
    id: json['id'] as int,
    dealId: json['deal_id'] as int? ?? 0,
    dealReference: json['deal_reference'] as String? ?? '',
    listingId: (json['listing'] as Map?)?['id'] as int? ?? 0,
    listingTitle: (json['listing'] as Map?)?['title'] as String? ?? '',
    neighborhood: ((json['listing'] as Map?)?['neighborhood'] as Map?)?['name'] as String? ?? '',
    status: TenancyStatus.fromApi(json['status'] as String?),
    rentTsh: json['rent_tsh'] as int? ?? 0,
    nextMonth: json['next_month'] == null
        ? null
        : RentMonth.fromJson(json['next_month'] as Map<String, dynamic>),
  );
}

/// One rent payment request. [status] is `pending`, `succeeded`, `failed` or `closed`.
class RentPayment {
  const RentPayment({
    required this.id,
    required this.monthId,
    required this.status,
    required this.monthStatus,
    required this.method,
    required this.amountTsh,
    required this.payerPhoneMasked,
    required this.bank,
  });

  final int id;
  final int monthId;
  final String status;

  /// The month's stored status: `open`, `paid`, `paid_outside` or `cancelled`.
  final String monthStatus;
  final DealMethod? method;
  final int amountTsh;
  final String? payerPhoneMasked;
  final BankInstructions? bank;

  bool get isPending => status == 'pending';
  bool get isPaid => status == 'succeeded' && monthStatus == 'paid';

  /// Declined, replaced, or the money is being refunded (wrong amount, month already settled).
  bool get isFailed => !isPending && !isPaid;

  factory RentPayment.fromJson(Map<String, dynamic> json) => RentPayment(
    id: json['id'] as int,
    monthId: json['month_id'] as int? ?? 0,
    status: json['status'] as String? ?? 'pending',
    monthStatus: json['month_status'] as String? ?? 'open',
    method: DealMethod.fromApi(json['method'] as String?),
    amountTsh: json['amount_tsh'] as int? ?? 0,
    payerPhoneMasked: json['payer_phone_masked'] as String?,
    bank: json['bank'] == null
        ? null
        : BankInstructions.fromJson(json['bank'] as Map<String, dynamic>),
  );
}
