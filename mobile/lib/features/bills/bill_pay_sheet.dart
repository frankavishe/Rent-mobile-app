import 'package:flutter/material.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../viewings/models.dart';
import '../viewings/wallets.dart';

/// The wallet and phone the tenant pays a bill from.
typedef BillPayChoice = ({WalletProvider wallet, String phone});

/// Asks which wallet to pay [totalTsh] from (bills and moves take mobile money only). Null if
/// dismissed. [title] defaults to the bill title.
Future<BillPayChoice?> showBillPaySheet(
  BuildContext context, {
  required int totalTsh,
  required String phone,
  String? title,
}) => showModalBottomSheet<BillPayChoice>(
  context: context,
  isScrollControlled: true,
  showDragHandle: true,
  builder: (_) => BillPaySheet(totalTsh: totalTsh, phone: phone, title: title),
);

class BillPaySheet extends StatefulWidget {
  const BillPaySheet({super.key, required this.totalTsh, required this.phone, this.title});

  final int totalTsh;
  final String phone;
  final String? title;

  @override
  State<BillPaySheet> createState() => _BillPaySheetState();
}

class _BillPaySheetState extends State<BillPaySheet> {
  late final TextEditingController _phone;
  WalletProvider? _wallet;
  bool _walletTouched = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _phone = TextEditingController(text: widget.phone);
    _wallet = guessWallet(widget.phone);
  }

  @override
  void dispose() {
    _phone.dispose();
    super.dispose();
  }

  void _phoneChanged(String value) {
    setState(() {
      _error = null;
      if (!_walletTouched) _wallet = guessWallet(value) ?? _wallet;
    });
  }

  void _submit(AppLocalizations t) {
    final wallet = _wallet;
    if (wallet == null) return;
    if (!isTzMobile(_phone.text)) {
      setState(() => _error = t.payPhoneInvalid);
      return;
    }
    Navigator.of(context).pop((wallet: wallet, phone: _phone.text.trim()));
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Padding(
      padding: EdgeInsets.fromLTRB(16, 0, 16, 16 + MediaQuery.viewInsetsOf(context).bottom),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(widget.title ?? t.billPaySheetTitle, style: theme.textTheme.titleLarge),
          const SizedBox(height: 4),
          Text('${t.billTotal}: ${formatTsh(widget.totalTsh)}', style: theme.textTheme.titleMedium),
          const SizedBox(height: 16),
          Text(t.payWallet, style: theme.textTheme.labelLarge),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: [
              for (final w in WalletProvider.values)
                ChoiceChip(
                  key: ValueKey('bill-wallet-${w.api}'),
                  label: Text(walletLabel(t, w)),
                  selected: _wallet == w,
                  onSelected: (_) => setState(() {
                    _wallet = w;
                    _walletTouched = true;
                  }),
                ),
            ],
          ),
          const SizedBox(height: 16),
          TextField(
            key: const ValueKey('bill-pay-phone'),
            controller: _phone,
            keyboardType: TextInputType.phone,
            decoration: InputDecoration(
              labelText: t.payPhone,
              errorText: _error,
              border: const OutlineInputBorder(),
            ),
            onChanged: _phoneChanged,
          ),
          const SizedBox(height: 16),
          FilledButton(
            key: const ValueKey('bill-pay-submit'),
            style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
            onPressed: _wallet == null ? null : () => _submit(t),
            child: Text(t.billPayContinue),
          ),
        ],
      ),
    );
  }
}
