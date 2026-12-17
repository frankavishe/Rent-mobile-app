import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';

/// The add-on services hub (`/services`), reached from Settings and My home.
class ServicesScreen extends ConsumerWidget {
  const ServicesScreen({super.key});

  /// Every service needs an account: log in first, then go on only if the login succeeded.
  Future<void> _open(BuildContext context, WidgetRef ref, String location) async {
    if (ref.read(authProvider).value == null) {
      final ok = await context.push<bool>('/login');
      if (ok != true || !context.mounted) return;
    }
    await context.push(location);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(t.servicesTitle)),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            key: const ValueKey('services-bills'),
            clipBehavior: Clip.antiAlias,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                ListTile(
                  key: const ValueKey('services-bills-open'),
                  contentPadding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                  leading: CircleAvatar(
                    backgroundColor: theme.colorScheme.primaryContainer,
                    foregroundColor: theme.colorScheme.onPrimaryContainer,
                    child: const Icon(Icons.bolt_outlined),
                  ),
                  title: Text(t.servicesBillPayTitle, style: theme.textTheme.titleMedium),
                  subtitle: Text(t.servicesBillPayBody),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => _open(context, ref, '/services/bills'),
                ),
                Align(
                  alignment: AlignmentDirectional.centerEnd,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(8, 0, 8, 4),
                    child: TextButton.icon(
                      key: const ValueKey('services-bill-history'),
                      icon: const Icon(Icons.receipt_long_outlined),
                      label: Text(t.servicesBillHistory),
                      onPressed: () => _open(context, ref, '/services/bills/history'),
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Card(
            key: const ValueKey('services-moving'),
            clipBehavior: Clip.antiAlias,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                ListTile(
                  key: const ValueKey('services-moving-open'),
                  contentPadding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                  leading: CircleAvatar(
                    backgroundColor: theme.colorScheme.secondaryContainer,
                    foregroundColor: theme.colorScheme.onSecondaryContainer,
                    child: const Icon(Icons.local_shipping_outlined),
                  ),
                  title: Text(t.servicesMovingTitle, style: theme.textTheme.titleMedium),
                  subtitle: Text(t.servicesMovingBody),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => _open(context, ref, '/services/moves/new'),
                ),
                Align(
                  alignment: AlignmentDirectional.centerEnd,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(8, 0, 8, 4),
                    child: TextButton.icon(
                      key: const ValueKey('services-my-moves'),
                      icon: const Icon(Icons.list_alt_outlined),
                      label: Text(t.servicesMyMoves),
                      onPressed: () => _open(context, ref, '/services/moves'),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
