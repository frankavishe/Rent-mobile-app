import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../l10n/app_localizations.dart';
import '../listings/labels.dart';
import '../listings/models.dart';
import 'models.dart';
import 'scout_providers.dart';
import 'visit_queue.dart';

const _amenities = [
  'tiles', 'gypsum', 'fence', 'parking', 'private_toilet', 'kitchen', 'wardrobe', 'ac', 'ceiling_fan',
  'security_guard',
];
const _luku = ['own', 'shared', 'none'];
const _water = ['piped_inside', 'shared_tap', 'none', 'other'];
const _types = ['single_room', 'master', 'self_contained', 'house'];

String waterSourceLabel(AppLocalizations t, String code) => switch (code) {
  'piped_inside' => t.waterPipedInside,
  'shared_tap' => t.waterSharedTap,
  'none' => t.waterNone,
  _ => t.waterOther,
};

/// The visit checklist (FR-015). Works offline; "Submit" queues the draft and tries to upload.
class ChecklistScreen extends ConsumerStatefulWidget {
  const ChecklistScreen({super.key, required this.assignmentId});

  final int assignmentId;

  @override
  ConsumerState<ChecklistScreen> createState() => _ChecklistScreenState();
}

class _ChecklistScreenState extends ConsumerState<ChecklistScreen> {
  final _formKey = GlobalKey<FormState>();
  final _title = TextEditingController();
  final _description = TextEditingController();
  final _landlord = TextEditingController();
  final _rent = TextEditingController();
  final _landmark = TextEditingController();
  VisitDraft? _draft;
  bool _neighborhoodGuessed = false;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    await ref.read(visitQueueProvider.future);
    if (!mounted) return;
    final draft = draftFor(ref, widget.assignmentId);
    Assignment? assignment;
    try {
      assignment = (await ref.read(assignmentsProvider.future)).byId(widget.assignmentId);
    } catch (_) {
      assignment = null;
    }
    if (!mounted) return;
    if (draft.listingType.isEmpty && assignment != null) draft.listingType = assignment.listingType;
    _title.text = draft.title;
    _description.text = draft.description;
    _landlord.text = draft.landlordName;
    _rent.text = draft.rentTsh?.toString() ?? '';
    _landmark.text = draft.landmark;
    setState(() => _draft = draft);
  }

  @override
  void dispose() {
    for (final c in [_title, _description, _landlord, _rent, _landmark]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _submit() async {
    final t = AppLocalizations.of(context);
    final draft = _draft!;
    if (!_formKey.currentState!.validate()) return;
    if (draft.videos.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.scoutNeedVideo)));
      return;
    }
    // FR-020 on the phone too: no upload without SMS consent or a slip photo.
    final assignment = ref.read(assignmentsProvider).value?.byId(widget.assignmentId);
    if (assignment?.consent == null && draft.consentSlipPath == null) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.errorConsentRequired)));
      return;
    }
    draft
      ..title = _title.text.trim()
      ..description = _description.text.trim()
      ..landlordName = _landlord.text.trim()
      ..rentTsh = int.parse(_rent.text.trim())
      ..landmark = _landmark.text.trim()
      ..state = DraftState.waiting
      ..lastError = null;
    final queue = ref.read(visitQueueProvider.notifier);
    await queue.save(draft.copy());
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.scoutQueued)));
    context.pop();
    // Upload in the background; the result shows as a notice and on the assignment.
    queue.submitPending();
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final draft = _draft;
    final neighborhoodsAsync = ref.watch(scoutNeighborhoodsProvider);
    // Wait for the list too: the dropdown only reads its initial value once.
    if (draft == null || neighborhoodsAsync.isLoading) {
      return Scaffold(
        appBar: AppBar(title: Text(t.scoutChecklistTitle)),
        body: const Center(child: CircularProgressIndicator()),
      );
    }
    final neighborhoods = neighborhoodsAsync.value ?? const <NeighborhoodRef>[];
    if (!_neighborhoodGuessed) {
      _neighborhoodGuessed = true;
      final area = ref.read(assignmentsProvider).value?.byId(widget.assignmentId)?.area;
      if (draft.neighborhood.isEmpty && area != null) {
        for (final n in neighborhoods) {
          if (n.name == area) draft.neighborhood = n.slug;
        }
      }
    }
    final theme = Theme.of(context);
    String? required(String? v) => (v ?? '').trim().isEmpty ? t.scoutRequired : null;

    Widget section(String label) => Padding(
      padding: const EdgeInsets.only(top: 16, bottom: 8),
      child: Text(label, style: theme.textTheme.titleSmall),
    );

    return Scaffold(
      appBar: AppBar(title: Text(t.scoutChecklistTitle)),
      body: Form(
        key: _formKey,
        // Not a lazy ListView: every field must be built for the form to validate it.
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
                key: const ValueKey('checklist-title'),
                controller: _title,
                maxLength: 120,
                decoration: InputDecoration(labelText: t.scoutFieldTitle, border: const OutlineInputBorder()),
                validator: required,
              ),
              const SizedBox(height: 8),
              TextFormField(
                key: const ValueKey('checklist-description'),
                controller: _description,
                maxLines: 3,
                decoration: InputDecoration(labelText: t.scoutFieldDescription, border: const OutlineInputBorder()),
              ),
              const SizedBox(height: 16),
              TextFormField(
                key: const ValueKey('checklist-landlord'),
                controller: _landlord,
                maxLength: 120,
                decoration: InputDecoration(labelText: t.scoutFieldLandlordName, border: const OutlineInputBorder()),
                validator: required,
              ),
              section(t.scoutFieldType),
              FormField<String>(
                initialValue: draft.listingType,
                validator: (_) => draft.listingType.isEmpty ? t.scoutRequired : null,
                builder: (field) => Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: 8,
                      children: [
                        for (final type in _types)
                          ChoiceChip(
                            key: ValueKey('checklist-type-$type'),
                            label: Text(listingTypeLabel(t, type)),
                            selected: draft.listingType == type,
                            onSelected: (_) => setState(() {
                              draft.listingType = type;
                              field.didChange(type);
                            }),
                          ),
                      ],
                    ),
                    if (field.hasError)
                      Text(field.errorText!, style: TextStyle(color: theme.colorScheme.error, fontSize: 12)),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              DropdownButtonFormField<String>(
                key: const ValueKey('checklist-neighborhood'),
                initialValue: neighborhoods.any((n) => n.slug == draft.neighborhood) ? draft.neighborhood : null,
                isExpanded: true,
                decoration: InputDecoration(labelText: t.scoutFieldNeighborhood, border: const OutlineInputBorder()),
                items: [for (final n in neighborhoods) DropdownMenuItem(value: n.slug, child: Text(n.name))],
                onChanged: (v) => setState(() => draft.neighborhood = v ?? ''),
                validator: (v) => v == null || v.isEmpty ? t.scoutRequired : null,
              ),
              const SizedBox(height: 16),
              TextFormField(
                key: const ValueKey('checklist-rent'),
                controller: _rent,
                keyboardType: TextInputType.number,
                inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                decoration: InputDecoration(labelText: t.scoutFieldRent, border: const OutlineInputBorder()),
                validator: (v) {
                  final rent = int.tryParse((v ?? '').trim());
                  return rent == null || rent < 10000 || rent > 10000000 ? t.scoutRentRange : null;
                },
              ),
              const SizedBox(height: 16),
              DropdownButtonFormField<int>(
                key: const ValueKey('checklist-advance'),
                initialValue: draft.advanceMonths,
                decoration: InputDecoration(labelText: t.scoutFieldAdvance, border: const OutlineInputBorder()),
                items: [for (var m = 1; m <= 12; m++) DropdownMenuItem(value: m, child: Text('$m'))],
                onChanged: (v) => setState(() => draft.advanceMonths = v ?? 6),
              ),
              section(t.scoutFieldLuku),
              Wrap(
                spacing: 8,
                children: [
                  for (final code in _luku)
                    ChoiceChip(
                      key: ValueKey('checklist-luku-$code'),
                      label: Text(lukuLabel(t, code)),
                      selected: draft.lukuMeter == code,
                      onSelected: (_) => setState(() => draft.lukuMeter = code),
                    ),
                ],
              ),
              section(t.scoutFieldWater),
              Wrap(
                spacing: 8,
                children: [
                  for (final code in _water)
                    ChoiceChip(
                      key: ValueKey('checklist-water-$code'),
                      label: Text(waterSourceLabel(t, code)),
                      selected: draft.waterSource == code,
                      onSelected: (_) => setState(() => draft.waterSource = code),
                    ),
                ],
              ),
              SwitchListTile(
                key: const ValueKey('checklist-tank'),
                contentPadding: EdgeInsets.zero,
                title: Text(t.waterTank),
                value: draft.waterTank,
                onChanged: (v) => setState(() => draft.waterTank = v),
              ),
              section(t.amenities),
              Wrap(
                spacing: 8,
                runSpacing: 4,
                children: [
                  for (final code in _amenities)
                    FilterChip(
                      label: Text(amenityLabel(t, code)),
                      selected: draft.amenities.contains(code),
                      onSelected: (on) => setState(() {
                        on ? draft.amenities.add(code) : draft.amenities.remove(code);
                      }),
                    ),
                ],
              ),
              const SizedBox(height: 16),
              TextFormField(
                key: const ValueKey('checklist-landmark'),
                controller: _landmark,
                maxLength: 160,
                decoration: InputDecoration(labelText: t.scoutFieldLandmark, border: const OutlineInputBorder()),
              ),
              const SizedBox(height: 8),
              FilledButton.icon(
                key: const ValueKey('checklist-submit'),
                onPressed: _submit,
                icon: const Icon(Icons.cloud_upload_outlined),
                label: Text(t.scoutSubmitVisit),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
