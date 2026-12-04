import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'labels.dart';
import 'listings_providers.dart';
import 'models.dart';
import 'video_player_widget.dart';

/// Optional favourite action shown in the app bar (provided by favourites feature).
final detailFavouriteActionProvider =
    Provider<Widget Function(ListingCard listing)?>((ref) => null);

/// Optional bar under the details, e.g. "Book a viewing" (provided by the viewings feature).
final detailBottomActionProvider =
    Provider<Widget Function(ListingDetail listing)?>((ref) => null);

class ListingDetailScreen extends ConsumerWidget {
  const ListingDetailScreen({super.key, required this.listingId, this.showMap = true});

  final int listingId;
  final bool showMap;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final detail = ref.watch(listingDetailProvider(listingId));
    final favouriteAction = ref.watch(detailFavouriteActionProvider);
    final bottomAction = ref.watch(detailBottomActionProvider);
    return Scaffold(
      appBar: AppBar(
        actions: [
          if (detail.hasValue && favouriteAction != null) favouriteAction(detail.requireValue.card),
        ],
      ),
      bottomNavigationBar:
          detail.hasValue && bottomAction != null ? bottomAction(detail.requireValue) : null,
      body: detail.when(
        data: (d) => _DetailBody(detail: d, showMap: showMap),
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) {
          final notFound = error is ApiException && error.isNotFound;
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(32),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(notFound ? Icons.home_work_outlined : Icons.wifi_off, size: 56),
                  const SizedBox(height: 12),
                  Text(
                    notFound
                        ? t.noLongerAvailable
                        : (error is ApiException && error.isNetwork ? t.offline : t.loadError),
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  if (!notFound) ...[
                    const SizedBox(height: 12),
                    FilledButton(
                      onPressed: () => ref.invalidate(listingDetailProvider(listingId)),
                      child: Text(t.retry),
                    ),
                  ],
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

class _DetailBody extends StatelessWidget {
  const _DetailBody({required this.detail, required this.showMap});

  final ListingDetail detail;
  final bool showMap;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final card = detail.card;
    final locale = Localizations.localeOf(context).toLanguageTag();
    return ListView(
      padding: const EdgeInsets.only(bottom: 24),
      children: [
        if (detail.media.isNotEmpty) _MediaGallery(media: detail.media),
        Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                t.perMonth(formatTsh(card.rentTsh)),
                style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 4),
              Text(
                '${listingTypeLabel(t, card.listingType)} · ${t.advanceMonths(card.advanceMonths)}',
                style: theme.textTheme.bodyLarge,
              ),
              const SizedBox(height: 8),
              Row(children: [
                Icon(Icons.place_outlined, size: 18, color: theme.colorScheme.primary),
                const SizedBox(width: 4),
                Expanded(child: Text(card.locationTag)),
              ]),
              if (card.verifiedAt != null) ...[
                const SizedBox(height: 8),
                Row(children: [
                  Icon(Icons.verified, size: 18, color: theme.colorScheme.primary),
                  const SizedBox(width: 4),
                  Text(t.verifiedOn(formatDate(card.verifiedAt!, locale))),
                ]),
              ],
              if (detail.description.isNotEmpty) ...[
                const SizedBox(height: 16),
                Text(detail.description),
              ],
              if (detail.amenities.isNotEmpty) ...[
                const SizedBox(height: 20),
                Text(t.amenities, style: theme.textTheme.titleMedium),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  children: [for (final a in detail.amenities) Chip(label: Text(amenityLabel(t, a)))],
                ),
              ],
              const SizedBox(height: 20),
              Text(t.utilities, style: theme.textTheme.titleMedium),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.bolt),
                title: Text(lukuLabel(t, detail.lukuMeter)),
              ),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.water_drop_outlined),
                title: Text(detail.dawasaWater ? t.dawasaYes : t.dawasaNo),
              ),
              if (detail.waterTank)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.propane_tank_outlined),
                  title: Text(t.waterTank),
                ),
              const SizedBox(height: 12),
              Text(t.approxArea, style: theme.textTheme.titleMedium),
              const SizedBox(height: 4),
              Text(t.approxAreaNote, style: theme.textTheme.bodySmall),
              const SizedBox(height: 8),
              if (showMap) _ApproxAreaMap(lat: detail.approxLat, lng: detail.approxLng),
            ],
          ),
        ),
      ],
    );
  }
}

class _MediaGallery extends StatefulWidget {
  const _MediaGallery({required this.media});

  final List<Media> media;

  @override
  State<_MediaGallery> createState() => _MediaGalleryState();
}

class _MediaGalleryState extends State<_MediaGallery> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    return AspectRatio(
      aspectRatio: 16 / 10,
      child: Stack(
        children: [
          PageView.builder(
            key: const ValueKey('media-gallery'),
            itemCount: widget.media.length,
            onPageChanged: (i) => setState(() => _index = i),
            itemBuilder: (context, i) {
              final m = widget.media[i];
              return m.kind == MediaKind.video
                  ? WalkthroughVideo(url: m.url, posterUrl: m.thumbnailUrl)
                  : CachedNetworkImage(
                      imageUrl: m.url,
                      fit: BoxFit.cover,
                      placeholder: (_, _) => m.thumbnailUrl == null
                          ? const ColoredBox(color: Colors.black12)
                          : CachedNetworkImage(imageUrl: m.thumbnailUrl!, fit: BoxFit.cover),
                      errorWidget: (_, _, _) => const ColoredBox(color: Colors.black12),
                    );
            },
          ),
          Positioned(
            right: 8,
            bottom: 8,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
              decoration: BoxDecoration(color: Colors.black54, borderRadius: BorderRadius.circular(12)),
              child: Text('${_index + 1}/${widget.media.length}', style: const TextStyle(color: Colors.white)),
            ),
          ),
        ],
      ),
    );
  }
}

class _ApproxAreaMap extends StatelessWidget {
  const _ApproxAreaMap({required this.lat, required this.lng});

  final double lat;
  final double lng;

  @override
  Widget build(BuildContext context) {
    final center = LatLng(lat, lng);
    final color = Theme.of(context).colorScheme.primary;
    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: SizedBox(
        height: 200,
        child: FlutterMap(
          options: MapOptions(
            initialCenter: center,
            initialZoom: 15,
            interactionOptions: const InteractionOptions(flags: InteractiveFlag.none),
          ),
          children: [
            TileLayer(
              urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
              userAgentPackageName: 'tz.dalali.dalali',
            ),
            CircleLayer(circles: [
              CircleMarker(
                point: center,
                radius: 300,
                useRadiusInMeter: true,
                color: color.withValues(alpha: 0.2),
                borderColor: color,
                borderStrokeWidth: 2,
              ),
            ]),
          ],
        ),
      ),
    );
  }
}
