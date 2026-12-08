import 'package:flutter/material.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../viewings/wallets.dart';
import 'models.dart';

/// How the tenant chose to pay: a wallet with its phone, or a bank transfer (phone null).
typedef DealPayChoice = ({DealMethod method, String? phone});

/// Asks how to pay the deal total. Returns null if dismissed.
Future<DealPayChoice?> showDealPaySheet(
  BuildContext context, {
  required int totalTsh,
  required String phone,
  String? title,
}) => showModalBottomSheet<DealPayChoice>(
  context: context,
  isScrollControlled: true,
  showDragHandle: true,
  builder: (_) => DealPaySheet(totalTsh: totalTsh, phone: phone, title: title),
);

class DealPaySheet extends StatefulWidget {
  const DealPaySheet({super.key, required this.totalTsh, required this.phone, this.title});

  final int totalTsh;
  final String phone;

  /// Defaults to "Pay for the room"; the rent pay sheet passes its own title.
  final String? title;

  @override
  State<DealPaySheet> createState() => _DealPaySheetState();
}

class _DealPaySheetState extends State<DealPaySheet> {
  late final TextEditingController _phone;
  DealMethod? _method;
  bool _methodTouched = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _phone = TextEditingController(text: widget.phone);
    final wallet = guessWallet(widget.phone);
    _method = wallet == null ? null : DealMethod.fromWallet(wallet);
  }

  @override
  void dispose() {
    _phone.dispose();
    super.dispose();
  }

  void _phoneChanged(String value) {
    setState(() {
      _error = null;
      if (!_methodTouched) {
        final wallet = guessWallet(value);
        if (wallet != null) _method = DealMethod.fromWallet(wallet);
      }
    });
  }

  String _label(AppLocalizations t, DealMethod method) =>
      method.wallet == null ? t.dealPayBank : walletLabel(t, method.wallet!);

  void _submit(AppLocalizations t) {
    final method = _method;
    if (method == null) return;
    if (method == DealMethod.bank) {
      Navigator.of(context).pop((method: method, phone: null));
      return;
    }
    if (!isTzMobile(_phone.text)) {
      setState(() => _error = t.payPhoneInvalid);
      return;
    }
    Navigator.of(context).pop((method: method, phone: _phone.text.trim()));
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final amount = formatTsh(widget.totalTsh);
    final bank = _method == DealMethod.bank;
    return Padding(
      padding: EdgeInsets.fromLTRB(
        16,
        0,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(widget.title ?? t.dealPayTitle, style: theme.textTheme.titleLarge),
          const SizedBox(height: 4),
          Text('${t.dealTotal}: $amount', style: theme.textTheme.titleMedium),
          const SizedBox(height: 16),
          Text(t.dealPayMethod, style: theme.textTheme.labelLarge),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: [
              for (final m in DealMethod.values)
                ChoiceChip(
                  key: ValueKey('deal-pay-method-${m.api}'),
                  label: Text(_label(t, m)),
                  selected: _method == m,
                  onSelected: (_) => setState(() {
                    _method = m;
                    _methodTouched = true;
                    _error = null;
                  }),
                ),
            ],
          ),
          if (!bank) ...[
            const SizedBox(height: 16),
            TextField(
              key: const ValueKey('deal-pay-phone'),
              controller: _phone,
              keyboardType: TextInputType.phone,
              decoration: InputDecoration(
                labelText: t.payPhone,
                errorText: _error,
                border: const OutlineInputBorder(),
              ),
              onChanged: _phoneChanged,
            ),
          ],
          const SizedBox(height: 16),
          FilledButton(
            key: const ValueKey('deal-pay-submit'),
            style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
            onPressed: _method == null ? null : () => _submit(t),
            child: Text(t.dealPay(amount)),
          ),
        ],
      ),
    );
  }
}
