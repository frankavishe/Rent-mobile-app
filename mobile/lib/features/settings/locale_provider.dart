import 'dart:ui';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/preferences.dart';

const supportedLanguageCodes = ['sw', 'en'];
const _prefsKey = 'locale';

/// Rule (spec US5): use the device language when it is sw or en, otherwise sw.
Locale resolveInitialLocale(String? saved, Locale device) {
  if (saved != null && supportedLanguageCodes.contains(saved)) return Locale(saved);
  if (supportedLanguageCodes.contains(device.languageCode)) {
    return Locale(device.languageCode);
  }
  return const Locale('sw');
}

class LocaleNotifier extends Notifier<Locale> {
  @override
  Locale build() {
    final prefs = ref.watch(sharedPreferencesProvider);
    return resolveInitialLocale(
      prefs.getString(_prefsKey),
      PlatformDispatcher.instance.locale,
    );
  }

  Future<void> setLanguage(String code) async {
    if (!supportedLanguageCodes.contains(code)) return;
    state = Locale(code);
    await ref.read(sharedPreferencesProvider).setString(_prefsKey, code);
  }
}

final localeProvider = NotifierProvider<LocaleNotifier, Locale>(LocaleNotifier.new);
