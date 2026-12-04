import '../../l10n/app_localizations.dart';
import 'models.dart';

/// Guesses the wallet from a Tanzanian mobile number's prefix (research R11).
///
/// Accepts `0754…`, `255754…` and `+255754…`. Returns null when the prefix is unknown.
WalletProvider? guessWallet(String phone) {
  var digits = phone.replaceAll(RegExp(r'\D'), '');
  if (digits.startsWith('255')) digits = digits.substring(3);
  if (digits.startsWith('0')) digits = digits.substring(1);
  if (digits.length < 2) return null;
  return switch (digits.substring(0, 2)) {
    '74' || '75' || '76' => WalletProvider.mpesa,
    '68' || '69' || '78' => WalletProvider.airtel,
    '65' || '67' || '71' || '77' => WalletProvider.mixx,
    _ => null,
  };
}

/// True for a plausible Tanzanian mobile number (9 digits after the country code or 0).
bool isTzMobile(String phone) {
  var digits = phone.replaceAll(RegExp(r'\D'), '');
  if (digits.startsWith('255')) digits = digits.substring(3);
  if (digits.startsWith('0')) digits = digits.substring(1);
  return digits.length == 9 && (digits.startsWith('6') || digits.startsWith('7'));
}

String walletLabel(AppLocalizations t, WalletProvider wallet) => switch (wallet) {
  WalletProvider.mpesa => t.walletMpesa,
  WalletProvider.airtel => t.walletAirtel,
  WalletProvider.mixx => t.walletMixx,
};
