import 'package:flutter/material.dart';

import '../../l10n/app_localizations.dart';
import '../deals/deal_pay_sheet.dart';

/// The rent pay sheet: wallet chips guessed from the phone, a phone check, or bank transfer.
/// It reuses the deal pay sheet with the rent title; bank details appear after the pay call.
Future<DealPayChoice?> showRentPaySheet(
  BuildContext context, {
  required int amountTsh,
  required String phone,
}) => showDealPaySheet(
  context,
  totalTsh: amountTsh,
  phone: phone,
  title: AppLocalizations.of(context).rentPayTitle,
);
