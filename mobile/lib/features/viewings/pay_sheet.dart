import 'package:flutter/material.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';
import 'wallets.dart';

/// The wallet and phone chosen to pay a deposit from.
typedef PaymentChoice = ({WalletProvider wallet, String phone});

/// Asks which wallet and number to pay the deposit from. Returns null if dismissed.
Future<PaymentChoice?> showPaySheet(
  BuildContext context, {
  required int amountTsh,
  required String phone,
}) => showModalBottomSheet<PaymentChoice>(
  context: context,
  isScrollControlled: true,
  showDragHandle: true,
  builder: (_) => PaySheet(amountTsh: amountTsh, phone: phone),
);

class PaySheet extends StatefulWidget {
  const PaySheet({super.key, required this.amountTsh, required this.phone});

  final int amountTsh;
  final String phone;

  @override
  State<PaySheet> createState() => _PaySheetState();
}

class _PaySheetState extends State<PaySheet> {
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
      // Follow the number's network until the user picks a wallet themselves.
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
    final amount = formatTsh(widget.amountTsh);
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
          Text(t.payTitle, style: theme.textTheme.titleLarge),
          const SizedBox(height: 4),
          Text(t.payAmount(amount), style: theme.textTheme.titleMedium),
          const SizedBox(height: 8),
          Text(
            t.payRules,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 16),
          Text(t.payWallet, style: theme.textTheme.labelLarge),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            children: [
              for (final w in WalletProvider.values)
                ChoiceChip(
                  key: ValueKey('pay-wallet-${w.api}'),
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
            key: const ValueKey('pay-phone'),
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
            key: const ValueKey('pay-submit'),
            style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
            onPressed: _wallet == null ? null : () => _submit(t),
            child: Text(t.paySubmit(amount)),
          ),
        ],
      ),
    );
  }
}
