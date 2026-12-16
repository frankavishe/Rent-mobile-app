import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import 'locale_provider.dart';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  Future<void> _setLanguage(WidgetRef ref, String code) async {
    await ref.read(localeProvider.notifier).setLanguage(code);
    await ref.read(authProvider.notifier).syncLanguage(code);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final current = ref.watch(localeProvider).languageCode;
    final user = ref.watch(authProvider).value;
    final languages = {'sw': t.languageSwahili, 'en': t.languageEnglish};

    return Scaffold(
      appBar: AppBar(title: Text(t.settingsTitle)),
      body: ListView(
        children: [
          _Header(t.language),
          for (final entry in languages.entries)
            ListTile(
              key: ValueKey('language-${entry.key}'),
              title: Text(entry.value),
              trailing: entry.key == current
                  ? Icon(Icons.check, color: theme.colorScheme.primary)
                  : null,
              selected: entry.key == current,
              onTap: () => _setLanguage(ref, entry.key),
            ),
          const Divider(),
          _Header(t.account),
          // Open to everyone; the hub asks for a login before a service opens.
          ListTile(
            key: const ValueKey('settings-services'),
            leading: const Icon(Icons.miscellaneous_services_outlined),
            title: Text(t.servicesTitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/services'),
          ),
          if (user == null)
            ListTile(
              key: const ValueKey('settings-login'),
              leading: const Icon(Icons.login),
              title: Text(t.logIn),
              onTap: () => context.push<bool>('/login'),
            )
          else ...[
            ListTile(
              leading: const Icon(Icons.person_outline),
              title: Text(t.loggedInAs(user.phone)),
            ),
            ListTile(
              key: const ValueKey('settings-my-viewings'),
              leading: const Icon(Icons.event_outlined),
              title: Text(t.myViewingsTitle),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => context.push('/my-viewings'),
            ),
            ListTile(
              key: const ValueKey('settings-my-home'),
              leading: const Icon(Icons.key_outlined),
              title: Text(t.myHomeTitle),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => context.push('/my-home'),
            ),
            ListTile(
              key: const ValueKey('settings-deposits'),
              leading: const Icon(Icons.payments_outlined),
              title: Text(t.depositsTitle),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => context.push('/deposits'),
            ),
            ListTile(
              key: const ValueKey('settings-my-requests'),
              leading: const Icon(Icons.home_work_outlined),
              title: Text(t.myRequestsTitle),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => context.push('/my-requests'),
            ),
            ListTile(
              key: const ValueKey('settings-logout'),
              leading: const Icon(Icons.logout),
              title: Text(t.logOut),
              onTap: () => ref.read(authProvider.notifier).signOut(),
            ),
          ],
        ],
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
      child: Text(text, style: theme.textTheme.titleSmall?.copyWith(color: theme.colorScheme.primary)),
    );
  }
}
