import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'features/auth/auth_providers.dart';
import 'features/listings/listings_providers.dart';
import 'features/settings/locale_provider.dart';
import 'l10n/app_localizations.dart';
import 'router.dart';

class DalaliApp extends ConsumerWidget {
  const DalaliApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Login/logout changes `is_favourite` on every card: refetch listings then.
    ref.listen(authProvider, (previous, next) {
      if (previous == null || !previous.hasValue || next.isLoading) return;
      if (previous.value?.id != next.value?.id) {
        ref.invalidate(feedProvider);
        ref.invalidate(listingDetailProvider);
      }
    });
    final router = ref.watch(routerProvider);
    final locale = ref.watch(localeProvider);
    return MaterialApp.router(
      onGenerateTitle: (context) => AppLocalizations.of(context).appTitle,
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF0B7A55)),
        useMaterial3: true,
      ),
      locale: locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      routerConfig: router,
    );
  }
}
