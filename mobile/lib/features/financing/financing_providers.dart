import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../deals/deals_providers.dart';
import 'financing_repository.dart';
import 'models.dart';

/// Financing for one deal, keyed by (deal id, consent language).
final financingProvider = FutureProvider.autoDispose.family<DealFinancing, (int, String)>(
  (ref, key) => ref.read(financingRepositoryProvider).forDeal(key.$1, lang: key.$2),
);

/// Financing actions; each refreshes the financing panel and the deal. Errors are [ApiException].
class FinancingActions {
  FinancingActions(this._ref);

  final Ref _ref;

  FinancingRepository get _repo => _ref.read(financingRepositoryProvider);

  void _refresh(int dealId) {
    _ref.invalidate(financingProvider);
    _ref.invalidate(dealProvider(dealId));
    _ref.invalidate(dealsListProvider);
  }

  Future<FinancingApplication> apply(int dealId, FinancingRequest request) async {
    final application = await _repo.apply(dealId, request);
    _refresh(dealId);
    return application;
  }

  Future<FinancingApplication> accept(int dealId, int applicationId) async {
    final application = await _repo.accept(applicationId);
    _refresh(dealId);
    return application;
  }

  Future<FinancingApplication> withdraw(int dealId, int applicationId) async {
    final application = await _repo.withdraw(applicationId);
    _refresh(dealId);
    return application;
  }
}

final financingActionsProvider = Provider<FinancingActions>(FinancingActions.new);
