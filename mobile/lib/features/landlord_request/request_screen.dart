import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:latlong2/latlong.dart';

import '../../core/api_client.dart';
import '../../core/location_service.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import '../listings/labels.dart';
import '../listings/models.dart';
import 'landlord_request_providers.dart';

/// Sinza Mori: where the map opens when the device location isn't available.
const sinzaCenter = LatLng(-6.7765, 39.2249);

/// The map tiles under the pin picker. Tests override it so no tiles are fetched.
final requestMapTileLayerProvider = Provider<Widget>(
  (ref) => TileLayer(
    urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    userAgentPackageName: 'tz.dalali.dalali',
  ),
);

/// "Nina Chumba / Nyumba": a landlord drops a pin and leaves a phone number (FR-001).
/// Pops with `true` once the request is sent.
class RequestScreen extends ConsumerStatefulWidget {
  const RequestScreen({super.key});

  @override
  ConsumerState<RequestScreen> createState() => _RequestScreenState();
}

class _RequestScreenState extends ConsumerState<RequestScreen> {
  final _formKey = GlobalKey<FormState>();
  final _map = MapController();
  final _phone = TextEditingController();
  final _note = TextEditingController();
  LatLng _center = sinzaCenter;
  bool _mapReady = false;
  bool _locating = false;
  String? _listingType;
  String? _phoneError;

  @override
  void initState() {
    super.initState();
    ref.read(authProvider.future).then((user) {
      if (mounted && _phone.text.isEmpty && user != null) _phone.text = _localPhone(user.phone);
    }, onError: (_) {});
    _locate(silent: true);
  }

  @override
  void dispose() {
    _phone.dispose();
    _note.dispose();
    super.dispose();
  }

  /// +255712345678 → 0712 345 678 (what people type and read).
  static String _localPhone(String e164) {
    if (!e164.startsWith('+255') || e164.length != 13) return e164;
    final n = '0${e164.substring(4)}';
    return '${n.substring(0, 4)} ${n.substring(4, 7)} ${n.substring(7)}';
  }

  Future<void> _locate({bool silent = false}) async {
    setState(() => _locating = true);
    try {
      final fix = await ref.read(locationServiceProvider).currentFix();
      if (!mounted) return;
      _center = LatLng(fix.lat, fix.lng);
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

  Future<void> _submit() async {
    final t = AppLocalizations.of(context);
    setState(() => _phoneError = null);
    if (!_formKey.currentState!.validate()) return;
    try {
      await ref
          .read(submitRequestProvider.notifier)
          .submit(
            lat: _center.latitude,
            lng: _center.longitude,
            contactPhone: _phone.text,
            listingType: _listingType,
            note: _note.text,
          );
    } on ApiException catch (e) {
      if (!mounted) return;
      if (e.code == 'invalid_phone') {
        setState(() => _phoneError = t.invalidPhone);
        return;
      }
      final message = switch (e.code) {
        'request_rate_limited' => t.errorRequestRateLimited,
        'network' => t.offline,
        _ => t.loadError,
      };
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
      return;
    }
    if (!mounted) return;
    await showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        icon: const Icon(Icons.check_circle_outline),
        title: Text(t.requestSentTitle),
        content: Text(t.requestSentBody),
        actions: [FilledButton(onPressed: () => Navigator.of(context).pop(), child: Text(t.ok))],
      ),
    );
    if (mounted) context.pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final sending = ref.watch(submitRequestProvider).isLoading;

    return Scaffold(
      appBar: AppBar(title: Text(t.requestTitle)),
      body: Form(
        key: _formKey,
        // Not a lazy ListView: every field must be built for the form to validate it.
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(t.requestIntro, style: theme.textTheme.bodyMedium),
              const SizedBox(height: 12),
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: SizedBox(
                  height: 280,
                  child: Stack(
                    children: [
                      FlutterMap(
                        key: const ValueKey('request-map'),
                        mapController: _map,
                        options: MapOptions(
                          initialCenter: _center,
                          initialZoom: 16,
                          interactionOptions: const InteractionOptions(
                            flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                          ),
                          onMapReady: () {
                            _mapReady = true;
                            if (_center != sinzaCenter) _map.move(_center, 17);
                          },
                          onPositionChanged: (camera, _) => _center = camera.center,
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
                          key: const ValueKey('request-locate'),
                          heroTag: null,
                          tooltip: t.requestUseMyLocation,
                          onPressed: _locating ? null : _locate,
                          child: _locating
                              ? const SizedBox.square(
                                  dimension: 18,
                                  child: CircularProgressIndicator(strokeWidth: 2),
                                )
                              : const Icon(Icons.my_location),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),
              TextFormField(
                key: const ValueKey('request-phone'),
                controller: _phone,
                keyboardType: TextInputType.phone,
                inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9+ ]'))],
                decoration: InputDecoration(
                  labelText: t.requestContactPhone,
                  hintText: t.phoneHint,
                  prefixIcon: const Icon(Icons.phone_outlined),
                  errorText: _phoneError,
                  border: const OutlineInputBorder(),
                ),
                validator: (v) {
                  final digits = (v ?? '').replaceAll(RegExp(r'\D'), '');
                  return digits.length < 9 ? t.invalidPhone : null;
                },
              ),
              const SizedBox(height: 16),
              Text(t.requestType, style: theme.textTheme.titleSmall),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 4,
                children: [
                  for (final type in listingTypes)
                    ChoiceChip(
                      key: ValueKey('request-type-$type'),
                      label: Text(listingTypeLabel(t, type)),
                      selected: _listingType == type,
                      onSelected: (on) => setState(() => _listingType = on ? type : null),
                    ),
                ],
              ),
              const SizedBox(height: 16),
              TextFormField(
                key: const ValueKey('request-note'),
                controller: _note,
                maxLength: 300,
                maxLines: 3,
                decoration: InputDecoration(
                  labelText: t.requestNote,
                  hintText: t.requestNoteHint,
                  border: const OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 8),
              FilledButton.icon(
                key: const ValueKey('request-submit'),
                onPressed: sending ? null : _submit,
                icon: sending
                    ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.send),
                label: Text(t.requestSubmit),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
