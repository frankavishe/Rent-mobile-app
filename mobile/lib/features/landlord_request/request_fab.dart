import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';

/// The "Nina Chumba / Nyumba" button on the feed. Anonymous users log in first.
class RequestFab extends ConsumerWidget {
  const RequestFab({super.key});

  Future<void> _open(BuildContext context, WidgetRef ref) async {
    // Wait for the stored session to load so a logged-in user isn't sent to login.
    final user = await ref.read(authProvider.future).catchError((_) => null);
    if (!context.mounted) return;
    if (user == null) {
      final loggedIn = await context.push<bool>('/login');
      if (loggedIn != true || !context.mounted) return;
    }
    await context.push<bool>('/landlord-request');
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return FloatingActionButton.extended(
      key: const ValueKey('request-fab'),
      onPressed: () => _open(context, ref),
      icon: const Icon(Icons.add_home_outlined),
      label: Text(AppLocalizations.of(context).requestFab),
    );
  }
}
