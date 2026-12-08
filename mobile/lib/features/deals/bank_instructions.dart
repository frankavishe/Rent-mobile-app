import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../l10n/app_localizations.dart';
import 'models.dart';

/// The platform's bank account and the reference to quote, each with a copy button.
/// Shared by the deal and rent payment screens; [keyPrefix] keeps their test keys apart.
class BankInstructionsCard extends StatelessWidget {
  const BankInstructionsCard({
    super.key,
    required this.bank,
    required this.intro,
    this.keyPrefix = 'deal-bank',
  });

  final BankInstructions bank;

  /// The sentence above the details, e.g. "Transfer TSh 250,000 to this account…".
  final String intro;
  final String keyPrefix;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    Widget row(String key, String label, String value) => ListTile(
      key: ValueKey('$keyPrefix-$key'),
      contentPadding: EdgeInsets.zero,
      title: Text(label, style: theme.textTheme.bodySmall),
      subtitle: Text(value, style: theme.textTheme.titleMedium),
      trailing: IconButton(
        tooltip: t.dealCopied,
        icon: const Icon(Icons.copy_outlined),
        onPressed: () async {
          await Clipboard.setData(ClipboardData(text: value));
          if (context.mounted) {
            ScaffoldMessenger.of(context)
                .showSnackBar(SnackBar(content: Text(t.dealCopied)));
          }
        },
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(intro, style: theme.textTheme.bodyLarge),
        const SizedBox(height: 12),
        row('name', t.dealBankName, bank.bankName),
        row('account-name', t.dealBankAccountName, bank.accountName),
        row('account-number', t.dealBankAccountNumber, bank.accountNumber),
        row('reference', t.dealBankReference, bank.reference),
      ],
    );
  }
}
