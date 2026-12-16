import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import 'bill_labels.dart';
import 'bill_pay_sheet.dart';
import 'bills_providers.dart';
import 'bills_repository.dart';
import 'models.dart';

/// Buy a LUKU token or pay a DAWASA bill (`/services/bills`): look up, amount, then pay by wallet.
class BillPayScreen extends ConsumerStatefulWidget {
  const BillPayScreen({super.key});

  @override
  ConsumerState<BillPayScreen> createState() => _BillPayScreenState();
}

class _BillPayScreenState extends ConsumerState<BillPayScreen> {
  final _number = TextEditingController();
  final _amount = TextEditingController();
  BillKind _kind = BillKind.luku;
  BillLookup? _found;
  Object? _lookupError;
  Object? _payError;
  bool _lookingUp = false;
  bool _paying = false;

  @override
  void dispose() {
    _number.dispose();
    _amount.dispose();
    super.dispose();
  }

  void _setKind(BillKind kind) {
    if (kind == _kind) return;
    setState(() {
      _kind = kind;
      _number.clear();
      _amount.clear();
      _found = null;
      _lookupError = null;
      _payError = null;
    });
  }

  void _numberChanged(String _) {
    if (_found == null && _lookupError == null) return;
    setState(() {
      _found = null;
      _lookupError = null;
    });
  }

  Future<void> _lookup() async {
    final number = _number.text.trim();
    if (number.isEmpty) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _lookingUp = true;
      _lookupError = null;
      _payError = null;
      _found = null;
    });
    try {
      final found = await ref.read(billsRepositoryProvider).lookup(_kind, number);
      if (!mounted) return;
      setState(() {
        _found = found;
        final outstanding = found.outstandingTsh;
        if (_kind == BillKind.dawasa && outstanding != null && outstanding > 0) {
          _amount.text = '$outstanding';
        }
      });
    } catch (e) {
      if (mounted) setState(() => _lookupError = e);
    } finally {
      if (mounted) setState(() => _lookingUp = false);
    }
  }

  void _useSaved(SavedAccount account) {
    _number.text = account.number;
    _lookup();
  }

  int? get _amountTsh => int.tryParse(_amount.text.replaceAll(RegExp(r'[,\s]'), ''));

  bool _inRange(BillSettings settings) {
    final amount = _amountTsh;
    final found = _found;
    if (amount == null || found == null) return false;
    final max = settings.maxFor(_kind, outstandingTsh: found.outstandingTsh);
    if (max != null && max <= 0) return false;
    return amount >= settings.minFor(_kind) && (max == null || amount <= max);
  }

  Future<void> _pay(BillSettings settings) async {
    final found = _found;
    final amount = _amountTsh;
    if (found == null || amount == null) return;
    final choice = await showBillPaySheet(
      context,
      totalTsh: amount + settings.feeTsh,
      phone: ref.read(authProvider).value?.phone ?? '',
    );
    if (choice == null || !mounted) return;
    setState(() {
      _paying = true;
      _payError = null;
    });
    try {
      final purchase = await ref.read(billsRepositoryProvider).buy(
        kind: _kind,
        number: found.number,
        amountTsh: amount,
        wallet: choice.wallet,
        payerPhone: choice.phone,
      );
      ref.invalidate(billPurchasesProvider);
      if (mounted) context.push('/services/bills/${purchase.id}');
    } catch (e) {
      if (mounted) setState(() => _payError = e);
    } finally {
      if (mounted) setState(() => _paying = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final settings = ref.watch(billSettingsProvider);
    // Keeps the session loaded so the pay sheet can pre-fill the tenant's own number.
    ref.watch(authProvider);
    return Scaffold(
      appBar: AppBar(
        title: Text(t.billPayTitle),
        actions: [
          IconButton(
            key: const ValueKey('bill-history'),
            tooltip: t.servicesBillHistory,
            icon: const Icon(Icons.receipt_long_outlined),
            onPressed: () => context.push('/services/bills/history'),
          ),
        ],
      ),
      body: settings.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(billErrorText(t, error)),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: () => ref.invalidate(billSettingsProvider),
                child: Text(t.retry),
              ),
            ],
          ),
        ),
        data: (s) => _form(context, t, s),
      ),
    );
  }

  Widget _form(BuildContext context, AppLocalizations t, BillSettings settings) {
    final theme = Theme.of(context);
    final saved = (ref.watch(savedAccountsProvider).value ?? const <SavedAccount>[])
        .where((a) => a.kind == _kind)
        .toList();
    final found = _found;
    final amount = _amountTsh;
    final min = settings.minFor(_kind);
    final max = settings.maxFor(_kind, outstandingTsh: found?.outstandingTsh);
    final valid = _inRange(settings);
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SegmentedButton<BillKind>(
          key: const ValueKey('bill-kind'),
          segments: [
            for (final k in BillKind.values)
              ButtonSegment(
                value: k,
                label: Text(billKindLabel(t, k), key: ValueKey('bill-kind-${k.api}')),
                icon: Icon(k == BillKind.luku ? Icons.bolt_outlined : Icons.water_drop_outlined),
              ),
          ],
          selected: {_kind},
          onSelectionChanged: (s) => _setKind(s.first),
        ),
        if (saved.isNotEmpty) ...[
          const SizedBox(height: 16),
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: [
              for (final a in saved)
                ActionChip(
                  key: ValueKey('bill-saved-${a.id}'),
                  avatar: const Icon(Icons.bookmark_outline, size: 18),
                  label: Text(a.nickname),
                  onPressed: () => _useSaved(a),
                ),
            ],
          ),
        ],
        const SizedBox(height: 16),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: TextField(
                key: const ValueKey('bill-number'),
                controller: _number,
                keyboardType: TextInputType.number,
                decoration: InputDecoration(
                  labelText: _kind == BillKind.luku ? t.billMeterNumber : t.billAccountNumber,
                  errorText: _lookupError == null ? null : billErrorText(t, _lookupError!),
                  errorMaxLines: 2,
                  border: const OutlineInputBorder(),
                ),
                onChanged: _numberChanged,
                onSubmitted: (_) => _lookup(),
              ),
            ),
            const SizedBox(width: 8),
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: FilledButton.tonal(
                key: const ValueKey('bill-lookup'),
                onPressed: _lookingUp ? null : _lookup,
                style: FilledButton.styleFrom(minimumSize: const Size(0, 48)),
                child: _lookingUp
                    ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : Text(t.billLookUp),
              ),
            ),
          ],
        ),
        if (found != null) ...[
          const SizedBox(height: 12),
          Card(
            key: const ValueKey('bill-found'),
            child: ListTile(
              leading: const Icon(Icons.verified_user_outlined),
              title: Text(t.billCustomer(found.customerName)),
              subtitle: found.outstandingTsh == null
                  ? null
                  : Text(t.billOutstanding(formatTsh(found.outstandingTsh!))),
            ),
          ),
          if (_kind == BillKind.dawasa && (found.outstandingTsh ?? 0) <= 0)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                t.errorNothingToPay,
                key: const ValueKey('bill-nothing-to-pay'),
                style: TextStyle(color: theme.colorScheme.error),
              ),
            )
          else ...[
            const SizedBox(height: 16),
            TextField(
              key: const ValueKey('bill-amount'),
              controller: _amount,
              keyboardType: TextInputType.number,
              decoration: InputDecoration(
                labelText: t.billAmount,
                prefixText: 'TSh ',
                helperText: max == null ? null : t.billAmountRange(formatTsh(min), formatTsh(max)),
                errorText: amount != null && !valid ? t.errorAmountOutOfRange : null,
                border: const OutlineInputBorder(),
              ),
              onChanged: (_) => setState(() => _payError = null),
            ),
            const SizedBox(height: 16),
            _Line(label: t.billAmount, value: formatTsh(valid ? amount! : 0)),
            _Line(label: t.billFee, value: formatTsh(settings.feeTsh), key: const ValueKey('bill-fee')),
            const Divider(),
            _Line(
              key: const ValueKey('bill-total'),
              label: t.billTotal,
              value: formatTsh(valid ? amount! + settings.feeTsh : 0),
              bold: true,
            ),
          ],
        ],
        if (_payError != null) ...[
          const SizedBox(height: 12),
          Text(
            billErrorText(t, _payError!),
            key: const ValueKey('bill-pay-error'),
            style: TextStyle(color: theme.colorScheme.error),
          ),
        ],
        const SizedBox(height: 20),
        FilledButton(
          key: const ValueKey('bill-pay'),
          style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
          onPressed: valid && !_paying ? () => _pay(settings) : null,
          child: _paying
              ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
              : Text(t.billPayButton(formatTsh(valid ? amount! + settings.feeTsh : 0))),
        ),
      ],
    );
  }
}

class _Line extends StatelessWidget {
  const _Line({super.key, required this.label, required this.value, this.bold = false});

  final String label;
  final String value;
  final bool bold;

  @override
  Widget build(BuildContext context) {
    final style = bold ? Theme.of(context).textTheme.titleMedium : null;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: Row(
        children: [
          Expanded(child: Text(label, style: style)),
          Text(value, style: style),
        ],
      ),
    );
  }
}
