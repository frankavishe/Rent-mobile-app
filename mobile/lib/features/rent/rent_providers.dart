import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../listings/models.dart';
import 'models.dart';
import 'rent_repository.dart';

/// The tenant's managed tenancies (first page; tenants rarely have more than one).
final rentProvider = FutureProvider.autoDispose<List<ManagedTenancy>>((ref) async {
  final page = await ref.read(rentRepositoryProvider).myRent();
  return page.items;
});

/// One page of a tenancy's months, newest first.
final rentMonthsProvider = FutureProvider.autoDispose.family<PageResult<RentMonth>, int>(
  (ref, tenancyId) => ref.read(rentRepositoryProvider).months(tenancyId),
);

const rentPollInterval = Duration(seconds: 3);

/// A rent payment re-fetched every [rentPollInterval] while it is pending.
final rentPaymentPollProvider = StreamProvider.autoDispose.family<RentPayment, int>((ref, id) async* {
  final repo = ref.read(rentRepositoryProvider);
  Timer? wait;
  ref.onDispose(() => wait?.cancel());
  while (true) {
    final payment = await repo.payment(id);
    yield payment;
    if (!payment.isPending) {
      ref.invalidate(rentProvider);
      return;
    }
    final next = Completer<void>();
    wait = Timer(rentPollInterval, next.complete);
    await next.future;
  }
});
