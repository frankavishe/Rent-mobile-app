import 'dart:convert';
import 'dart:io';
import 'dart:ui';

import 'package:dalali/features/settings/locale_provider.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> _arb(String code) =>
    jsonDecode(File('lib/l10n/app_$code.arb').readAsStringSync()) as Map<String, dynamic>;

Set<String> _messageKeys(Map<String, dynamic> arb) =>
    arb.keys.where((k) => !k.startsWith('@')).toSet();

final _placeholder = RegExp(r'\{(\w+)[,}]');

void main() {
  test('en and sw ARB files define the same messages', () {
    final en = _messageKeys(_arb('en'));
    final sw = _messageKeys(_arb('sw'));
    expect(sw.difference(en), isEmpty, reason: 'only in sw');
    expect(en.difference(sw), isEmpty, reason: 'missing from sw');
  });

  test('translations keep the same placeholders and are not empty', () {
    final en = _arb('en');
    final sw = _arb('sw');
    for (final key in _messageKeys(en)) {
      final enText = en[key] as String;
      final swText = sw[key] as String;
      expect(swText.trim(), isNotEmpty, reason: key);
      Set<String> names(String s) => _placeholder.allMatches(s).map((m) => m[1]!).toSet();
      expect(names(swText), names(enText), reason: key);
    }
  });

  group('resolveInitialLocale', () {
    test('saved choice wins', () {
      expect(resolveInitialLocale('en', const Locale('sw')), const Locale('en'));
    });

    test('falls back to a supported device language', () {
      expect(resolveInitialLocale(null, const Locale('en', 'US')), const Locale('en'));
      expect(resolveInitialLocale(null, const Locale('sw', 'TZ')), const Locale('sw'));
    });

    test('defaults to Kiswahili otherwise', () {
      expect(resolveInitialLocale(null, const Locale('fr')), const Locale('sw'));
      expect(resolveInitialLocale('de', const Locale('fr')), const Locale('sw'));
    });
  });
}
