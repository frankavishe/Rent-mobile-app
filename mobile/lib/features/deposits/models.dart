import '../viewings/models.dart';

/// One of the tenant's deposits (`GET /me/deposits/`).
class Deposit {
  const Deposit({
    required this.id,
    required this.status,
    required this.amountTsh,
    required this.provider,
    required this.payerPhoneMasked,
    required this.createdAt,
    required this.viewingId,
    required this.viewingStartsAt,
    required this.listingId,
    required this.listingTitle,
    required this.neighborhood,
  });

  final int id;
  final DepositStatus status;
  final int amountTsh;
  final WalletProvider? provider;
  final String payerPhoneMasked;
  final DateTime createdAt;
  final int viewingId;
  final DateTime viewingStartsAt;
  final int listingId;
  final String listingTitle;
  final String neighborhood;

  factory Deposit.fromJson(Map<String, dynamic> json) {
    final viewing = json['viewing'] as Map<String, dynamic>;
    final listing = json['listing'] as Map<String, dynamic>;
    return Deposit(
      id: json['id'] as int,
      status: DepositStatus.fromApi(json['status'] as String?),
      amountTsh: json['amount_tsh'] as int,
      provider: WalletProvider.fromApi(json['provider'] as String?),
      payerPhoneMasked: json['payer_phone_masked'] as String? ?? '',
      createdAt: DateTime.parse(json['created_at'] as String),
      viewingId: viewing['id'] as int,
      viewingStartsAt: DateTime.parse(viewing['starts_at'] as String),
      listingId: listing['id'] as int,
      listingTitle: listing['title'] as String? ?? '',
      neighborhood: (listing['neighborhood'] as Map?)?['name'] as String? ?? '',
    );
  }
}

/// A page of deposits plus the tenant's rent-credit total.
class DepositsPage {
  const DepositsPage({
    required this.items,
    required this.hasNext,
    required this.creditTotalTsh,
  });

  final List<Deposit> items;
  final bool hasNext;
  final int creditTotalTsh;
}
