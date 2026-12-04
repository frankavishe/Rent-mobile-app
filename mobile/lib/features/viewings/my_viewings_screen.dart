import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import 'labels.dart';
import 'models.dart';
import 'viewings_providers.dart';

class MyViewingsScreen extends ConsumerWidget {
  const MyViewingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final viewings = ref.watch(myViewingsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.myViewingsTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(myViewingsProvider.future),
        child: viewings.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (error, _) => _Message(
            icon: Icons.wifi_off,
            text: error is ApiException && error.isNetwork
                ? t.offline
                : t.loadError,
            action: FilledButton(
              onPressed: () => ref.invalidate(myViewingsProvider),
              child: Text(t.retry),
            ),
          ),
          data: (state) => state.isEmpty
              ? _Message(icon: Icons.event_outlined, text: t.myViewingsEmpty)
              : NotificationListener<ScrollNotification>(
                  onNotification: (n) {
                    if (n.metrics.extentAfter < 400) {
                      ref.read(myViewingsProvider.notifier).loadMorePast();
                    }
                    return false;
                  },
                  child: ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.symmetric(vertical: 8),
                    children: [
                      if (state.upcoming.isNotEmpty) ...[
                        _Header(t.myViewingsUpcoming),
                        for (final v in state.upcoming) ViewingTile(viewing: v),
                      ],
                      if (state.past.isNotEmpty) ...[
                        _Header(t.myViewingsPast),
                        for (final v in state.past) ViewingTile(viewing: v),
                      ],
                      if (state.pastHasNext)
                        const Padding(
                          padding: EdgeInsets.all(16),
                          child: Center(child: CircularProgressIndicator()),
                        ),
                    ],
                  ),
                ),
        ),
      ),
    );
  }
}

class ViewingTile extends StatelessWidget {
  const ViewingTile({super.key, required this.viewing});

  final MyViewing viewing;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final place = [
      viewing.listing.neighborhood,
      viewing.listing.landmark,
    ].where((s) => s.isNotEmpty).join(' · ');
    return Card(
      key: ValueKey('my-viewing-${viewing.id}'),
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      child: InkWell(
        onTap: () => context.push('/viewing/${viewing.id}'),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      formatViewingWhen(viewing.startsAt, locale),
                      style: theme.textTheme.titleMedium,
                    ),
                  ),
                  ViewingStatusChip(status: viewing.status),
                ],
              ),
              Text(viewing.listing.title),
              if (place.isNotEmpty)
                Text(
                  place,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              if (viewing.deposit != null)
                Padding(
                  padding: const EdgeInsets.only(top: 4),
                  child: DepositStatusChip(status: viewing.deposit!.status),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
    child: Text(text, style: Theme.of(context).textTheme.titleSmall),
  );
}

class _Message extends StatelessWidget {
  const _Message({required this.icon, required this.text, this.action});

  final IconData icon;
  final String text;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      children: [
        const SizedBox(height: 120),
        Icon(icon, size: 56, color: Theme.of(context).colorScheme.outline),
        const SizedBox(height: 12),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Text(
            text,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleMedium,
          ),
        ),
        if (action != null) ...[
          const SizedBox(height: 12),
          Center(child: action!),
        ],
      ],
    );
  }
}
