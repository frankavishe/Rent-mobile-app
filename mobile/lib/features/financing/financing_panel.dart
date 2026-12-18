import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../deals/labels.dart';
import '../deals/models.dart';
import 'financing_apply_sheet.dart';
import 'financing_providers.dart';
import 'models.dart';

/// Error text for financing calls; deal codes (not signed, offer expired…) reuse the deal texts.
String financingErrorText(AppLocalizations t, Object error) {
  if (error is! ApiException) return t.loadError;
  return switch (error.code) {
    'financing_unavailable' => t.errorFinancingUnavailable,
    'consent_required' => t.errorFinancingConsentRequired,
    'application_open' => t.errorApplicationOpen,
    'lender_unavailable' => t.errorLenderUnavailable,
    'not_acceptable' => t.errorFinancingNotAcceptable,
    'not_withdrawable' => t.errorFinancingNotWithdrawable,
    'payment_pending' => t.errorPaymentInProgress,
    _ => dealErrorText(t, error),
  };
}

/// Rent-split financing on a deal that can still be paid (plugged in through
/// `dealPaymentExtraProvider`). Hidden unless financing is available or the tenant applied.
///
/// The deal screen passes a new [Deal] whenever it reloads the deal (pull to refresh, signing,
/// payment polling), and the panel then reloads its financing too, so a lender decision or the
/// tenant's signature shows without leaving the screen. `deals` never imports `financing`.
class FinancingPanel extends ConsumerStatefulWidget {
  const FinancingPanel({super.key, required this.deal});

  final Deal deal;

  @override
  ConsumerState<FinancingPanel> createState() => _FinancingPanelState();
}

class _FinancingPanelState extends ConsumerState<FinancingPanel> {
  bool _mountChecked = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_mountChecked) return;
    _mountChecked = true;
    // A status change (e.g. signing) makes the deal screen build a new panel in the same frame,
    // which would inherit the previous panel's cached financing: reload it.
    final lang = Localizations.localeOf(context).languageCode;
    if (ref.read(financingProvider((widget.deal.id, lang)).exists)) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _reload();
      });
    }
  }

  void _reload() {
    final lang = Localizations.localeOf(context).languageCode;
    ref.invalidate(financingProvider((widget.deal.id, lang)));
  }

  @override
  void didUpdateWidget(FinancingPanel oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.deal, widget.deal)) {
      // Not during build: invalidate once this frame is done.
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _reload();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final deal = widget.deal;
    final lang = Localizations.localeOf(context).languageCode;
    final financing = ref.watch(financingProvider((deal.id, lang)));
    return financing.maybeWhen(
      data: (f) => f.hidden ? const SizedBox.shrink() : _Panel(deal: deal, financing: f),
      orElse: () => const SizedBox.shrink(),
    );
  }
}

class _Panel extends ConsumerWidget {
  const _Panel({required this.deal, required this.financing});

  final Deal deal;
  final DealFinancing financing;

  Future<void> _run(BuildContext context, Future<void> Function() action) async {
    final t = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    try {
      await action();
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(financingErrorText(t, e))));
    }
  }

  Future<void> _apply(BuildContext context, WidgetRef ref) async {
    final lang = Localizations.localeOf(context).languageCode;
    final request = await showFinancingApplySheet(context, financing: financing, language: lang);
    if (request == null || !context.mounted) return;
    await _run(context, () => ref.read(financingActionsProvider).apply(deal.id, request));
  }

  Future<void> _accept(BuildContext context, WidgetRef ref, FinancingApplication application) async {
    final t = AppLocalizations.of(context);
    if (!application.canAccept) {
      // The lease must be signed first (FR-023): say so instead of calling the API.
      await showDialog<void>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          key: const ValueKey('financing-sign-first'),
          title: Text(t.financingSignFirstTitle),
          content: Text(t.financingSignFirst),
          actions: [
            TextButton(onPressed: () => Navigator.of(dialogContext).pop(), child: Text(t.ok)),
          ],
        ),
      );
      return;
    }
    await _run(context, () => ref.read(financingActionsProvider).accept(deal.id, application.id));
  }

  Future<void> _withdraw(BuildContext context, WidgetRef ref, FinancingApplication application) =>
      _run(context, () => ref.read(financingActionsProvider).withdraw(deal.id, application.id));

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final muted = theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant);
    final application = financing.application;
    final lender = application?.lenderName ?? financing.lenderName;
    final disclaimer = Text(
      t.financingDisclaimer(lender),
      key: const ValueKey('financing-disclaimer'),
      style: muted,
    );

    final children = <Widget>[
      Row(
        children: [
          Icon(Icons.account_balance_outlined, color: theme.colorScheme.primary),
          const SizedBox(width: 8),
          Expanded(child: Text(t.financingTitle, style: theme.textTheme.titleMedium)),
        ],
      ),
      const SizedBox(height: 8),
    ];

    final status = application?.status;
    final canApplyAgain = financing.available &&
        (application == null ||
            status == ApplicationStatus.declined ||
            status == ApplicationStatus.expired ||
            status == ApplicationStatus.withdrawn);

    if (application != null) {
      switch (application.status) {
        case ApplicationStatus.sent:
          children.addAll([
            Text(t.financingSentTitle(lender), key: const ValueKey('financing-sent')),
            Text(t.financingSentBody(lender), style: muted),
          ]);
        case ApplicationStatus.approved:
          final plan = application.plan;
          children.addAll([
            Text(t.financingOfferTitle(lender), key: const ValueKey('financing-approved'),
                style: theme.textTheme.titleSmall),
            if (plan != null) ...[
              const SizedBox(height: 4),
              Text(
                t.financingPlanInstalments(plan.instalments, formatTsh(plan.instalmentTsh)),
                key: const ValueKey('financing-plan'),
              ),
              Text(t.financingPlanTotal(lender, formatTsh(plan.totalRepayableTsh))),
            ],
            const SizedBox(height: 4),
            disclaimer,
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: FilledButton(
                    key: const ValueKey('financing-accept'),
                    onPressed: () => _accept(context, ref, application),
                    child: Text(t.financingAccept),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: OutlinedButton(
                    key: const ValueKey('financing-decline'),
                    onPressed: () => _withdraw(context, ref, application),
                    child: Text(t.financingDecline),
                  ),
                ),
              ],
            ),
          ]);
        case ApplicationStatus.accepted:
          children.addAll([
            Text(t.financingAcceptedTitle(lender), key: const ValueKey('financing-accepted')),
            Text(t.financingAcceptedBody(lender, formatTsh(application.amountTsh)), style: muted),
          ]);
        case ApplicationStatus.funded:
          children.addAll([
            Text(t.financingFundedTitle(lender), key: const ValueKey('financing-funded'),
                style: theme.textTheme.titleSmall),
            disclaimer,
          ]);
        case ApplicationStatus.declined:
          children.addAll([
            Text(t.financingDeclinedTitle(lender), key: const ValueKey('financing-declined')),
            Text(t.financingPayNormally, style: muted),
          ]);
        case ApplicationStatus.expired:
        case ApplicationStatus.withdrawn:
          children.addAll([
            Text(t.financingClosedTitle, key: const ValueKey('financing-closed')),
            Text(t.financingPayNormally, style: muted),
          ]);
      }
      if (application.canWithdraw && application.status != ApplicationStatus.approved) {
        children.add(
          Align(
            alignment: AlignmentDirectional.centerStart,
            child: TextButton(
              key: const ValueKey('financing-withdraw'),
              onPressed: () => _withdraw(context, ref, application),
              child: Text(t.financingWithdraw),
            ),
          ),
        );
      }
    } else {
      children.addAll([Text(t.financingIntro(lender)), const SizedBox(height: 4), disclaimer]);
    }

    if (canApplyAgain) {
      children.addAll([
        const SizedBox(height: 8),
        OutlinedButton.icon(
          key: const ValueKey('financing-apply'),
          onPressed: () => _apply(context, ref),
          icon: const Icon(Icons.call_split_outlined),
          label: Text(t.financingApply(lender)),
        ),
      ]);
    }

    return Card(
      key: const ValueKey('financing-panel'),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: children),
      ),
    );
  }
}
