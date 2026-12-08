import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import '../deals/models.dart';
import '../viewings/wallets.dart';
import 'models.dart';
import 'rent_labels.dart';
import 'rent_pay_sheet.dart';
import 'rent_providers.dart';
import 'rent_repository.dart';

/// A due date (a Dar es Salaam calendar date, no time), e.g. "Mar 1, 2027" / "1 Mac 2027".
String formatDueDate(DateTime date, String locale) {
  try {
    return DateFormat.yMMMd(locale).format(date);
  } catch (_) {
    return DateFormat.yMMMd('en').format(date);
  }
}

/// Rent under management, shown at the top of My home (plugged in via `myHomeExtraProvider`).
/// Renders nothing when the tenant has no managed home.
class RentSection extends ConsumerWidget {
  const RentSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final rent = ref.watch(rentProvider);
    return rent.when(
      loading: () => const SizedBox.shrink(),
      error: (_, _) => const SizedBox.shrink(),
      data: (tenancies) => Column(
        key: const ValueKey('rent-section'),
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [for (final tenancy in tenancies) _TenancyCard(tenancy: tenancy)],
      ),
    );
  }
}

class _TenancyCard extends ConsumerWidget {
  const _TenancyCard({required this.tenancy});

  final ManagedTenancy tenancy;

  Future<void> _pay(BuildContext context, WidgetRef ref, RentMonth month) async {
    final t = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final phone = ref.read(authProvider).value?.phone ?? '';
    final choice = await showRentPaySheet(context, amountTsh: month.amountTsh, phone: phone);
    if (choice == null || !context.mounted) return;
    try {
      final payment = await ref.read(rentRepositoryProvider).pay(month.id, choice.method, choice.phone);
      if (context.mounted) context.push('/rent/pay/${payment.id}');
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(rentErrorText(t, e))));
      ref.invalidate(rentProvider);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final month = tenancy.nextMonth;
    final muted = theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant);
    return Card(
      key: ValueKey('rent-tenancy-${tenancy.id}'),
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.home_outlined, color: theme.colorScheme.primary),
                const SizedBox(width: 8),
                Expanded(child: Text(t.rentTitle, style: theme.textTheme.titleMedium)),
                TenancyStatusChip(status: tenancy.status),
              ],
            ),
            Text(tenancy.listingTitle, style: muted),
            const SizedBox(height: 12),
            if (tenancy.status == TenancyStatus.paused)
              _Note(key: const ValueKey('rent-paused-note'), text: t.rentPausedNote),
            if (tenancy.status == TenancyStatus.ended)
              _Note(key: const ValueKey('rent-ended-note'), text: t.rentEndedNote),
            if (month == null)
              Text(t.rentAllPaid, key: const ValueKey('rent-all-paid'))
            else ...[
              Text(
                t.rentNextDue(formatTsh(month.amountTsh), formatDueDate(month.dueDate, locale)),
                key: const ValueKey('rent-next-due'),
                style: theme.textTheme.titleSmall,
              ),
              const SizedBox(height: 4),
              Text(
                switch (month.status) {
                  RentMonthStatus.overdue => t.rentDaysLate(month.daysLate),
                  _ when month.daysLeft == 0 => t.rentDueToday,
                  _ => t.rentDueInDays(month.daysLeft),
                },
                key: const ValueKey('rent-due-when'),
                style: month.status == RentMonthStatus.overdue
                    ? theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.error)
                    : muted,
              ),
              if (month.payable) ...[
                const SizedBox(height: 12),
                FilledButton.icon(
                  key: const ValueKey('rent-pay'),
                  onPressed: () => _pay(context, ref, month),
                  icon: const Icon(Icons.payments_outlined),
                  label: Text(t.rentPay),
                ),
              ],
            ],
            _History(tenancy: tenancy),
          ],
        ),
      ),
    );
  }
}

class _Note extends StatelessWidget {
  const _Note({super.key, required this.text});

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 8),
    child: Row(
      children: [
        const Icon(Icons.info_outline, size: 18),
        const SizedBox(width: 6),
        Expanded(child: Text(text)),
      ],
    ),
  );
}

class _History extends ConsumerWidget {
  const _History({required this.tenancy});

  final ManagedTenancy tenancy;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return ExpansionTile(
      key: ValueKey('rent-history-${tenancy.id}'),
      tilePadding: EdgeInsets.zero,
      title: Text(t.rentHistory),
      children: [_HistoryList(tenancyId: tenancy.id)],
    );
  }
}

class _HistoryList extends ConsumerWidget {
  const _HistoryList({required this.tenancyId});

  final int tenancyId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final months = ref.watch(rentMonthsProvider(tenancyId));
    return months.when(
      loading: () => const Padding(padding: EdgeInsets.all(12), child: CircularProgressIndicator()),
      error: (e, _) => TextButton(
        onPressed: () => ref.invalidate(rentMonthsProvider(tenancyId)),
        child: Text(t.retry),
      ),
      data: (page) {
        final past = page.items.where((m) => !m.status.isOpen).toList();
        if (past.isEmpty) {
          return Padding(padding: const EdgeInsets.all(8), child: Text(t.rentHistoryEmpty));
        }
        return Column(
          children: [
            for (final m in past)
              ListTile(
                key: ValueKey('rent-month-${m.id}'),
                dense: true,
                contentPadding: EdgeInsets.zero,
                title: Text('${formatDueDate(m.dueDate, locale)} · ${formatTsh(m.amountTsh)}'),
                subtitle: Text(_monthLine(t, m, locale)),
              ),
          ],
        );
      },
    );
  }

  String _monthLine(AppLocalizations t, RentMonth m, String locale) {
    switch (m.status) {
      case RentMonthStatus.paid:
        final when = m.paidAt == null ? '' : formatSlotDay(m.paidAt!, locale);
        final method = DealMethod.fromApi(m.method);
        final how = method == null
            ? ''
            : ' · ${method.wallet == null ? t.dealPayBank : walletLabel(t, method.wallet!)}';
        return '${t.rentMonthPaid(when)}$how';
      case RentMonthStatus.paidOutside:
        return t.rentMonthPaidOutside;
      case RentMonthStatus.cancelled:
        return t.rentMonthCancelled;
      default:
        return t.rentMonthOpen;
    }
  }
}
