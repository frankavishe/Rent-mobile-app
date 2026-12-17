/// Rent-split financing through a partner lender (Phase 7, contracts/api.md "Rent-split financing").
/// The lender lends and sets the plan; the app only shows the lender's figures.
library;

enum ApplicationStatus {
  sent('sent'),
  approved('approved'),
  declined('declined'),
  accepted('accepted'),
  funded('funded'),
  expired('expired'),
  withdrawn('withdrawn');

  const ApplicationStatus(this.api);

  final String api;

  static ApplicationStatus fromApi(String? value) =>
      ApplicationStatus.values.firstWhere((s) => s.api == value, orElse: () => ApplicationStatus.withdrawn);
}

/// The lender's repayment plan (display only).
class LenderPlan {
  const LenderPlan({required this.instalments, required this.instalmentTsh, required this.totalRepayableTsh});

  final int instalments;
  final int instalmentTsh;
  final int totalRepayableTsh;

  factory LenderPlan.fromJson(Map<String, dynamic> json) => LenderPlan(
    instalments: json['instalments'] as int? ?? 0,
    instalmentTsh: json['instalment_tsh'] as int? ?? 0,
    totalRepayableTsh: json['total_repayable_tsh'] as int? ?? 0,
  );
}

class FinancingApplication {
  const FinancingApplication({
    required this.id,
    required this.status,
    required this.lenderName,
    required this.amountTsh,
    required this.plan,
    required this.decisionReason,
    required this.canAccept,
    required this.canWithdraw,
  });

  final int id;
  final ApplicationStatus status;
  final String lenderName;
  final int amountTsh;
  final LenderPlan? plan;
  final String decisionReason;

  /// Approved and the lease is signed by the tenant.
  final bool canAccept;
  final bool canWithdraw;

  factory FinancingApplication.fromJson(Map<String, dynamic> json) => FinancingApplication(
    id: json['id'] as int,
    status: ApplicationStatus.fromApi(json['status'] as String?),
    lenderName: json['lender_name'] as String? ?? '',
    amountTsh: json['amount_tsh'] as int? ?? 0,
    plan: json['plan'] == null ? null : LenderPlan.fromJson(json['plan'] as Map<String, dynamic>),
    decisionReason: json['decision_reason'] as String? ?? '',
    canAccept: json['can_accept'] as bool? ?? false,
    canWithdraw: json['can_withdraw'] as bool? ?? false,
  );
}

/// `GET /me/deals/<id>/financing/`.
class DealFinancing {
  const DealFinancing({
    required this.available,
    required this.lenderName,
    required this.consentText,
    required this.consentVersion,
    required this.amountTsh,
    required this.application,
  });

  final bool available;
  final String lenderName;
  final String consentText;
  final String consentVersion;
  final int amountTsh;
  final FinancingApplication? application;

  /// Nothing to show: not offered here and never applied.
  bool get hidden => !available && application == null;

  factory DealFinancing.fromJson(Map<String, dynamic> json) => DealFinancing(
    available: json['available'] as bool? ?? false,
    lenderName: json['lender_name'] as String? ?? '',
    consentText: json['consent_text'] as String? ?? '',
    consentVersion: json['consent_version'] as String? ?? '',
    amountTsh: json['amount_tsh'] as int? ?? 0,
    application: json['application'] == null
        ? null
        : FinancingApplication.fromJson(json['application'] as Map<String, dynamic>),
  );
}

enum IncomeBand {
  lt300k('lt_300k'),
  b300k700k('300k_700k'),
  b700k1500k('700k_1500k'),
  gt1500k('gt_1500k');

  const IncomeBand(this.api);

  final String api;
}

enum IncomeSource {
  salaried('salaried'),
  business('business'),
  casual('casual'),
  other('other');

  const IncomeSource(this.api);

  final String api;
}

/// The body of `POST …/financing/apply/`.
class FinancingRequest {
  const FinancingRequest({
    required this.incomeBand,
    required this.incomeSource,
    required this.employer,
    required this.consentVersion,
    required this.language,
  });

  final IncomeBand incomeBand;
  final IncomeSource incomeSource;
  final String employer;
  final String consentVersion;
  final String language;

  Map<String, dynamic> toJson() => {
    'income_band': incomeBand.api,
    'income_source': incomeSource.api,
    'employer': employer,
    'consent': true,
    'consent_version': consentVersion,
    'language': language,
  };
}
