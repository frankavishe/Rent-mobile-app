import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:latlong2/latlong.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'labels.dart';
import 'models.dart';
import 'viewings_providers.dart';

/// Map tiles for the exact-pin map; tests override it with an empty box.
final viewingMapTileLayerProvider = Provider<Widget>(
  (ref) => TileLayer(
    urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    userAgentPackageName: 'tz.dalali.dalali',
  ),
);

/// An action shown under the viewing's details; deals plug "Take this room" in here
/// (main.dart), so viewings never imports deals.
final viewingDetailActionProvider = Provider<Widget? Function(MyViewing)?>(
  (ref) => null,
);

class ViewingDetailScreen extends ConsumerWidget {
  const ViewingDetailScreen({super.key, required this.viewingId});

  final int viewingId;

  Future<void> _cancel(
    BuildContext context,
    WidgetRef ref,
    MyViewing viewing,
  ) async {
    final t = AppLocalizations.of(context);
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(t.viewingCancelConfirm),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: Text(t.viewingKeep),
          ),
          FilledButton(
            key: const ValueKey('viewing-cancel-confirm'),
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(t.viewingCancel),
          ),
        ],
      ),
    );
    if (confirmed != true || !context.mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(myViewingsProvider.notifier).cancel(viewing);
      messenger.showSnackBar(SnackBar(content: Text(t.viewingCancelled)));
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(viewingErrorText(t, e))));
      ref.invalidate(viewingDetailProvider(viewing.id));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final viewing = ref.watch(viewingDetailProvider(viewingId));
    return Scaffold(
      appBar: AppBar(title: Text(t.myViewingsTitle)),
      body: viewing.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Padding(
            padding: const EdgeInsets.all(32),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(viewingErrorText(t, error), textAlign: TextAlign.center),
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: () =>
                      ref.invalidate(viewingDetailProvider(viewingId)),
                  child: Text(t.retry),
                ),
              ],
            ),
          ),
        ),
        data: (v) =>
            _Body(viewing: v, onCancel: () => _cancel(context, ref, v)),
      ),
    );
  }
}

class _Body extends ConsumerWidget {
  const _Body({required this.viewing, required this.onCancel});

  final MyViewing viewing;
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final listing = viewing.listing;
    final muted = theme.textTheme.bodyMedium?.copyWith(
      color: theme.colorScheme.onSurfaceVariant,
    );
    final confirmed = viewing.status == ViewingStatus.confirmed;
    final awaiting = viewing.status == ViewingStatus.awaitingPayment;
    final upcoming =
        (confirmed || awaiting) && viewing.startsAt.isAfter(DateTime.now());
    final deposit = viewing.deposit;
    final action = ref.watch(viewingDetailActionProvider)?.call(viewing);
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                formatViewingWhen(viewing.startsAt, locale),
                style: theme.textTheme.titleLarge,
              ),
            ),
            ViewingStatusChip(status: viewing.status),
          ],
        ),
        const SizedBox(height: 8),
        Text(listing.title, style: theme.textTheme.titleMedium),
        if (listing.neighborhood.isNotEmpty)
          Text(listing.neighborhood, style: muted),
        if (listing.landmark.isNotEmpty) Text(listing.landmark, style: muted),
        if (deposit != null) ...[
          const SizedBox(height: 12),
          Align(
            alignment: Alignment.centerLeft,
            child: DepositStatusChip(status: deposit.status),
          ),
          if (deposit.status == DepositStatus.held) ...[
            Text(
              t.depositHeldAmount(formatTsh(deposit.amountTsh)),
              key: const ValueKey('deposit-held-amount'),
            ),
            if (upcoming)
              Text(
                viewing.canCancel ? t.depositRuleCancel : t.depositRuleAttend,
                key: const ValueKey('deposit-rule'),
                style: muted,
              ),
          ],
          if (awaiting)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: FilledButton.tonal(
                key: const ValueKey('viewing-continue-payment'),
                onPressed: () => context.push('/viewing/${viewing.id}/pay'),
                child: Text(t.paymentWaitTitle),
              ),
            ),
        ],
        if (action != null) ...[const SizedBox(height: 16), action],
        const SizedBox(height: 16),
        if (viewing.locationRevealed &&
            viewing.exactLat != null &&
            viewing.exactLng != null) ...[
          Text(t.viewingExactLocation, style: theme.textTheme.titleSmall),
          const SizedBox(height: 8),
          ClipRRect(
            borderRadius: BorderRadius.circular(12),
            child: SizedBox(
              key: const ValueKey('viewing-exact-map'),
              height: 220,
              child: FlutterMap(
                options: MapOptions(
                  initialCenter: LatLng(viewing.exactLat!, viewing.exactLng!),
                  initialZoom: 17,
                ),
                children: [
                  ref.watch(viewingMapTileLayerProvider),
                  MarkerLayer(
                    markers: [
                      Marker(
                        point: LatLng(viewing.exactLat!, viewing.exactLng!),
                        width: 40,
                        height: 40,
                        alignment: Alignment.topCenter,
                        child: Icon(
                          Icons.location_pin,
                          size: 40,
                          color: theme.colorScheme.error,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ] else if (upcoming && confirmed)
          Text(
            t.viewingLocationLater,
            key: const ValueKey('viewing-location-later'),
            style: muted,
          ),
        const SizedBox(height: 16),
        OutlinedButton.icon(
          onPressed: () => context.push('/listing/${listing.id}'),
          icon: const Icon(Icons.home_outlined),
          label: Text(t.viewingOpenListing),
        ),
        if (upcoming) ...[
          const SizedBox(height: 8),
          if (viewing.canCancel)
            TextButton.icon(
              key: const ValueKey('viewing-cancel'),
              style: TextButton.styleFrom(
                foregroundColor: theme.colorScheme.error,
              ),
              onPressed: onCancel,
              icon: const Icon(Icons.event_busy_outlined),
              label: Text(t.viewingCancel),
            )
          else
            Text(
              t.viewingLateChange,
              key: const ValueKey('viewing-late-change'),
              style: muted,
            ),
        ],
      ],
    );
  }
}
