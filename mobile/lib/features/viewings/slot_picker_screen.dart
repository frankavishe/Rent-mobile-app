import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import '../listings/listings_providers.dart';
import 'labels.dart';
import 'models.dart';
import 'name_dialog.dart';
import 'pay_sheet.dart';
import 'viewings_providers.dart';

/// Pick a day, then a free slot, then book. Times are shown in Dar es Salaam time.
class SlotPickerScreen extends ConsumerStatefulWidget {
  const SlotPickerScreen({super.key, required this.listingId});

  final int listingId;

  @override
  ConsumerState<SlotPickerScreen> createState() => _SlotPickerScreenState();
}

class _SlotPickerScreenState extends ConsumerState<SlotPickerScreen> {
  String? _day;
  Slot? _slot;

  /// Asks for the wallet, holds the slot and starts the deposit payment, then waits for it
  /// on the payment screen (research R11). [choice] is reused after the name prompt.
  Future<void> _book(int amountTsh, {PaymentChoice? choice}) async {
    final slot = _slot;
    if (slot == null) return;
    final t = AppLocalizations.of(context);
    choice ??= await showPaySheet(
      context,
      amountTsh: amountTsh,
      phone: ref.read(authProvider).value?.phone ?? '',
    );
    if (choice == null || !mounted) return;
    final MyViewing booked;
    try {
      booked = await ref
          .read(bookViewingProvider.notifier)
          .book(
            listingId: widget.listingId,
            startsAt: slot.startsAtRaw,
            provider: choice.wallet,
            payerPhone: choice.phone,
          );
    } on ApiException catch (e) {
      if (!mounted) return;
      if (e.code == 'name_required') {
        if (await promptForName(context, ref) && mounted) {
          await _book(amountTsh, choice: choice);
        }
        return;
      }
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(viewingErrorText(t, e))));
      if (e.code == 'slot_taken' || e.code == 'slot_unavailable') {
        setState(() => _slot = null);
        ref.invalidate(slotsProvider(widget.listingId));
      }
      return;
    }
    if (!mounted) return;
    context.pushReplacement('/viewing/${booked.id}/pay');
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final slots = ref.watch(slotsProvider(widget.listingId));
    // Loads the user so the pay sheet can pre-fill their phone.
    ref.watch(authProvider);
    final amountTsh = slots.value?.depositAmountTsh ?? 0;
    final title = ref
        .watch(listingDetailProvider(widget.listingId))
        .value
        ?.card
        .title;
    final booking = ref.watch(bookViewingProvider).isLoading;
    return Scaffold(
      appBar: AppBar(title: Text(t.viewingPickTitle)),
      body: slots.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => _Message(
          text: viewingErrorText(t, error),
          action: FilledButton(
            onPressed: () => ref.invalidate(slotsProvider(widget.listingId)),
            child: Text(t.retry),
          ),
        ),
        data: (result) {
          final days = result.days;
          if (days.isEmpty) return _Message(text: t.viewingNoSlots);
          final day = days.firstWhere(
            (d) => d.date == _day,
            orElse: () => days.first,
          );
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              if (title != null)
                Text(title, style: Theme.of(context).textTheme.titleMedium),
              Text(
                t.viewingTimesNote,
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 12),
              SizedBox(
                height: 48,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  children: [
                    for (final d in days)
                      Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          key: ValueKey('slot-day-${d.date}'),
                          label: Text(
                            formatSlotDay(d.slots.first.startsAt, locale),
                          ),
                          selected: d.date == day.date,
                          onSelected: (_) => setState(() {
                            _day = d.date;
                            _slot = null;
                          }),
                        ),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final s in day.slots)
                    ChoiceChip(
                      key: ValueKey('slot-${s.startsAtRaw}'),
                      label: Text(formatSlotTime(s.startsAt, locale)),
                      selected: _slot?.startsAtRaw == s.startsAtRaw,
                      onSelected: (_) => setState(() => _slot = s),
                    ),
                ],
              ),
            ],
          );
        },
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
          child: FilledButton(
            key: const ValueKey('slot-book'),
            style: FilledButton.styleFrom(
              minimumSize: const Size.fromHeight(48),
            ),
            onPressed: _slot == null || booking
                ? null
                : () => _book(amountTsh),
            child: booking
                ? const SizedBox.square(
                    dimension: 20,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : Text(
                    _slot == null
                        ? t.viewingPickSlot
                        : t.viewingConfirm(
                            formatViewingWhen(_slot!.startsAt, locale),
                          ),
                  ),
          ),
        ),
      ),
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({required this.text, this.action});

  final String text;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.event_busy_outlined,
              size: 56,
              color: Theme.of(context).colorScheme.outline,
            ),
            const SizedBox(height: 12),
            Text(
              text,
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.titleMedium,
            ),
            if (action != null) ...[const SizedBox(height: 12), action!],
          ],
        ),
      ),
    );
  }
}
