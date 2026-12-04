import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'features/auth/auth_providers.dart';
import 'features/listings/listings_providers.dart';
import 'features/scout/scout_providers.dart';
import 'features/scout/visit_queue.dart';
import 'features/settings/locale_provider.dart';
import 'l10n/app_localizations.dart';
import 'router.dart';

class DalaliApp extends ConsumerStatefulWidget {
  const DalaliApp({super.key});

  @override
  ConsumerState<DalaliApp> createState() => _DalaliAppState();
}

class _DalaliAppState extends ConsumerState<DalaliApp> with WidgetsBindingObserver {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state != AppLifecycleState.resumed) return;
    // Role changes (scout granted or revoked) apply on resume; queued visits retry (R7, T032).
    ref.read(authProvider.notifier).refreshMe().then((_) {
      if (ref.read(isScoutProvider)) ref.read(visitQueueProvider.notifier).submitPending();
    });
  }

  @override
  Widget build(BuildContext context) {
    // Drops cached assignments and drafts on logout or when the scout role goes away.
    ref.watch(scoutCacheGuardProvider);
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
