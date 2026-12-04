import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../l10n/app_localizations.dart';
import 'labels.dart';
import 'listings_providers.dart';
import 'models.dart';

Future<void> showFilterSheet(BuildContext context) => showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const FilterSheet(),
    );

class FilterSheet extends ConsumerStatefulWidget {
  const FilterSheet({super.key});

  @override
  ConsumerState<FilterSheet> createState() => _FilterSheetState();
}

class _FilterSheetState extends ConsumerState<FilterSheet> {
  late Set<String> _neighborhoods;
  late Set<String> _types;
  late final TextEditingController _min;
  late final TextEditingController _max;

  @override
  void initState() {
    super.initState();
    final f = ref.read(listingFilterProvider);
    _neighborhoods = {...f.neighborhoods};
    _types = {...f.types};
    _min = TextEditingController(text: f.minRent?.toString() ?? '');
    _max = TextEditingController(text: f.maxRent?.toString() ?? '');
  }

  @override
  void dispose() {
    _min.dispose();
    _max.dispose();
    super.dispose();
  }

  ListingFilter get _draft => ListingFilter(
        neighborhoods: _neighborhoods,
        types: _types,
        minRent: int.tryParse(_min.text),
        maxRent: int.tryParse(_max.text),
      );

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final neighborhoods = ref.watch(neighborhoodsProvider);
    final draft = _draft;
    return Padding(
      padding: EdgeInsets.fromLTRB(16, 0, 16, 16 + MediaQuery.viewInsetsOf(context).bottom),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(t.filters, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 16),
            Text(t.neighborhood, style: Theme.of(context).textTheme.titleSmall),
            const SizedBox(height: 8),
            neighborhoods.when(
              data: (items) => Wrap(
                spacing: 8,
                runSpacing: 4,
                children: [
                  for (final n in items)
                    FilterChip(
                      label: Text(n.verifiedListingCount > 0
                          ? '${n.name} (${n.verifiedListingCount})'
                          : n.name),
                      selected: _neighborhoods.contains(n.slug),
                      onSelected: (on) => setState(
                          () => on ? _neighborhoods.add(n.slug) : _neighborhoods.remove(n.slug)),
                    ),
                ],
              ),
              loading: () => const LinearProgressIndicator(),
              error: (_, _) => TextButton(
                onPressed: () => ref.invalidate(neighborhoodsProvider),
                child: Text(t.retry),
              ),
            ),
            const SizedBox(height: 16),
            Text(t.roomType, style: Theme.of(context).textTheme.titleSmall),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 4,
              children: [
                for (final type in listingTypes)
                  FilterChip(
                    key: ValueKey('type-$type'),
                    label: Text(listingTypeLabel(t, type)),
                    selected: _types.contains(type),
                    onSelected: (on) =>
                        setState(() => on ? _types.add(type) : _types.remove(type)),
                  ),
              ],
            ),
            const SizedBox(height: 16),
            Text(t.rentRange, style: Theme.of(context).textTheme.titleSmall),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(child: _rentField(const ValueKey('min-rent'), _min, t.minRent)),
                const SizedBox(width: 12),
                Expanded(child: _rentField(const ValueKey('max-rent'), _max, t.maxRent)),
              ],
            ),
            if (!draft.isValid)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text(
                  t.minGreaterThanMax,
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              ),
            const SizedBox(height: 20),
            Row(
              children: [
                TextButton(
                  onPressed: () {
                    ref.read(listingFilterProvider.notifier).clear();
                    Navigator.of(context).pop();
                  },
                  child: Text(t.clearFilters),
                ),
                const Spacer(),
                FilledButton(
                  key: const ValueKey('apply-filters'),
                  onPressed: draft.isValid
                      ? () {
                          ref.read(listingFilterProvider.notifier).apply(draft);
                          Navigator.of(context).pop();
                        }
                      : null,
                  child: Text(t.applyFilters),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _rentField(Key key, TextEditingController controller, String label) => TextField(
        key: key,
        controller: controller,
        keyboardType: TextInputType.number,
        inputFormatters: [FilteringTextInputFormatter.digitsOnly],
        decoration: InputDecoration(labelText: label, prefixText: 'TSh ', border: const OutlineInputBorder()),
        onChanged: (_) => setState(() {}),
      );
}
