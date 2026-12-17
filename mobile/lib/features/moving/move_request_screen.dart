import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:latlong2/latlong.dart';

import '../../core/formatters.dart';
import '../../core/widgets/pin_picker.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';
import 'move_labels.dart';
import 'moving_providers.dart';
import 'moving_repository.dart';

/// Ask for a moving truck (`/services/moves/new`): truck, day, time window, both points on the
/// map, helpers and notes. The destination starts on the tenant's new home when they have one.
class MoveRequestScreen extends ConsumerWidget {
  const MoveRequestScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final defaults = ref.watch(moveDefaultsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.moveRequestTitle)),
      body: defaults.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(moveErrorText(t, error)),
              const SizedBox(height: 12),
              FilledButton(onPressed: () => ref.invalidate(moveDefaultsProvider), child: Text(t.retry)),
            ],
          ),
        ),
        data: (d) => _MoveForm(defaults: d),
      ),
    );
  }
}

class _MoveForm extends ConsumerStatefulWidget {
  const _MoveForm({required this.defaults});

  final MoveDefaults defaults;

  @override
  ConsumerState<_MoveForm> createState() => _MoveFormState();
}

class _MoveFormState extends ConsumerState<_MoveForm> {
  final _pickupNote = TextEditingController();
  final _destinationNote = TextEditingController();
  final _tenantNote = TextEditingController();
  TruckSize? _size;
  DateTime? _date;
  MoveWindow? _window;
  LatLng? _pickup;
  late LatLng? _destination = widget.defaults.destination;
  int _helpers = 0;
  bool _tried = false;
  bool _busy = false;

  @override
  void dispose() {
    _pickupNote.dispose();
    _destinationNote.dispose();
    _tenantNote.dispose();
    super.dispose();
  }

  DateTime get _today {
    final now = toEat(DateTime.now());
    return DateTime(now.year, now.month, now.day);
  }

  Future<void> _pickDate() async {
    final first = _today.add(const Duration(days: 1));
    final picked = await showDatePicker(
      context: context,
      firstDate: first,
      lastDate: _today.add(Duration(days: widget.defaults.maxDaysAhead)),
      initialDate: _date ?? first,
    );
    if (picked != null) setState(() => _date = picked);
  }

  Future<void> _submit() async {
    final t = AppLocalizations.of(context);
    setState(() => _tried = true);
    final size = _size, date = _date, window = _window, pickup = _pickup, destination = _destination;
    if (size == null || date == null || window == null) return;
    if (pickup == null || destination == null) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.errorMovePoint)));
      return;
    }
    setState(() => _busy = true);
    try {
      final move = await ref
          .read(movingRepositoryProvider)
          .create(
            MoveDraft(
              size: size,
              moveDate: date,
              window: window,
              pickup: pickup,
              destination: destination,
              pickupNote: _pickupNote.text.trim(),
              destinationNote: _destinationNote.text.trim(),
              helpers: _helpers,
              tenantNote: _tenantNote.text.trim(),
            ),
          );
      ref.invalidate(movesProvider);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.moveRequestedSnack)));
      context.pushReplacement('/services/moves/${move.id}');
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(moveErrorText(t, e))));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _section(String text) => Padding(
    padding: const EdgeInsets.only(top: 20, bottom: 8),
    child: Text(text, style: Theme.of(context).textTheme.titleSmall),
  );

  Widget _required(String text) => Padding(
    padding: const EdgeInsets.only(top: 4),
    child: Text(text, style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 12)),
  );

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final theme = Theme.of(context);
    final times = {for (final w in widget.defaults.windows) w.window: '${w.start}–${w.end}'};
    return ListView(
      key: const ValueKey('move-form'),
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 32),
      children: [
        _section(t.moveSizeLabel),
        Row(
          children: [
            for (final s in TruckSize.values)
              Expanded(
                child: Card(
                  key: ValueKey('move-size-${s.api}'),
                  clipBehavior: Clip.antiAlias,
                  color: _size == s ? theme.colorScheme.primaryContainer : null,
                  child: InkWell(
                    onTap: () => setState(() => _size = s),
                    child: Padding(
                      padding: const EdgeInsets.all(12),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(
                            s == TruckSize.kirikuu
                                ? Icons.local_shipping_outlined
                                : Icons.fire_truck_outlined,
                          ),
                          const SizedBox(height: 6),
                          Text(truckSizeLabel(t, s), style: theme.textTheme.titleMedium),
                          Text(truckSizeBody(t, s), style: theme.textTheme.bodySmall),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
          ],
        ),
        if (_tried && _size == null) _required(t.moveSizeRequired),
        _section(t.moveDateLabel),
        OutlinedButton.icon(
          key: const ValueKey('move-date'),
          icon: const Icon(Icons.event_outlined),
          label: Text(_date == null ? t.moveDatePick : formatMoveDay(_date!, locale)),
          onPressed: _pickDate,
        ),
        if (_tried && _date == null) _required(t.moveDateRequired),
        _section(t.moveWindowLabel),
        Wrap(
          spacing: 8,
          runSpacing: 4,
          children: [
            for (final w in MoveWindow.values)
              ChoiceChip(
                key: ValueKey('move-window-${w.api}'),
                label: Text('${moveWindowLabel(t, w)} ${times[w] ?? moveWindowTimes(w)}'),
                selected: _window == w,
                onSelected: (_) => setState(() => _window = w),
              ),
          ],
        ),
        if (_tried && _window == null) _required(t.moveWindowRequired),
        _section(t.movePickupLabel),
        PinPicker(
          mapKey: const ValueKey('move-pickup-map'),
          locateKey: const ValueKey('move-pickup-locate'),
          height: 220,
          onChanged: (p) => _pickup = p,
        ),
        const SizedBox(height: 8),
        TextField(
          key: const ValueKey('move-pickup-note'),
          controller: _pickupNote,
          maxLength: 200,
          decoration: InputDecoration(labelText: t.movePickupNote, border: const OutlineInputBorder()),
        ),
        _section(t.moveDestinationLabel),
        if (widget.defaults.destination != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(
              t.moveDestinationPrefilled,
              key: const ValueKey('move-destination-prefilled'),
              style: theme.textTheme.bodySmall,
            ),
          ),
        PinPicker(
          mapKey: const ValueKey('move-destination-map'),
          locateKey: const ValueKey('move-destination-locate'),
          height: 220,
          initial: widget.defaults.destination,
          locateOnStart: false,
          onChanged: (p) => _destination = p,
        ),
        const SizedBox(height: 8),
        TextField(
          key: const ValueKey('move-destination-note'),
          controller: _destinationNote,
          maxLength: 200,
          decoration: InputDecoration(labelText: t.moveDestinationNote, border: const OutlineInputBorder()),
        ),
        _section(t.moveHelpersLabel),
        Row(
          children: [
            IconButton.outlined(
              key: const ValueKey('move-helpers-minus'),
              icon: const Icon(Icons.remove),
              onPressed: _helpers > 0 ? () => setState(() => _helpers--) : null,
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Text(
                '$_helpers',
                key: const ValueKey('move-helpers'),
                style: theme.textTheme.titleLarge,
              ),
            ),
            IconButton.outlined(
              key: const ValueKey('move-helpers-plus'),
              icon: const Icon(Icons.add),
              onPressed: _helpers < widget.defaults.maxHelpers ? () => setState(() => _helpers++) : null,
            ),
          ],
        ),
        const SizedBox(height: 16),
        TextField(
          key: const ValueKey('move-tenant-note'),
          controller: _tenantNote,
          maxLength: 300,
          maxLines: 2,
          decoration: InputDecoration(labelText: t.moveTenantNote, border: const OutlineInputBorder()),
        ),
        const SizedBox(height: 8),
        FilledButton(
          key: const ValueKey('move-submit'),
          style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
          onPressed: _busy ? null : _submit,
          child: Text(t.moveSubmit),
        ),
      ],
    );
  }
}
