import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../../l10n/app_localizations.dart';
import '../location_service.dart';

/// Sinza Mori: where the map opens when the device location isn't available.
const sinzaCenter = LatLng(-6.7765, 39.2249);

/// The map tiles under every pin picker and map. Tests override it so no tiles are fetched.
final requestMapTileLayerProvider = Provider<Widget>(
  (ref) => TileLayer(
    urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    userAgentPackageName: 'tz.dalali.dalali',
  ),
);

/// A map with a fixed pin in the middle: the user pans the map under the pin, and [onChanged]
/// gets the point under the pin's tip. Used by the landlord request (Phase 2) and moving
/// requests (Phase 7).
class PinPicker extends ConsumerStatefulWidget {
  const PinPicker({
    super.key,
    required this.onChanged,
    this.initial,
    this.locateOnStart = true,
    this.height = 280,
    this.mapKey = const ValueKey('request-map'),
    this.locateKey = const ValueKey('request-locate'),
  });

  /// Where the pin starts. Without it the map opens on the device location (when
  /// [locateOnStart]) or on Sinza.
  final LatLng? initial;
  final ValueChanged<LatLng> onChanged;
  final bool locateOnStart;
  final double height;
  final Key mapKey;
  final Key locateKey;

  @override
  ConsumerState<PinPicker> createState() => _PinPickerState();
}

class _PinPickerState extends ConsumerState<PinPicker> {
  final _map = MapController();
  late LatLng _center = widget.initial ?? sinzaCenter;
  bool _mapReady = false;
  bool _locating = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) widget.onChanged(_center);
    });
    if (widget.initial == null && widget.locateOnStart) _locate(silent: true);
  }

  Future<void> _locate({bool silent = false}) async {
    setState(() => _locating = true);
    try {
      final fix = await ref.read(locationServiceProvider).currentFix();
      if (!mounted) return;
      _center = LatLng(fix.lat, fix.lng);
      widget.onChanged(_center);
      if (_mapReady) _map.move(_center, 17);
    } on LocationUnavailable {
      if (!mounted || silent) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(AppLocalizations.of(context).requestLocationUnavailable)));
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: SizedBox(
        height: widget.height,
        child: Stack(
          children: [
            FlutterMap(
              key: widget.mapKey,
              mapController: _map,
              options: MapOptions(
                initialCenter: _center,
                initialZoom: 16,
                interactionOptions: const InteractionOptions(flags: InteractiveFlag.all & ~InteractiveFlag.rotate),
                onMapReady: () {
                  _mapReady = true;
                  if (_center != sinzaCenter) _map.move(_center, 17);
                },
                onPositionChanged: (camera, _) {
                  _center = camera.center;
                  widget.onChanged(_center);
                },
              ),
              children: [ref.watch(requestMapTileLayerProvider)],
            ),
            // Fixed pin: its tip marks the map centre.
            IgnorePointer(
              child: Center(
                child: Padding(
                  padding: const EdgeInsets.only(bottom: 40),
                  child: Icon(Icons.location_pin, size: 44, color: theme.colorScheme.error),
                ),
              ),
            ),
            Positioned(
              right: 8,
              bottom: 8,
              child: FloatingActionButton.small(
                key: widget.locateKey,
                heroTag: null,
                tooltip: t.requestUseMyLocation,
                onPressed: _locating ? null : _locate,
                child: _locating
                    ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.my_location),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
