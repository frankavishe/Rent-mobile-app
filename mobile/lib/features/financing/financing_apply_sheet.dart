import 'package:flutter/material.dart';

import '../../l10n/app_localizations.dart';
import 'models.dart';

/// The financing application form: income band and source, optional employer, and the consent
/// text with a checkbox. Send stays disabled until the tenant ticks it (FR-021).
Future<FinancingRequest?> showFinancingApplySheet(
  BuildContext context, {
  required DealFinancing financing,
  required String language,
}) => showModalBottomSheet<FinancingRequest>(
  context: context,
  isScrollControlled: true,
  showDragHandle: true,
  builder: (_) => FinancingApplySheet(financing: financing, language: language),
);

class FinancingApplySheet extends StatefulWidget {
  const FinancingApplySheet({super.key, required this.financing, required this.language});

  final DealFinancing financing;
  final String language;

  @override
  State<FinancingApplySheet> createState() => _FinancingApplySheetState();
}

class _FinancingApplySheetState extends State<FinancingApplySheet> {
  IncomeBand? _band;
  IncomeSource? _source;
  bool _agreed = false;
  final _employer = TextEditingController();

  @override
  void dispose() {
    _employer.dispose();
    super.dispose();
  }

  bool get _ready => _band != null && _source != null && _agreed;

  String _bandLabel(AppLocalizations t, IncomeBand band) => switch (band) {
    IncomeBand.lt300k => t.incomeBandLt300k,
    IncomeBand.b300k700k => t.incomeBand300k700k,
    IncomeBand.b700k1500k => t.incomeBand700k1500k,
    IncomeBand.gt1500k => t.incomeBandGt1500k,
  };

  String _sourceLabel(AppLocalizations t, IncomeSource source) => switch (source) {
    IncomeSource.salaried => t.incomeSourceSalaried,
    IncomeSource.business => t.incomeSourceBusiness,
    IncomeSource.casual => t.incomeSourceCasual,
    IncomeSource.other => t.incomeSourceOther,
  };

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final lender = widget.financing.lenderName;
    return Padding(
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        bottom: MediaQuery.viewInsetsOf(context).bottom + 16,
      ),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(t.financingApply(lender), style: theme.textTheme.titleLarge),
            const SizedBox(height: 4),
            Text(t.financingDisclaimer(lender), style: theme.textTheme.bodySmall),
            const SizedBox(height: 16),
            Text(t.financingIncomeBand, style: theme.textTheme.titleSmall),
            Wrap(
              spacing: 8,
              children: [
                for (final band in IncomeBand.values)
                  ChoiceChip(
                    key: ValueKey('financing-band-${band.api}'),
                    label: Text(_bandLabel(t, band)),
                    selected: _band == band,
                    onSelected: (_) => setState(() => _band = band),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            Text(t.financingIncomeSource, style: theme.textTheme.titleSmall),
            Wrap(
              spacing: 8,
              children: [
                for (final source in IncomeSource.values)
                  ChoiceChip(
                    key: ValueKey('financing-source-${source.api}'),
                    label: Text(_sourceLabel(t, source)),
                    selected: _source == source,
                    onSelected: (_) => setState(() => _source = source),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            TextField(
              key: const ValueKey('financing-employer'),
              controller: _employer,
              maxLength: 120,
              decoration: InputDecoration(labelText: t.financingEmployer),
            ),
            Card(
              color: theme.colorScheme.surfaceContainerHighest,
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Text(widget.financing.consentText, key: const ValueKey('financing-consent-text')),
              ),
            ),
            CheckboxListTile(
              key: const ValueKey('financing-consent'),
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              value: _agreed,
              onChanged: (v) => setState(() => _agreed = v ?? false),
              title: Text(t.financingConsentAgree),
            ),
            const SizedBox(height: 8),
            FilledButton(
              key: const ValueKey('financing-submit'),
              style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
              onPressed: _ready
                  ? () => Navigator.of(context).pop(
                      FinancingRequest(
                        incomeBand: _band!,
                        incomeSource: _source!,
                        employer: _employer.text.trim(),
                        consentVersion: widget.financing.consentVersion,
                        language: widget.language,
                      ),
                    )
                  : null,
              child: Text(t.financingSubmit),
            ),
          ],
        ),
      ),
    );
  }
}
