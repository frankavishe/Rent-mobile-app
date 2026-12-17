import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:latlong2/latlong.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import '../bills/bill_pay_sheet.dart';
import 'models.dart';
import 'move_labels.dart';
import 'moving_providers.dart';
import 'moving_repository.dart';

/// One move (`/services/moves/:id`): waiting for a quote → quote with its expiry and Pay →
/// waiting for the wallet → booked with the mover; cancel or withdraw when allowed.
class MoveDetailScreen extends ConsumerStatefulWidget {
  const MoveDetailScreen({super.key, required this.moveId});

  final int moveId;

  @override
  ConsumerState<MoveDetailScreen> createState() => _MoveDetailScreenState();
}

class _MoveDetailScreenState extends ConsumerState<MoveDetailScreen> {
  bool _busy = false;

  void _snack(String text) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));

  void _reload() => ref.invalidate(movePollProvider(widget.moveId));

  Future<void> _pay(Move move) async {
    final t = AppLocalizations.of(context);
    final choice = await showBillPaySheet(
      context,
      totalTsh: move.priceTsh ?? 0,
      phone: ref.read(authProvider).value?.phone ?? '',
      title: t.movePaySheetTitle,
    );
    if (choice == null || !mounted) return;
    setState(() => _busy = true);
    try {
      await ref.read(movingRepositoryProvider).pay(move.id, choice.wallet, choice.phone);
      _reload();
    } catch (e) {
      if (mounted) _snack(moveErrorText(t, e));
      _reload();
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _cancel(Move move) async {
    final t = AppLocalizations.of(context);
    final withdraw = move.status.canWithdraw;
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(withdraw ? t.moveWithdrawConfirm : t.moveCancelConfirm),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: Text(t.moveKeep)),
          FilledButton(
            key: const ValueKey('move-cancel-confirm'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(withdraw ? t.moveWithdraw : t.moveCancel),
          ),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    setState(() => _busy = true);
    try {
      await ref.read(movingRepositoryProvider).cancel(move.id);
    } catch (e) {
      if (mounted) _snack(moveErrorText(t, e));
    } finally {
      _reload();
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final move = ref.watch(movePollProvider(widget.moveId));
    // Keeps the session loaded so the pay sheet can pre-fill the tenant's own number.
    ref.watch(authProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.moveDetailTitle)),
      body: move.when(
        // Keep showing the last move while it is re-fetched after an action.
        skipLoadingOnRefresh: true,
        skipLoadingOnReload: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(moveErrorText(t, error)),
              const SizedBox(height: 12),
              FilledButton(onPressed: _reload, child: Text(t.retry)),
            ],
          ),
        ),
        data: (m) => RefreshIndicator(
          onRefresh: () async => _reload(),
          child: ListView(
            key: const ValueKey('move-detail'),
            padding: const EdgeInsets.all(16),
            children: [
              Align(
                alignment: AlignmentDirectional.centerStart,
                child: MoveStatusChip(status: m.status),
              ),
              const SizedBox(height: 12),
              _StatusPanel(
                move: m,
                busy: _busy,
                onPay: () => _pay(m),
                onAskAgain: () => context.push('/services/moves/new'),
              ),
              const SizedBox(height: 16),
              _Details(move: m),
              const SizedBox(height: 16),
              if (m.canCancel || m.status.canWithdraw)
                OutlinedButton(
                  key: ValueKey(m.canCancel ? 'move-cancel' : 'move-withdraw'),
                  onPressed: _busy ? null : () => _cancel(m),
                  child: Text(m.canCancel ? t.moveCancel : t.moveWithdraw),
                )
              else if (m.status == MoveStatus.booked)
                Text(
                  t.moveCancelTooLate,
                  key: const ValueKey('move-cancel-too-late'),
                  style: Theme.of(context).textTheme.bodySmall,
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _StatusPanel extends StatelessWidget {
  const _StatusPanel({required this.move, required this.busy, required this.onPay, required this.onAskAgain});

  final Move move;
  final bool busy;
  final VoidCallback onPay;
  final VoidCallback onAskAgain;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final price = formatTsh(move.priceTsh ?? 0);
    final payment = move.payment?.status;
    Widget card(Key key, IconData icon, String body, {Widget? extra, bool progress = false}) => Card(
      key: key,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                progress
                    ? const SizedBox.square(dimension: 24, child: CircularProgressIndicator(strokeWidth: 2))
                    : Icon(icon),
                const SizedBox(width: 12),
                Expanded(child: Text(body, style: theme.textTheme.bodyLarge)),
              ],
            ),
            if (extra != null) ...[const SizedBox(height: 12), extra],
          ],
        ),
      ),
    );

    if (move.paying) {
      return card(
        const ValueKey('move-paying'),
        Icons.phone_android_outlined,
        t.movePayingBody(price),
        progress: true,
      );
    }
    final refund = switch (payment) {
      'refund_in_progress' => t.moveRefundInProgress(price),
      'refunded' => t.moveRefunded(price),
      _ => null,
    };
    switch (move.status) {
      case MoveStatus.requested:
        return card(
          const ValueKey('move-waiting-quote'),
          Icons.hourglass_top_outlined,
          t.moveWaitingQuoteBody,
        );
      case MoveStatus.quoted:
        return card(
          const ValueKey('move-quote'),
          Icons.request_quote_outlined,
          price,
          extra: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (move.quoteExpiresAt != null) _ExpiryCountdown(expiresAt: move.quoteExpiresAt!),
              if (payment == 'failed')
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    t.movePaymentFailed,
                    key: const ValueKey('move-payment-failed'),
                    style: TextStyle(color: theme.colorScheme.error),
                  ),
                ),
              const SizedBox(height: 12),
              FilledButton(
                key: const ValueKey('move-pay'),
                style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                onPressed: move.canPay && !busy ? onPay : null,
                child: Text(t.moveAcceptPay(price)),
              ),
            ],
          ),
        );
      case MoveStatus.quoteExpired:
        return card(
          const ValueKey('move-expired'),
          Icons.timer_off_outlined,
          t.moveExpiredBody,
          extra: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (refund != null) Text(refund),
              FilledButton(
                key: const ValueKey('move-ask-again'),
                onPressed: onAskAgain,
                child: Text(t.moveAskAgain),
              ),
            ],
          ),
        );
      case MoveStatus.booked:
      case MoveStatus.completed:
        final mover = move.mover;
        return card(
          const ValueKey('move-booked'),
          Icons.check_circle_outline,
          move.status == MoveStatus.booked ? t.moveBookedBody : t.moveStatusCompleted,
          extra: mover == null ? null : _MoverRow(mover: mover),
        );
      case MoveStatus.cancelledTenant:
      case MoveStatus.cancelledStaff:
        return card(
          const ValueKey('move-cancelled'),
          Icons.cancel_outlined,
          moveStatusLabel(t, move.status),
          extra: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (move.cancelReason.isNotEmpty) Text(t.moveCancelReason(move.cancelReason)),
              if (refund != null) Text(refund, key: const ValueKey('move-refund')),
            ],
          ),
        );
    }
  }
}

class _MoverRow extends StatelessWidget {
  const _MoverRow({required this.mover});

  final Mover mover;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return ListTile(
      key: const ValueKey('move-mover'),
      contentPadding: EdgeInsets.zero,
      leading: const Icon(Icons.person_outline),
      title: Text(mover.name),
      subtitle: Text('${t.moveMover} · ${mover.phone}'),
      trailing: IconButton(
        key: const ValueKey('move-mover-copy'),
        tooltip: t.moveCopyPhone,
        icon: const Icon(Icons.copy_outlined),
        onPressed: () async {
          await Clipboard.setData(ClipboardData(text: mover.phone));
          if (context.mounted) {
            ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.movePhoneCopied)));
          }
        },
      ),
    );
  }
}

/// "Pay before Sat, Dec 12 10:00 · Expires in 3 h 20 min", refreshed every 30 seconds.
class _ExpiryCountdown extends StatefulWidget {
  const _ExpiryCountdown({required this.expiresAt});

  final DateTime expiresAt;

  @override
  State<_ExpiryCountdown> createState() => _ExpiryCountdownState();
}

class _ExpiryCountdownState extends State<_ExpiryCountdown> {
  Timer? _tick;

  @override
  void initState() {
    super.initState();
    _tick = Timer.periodic(const Duration(seconds: 30), (_) => setState(() {}));
  }

  @override
  void dispose() {
    _tick?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final left = widget.expiresAt.difference(DateTime.now());
    final when = '${formatSlotDay(widget.expiresAt, locale)} ${formatSlotTime(widget.expiresAt, locale)}';
    final minutes = left.isNegative ? 0 : left.inMinutes;
    final time = minutes >= 60 ? '${minutes ~/ 60} h ${minutes % 60} min' : '$minutes min';
    return Text(
      '${t.moveQuoteExpires(when)} · ${t.moveQuoteExpiresIn(time)}',
      key: const ValueKey('move-quote-expiry'),
    );
  }
}

class _Details extends StatelessWidget {
  const _Details({required this.move});

  final Move move;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    String note(String text) => text.isEmpty ? '' : ' · $text';
    return Card(
      child: Column(
        children: [
          ListTile(
            leading: const Icon(Icons.local_shipping_outlined),
            title: Text(truckSizeLabel(t, move.size)),
            subtitle: Text(truckSizeBody(t, move.size)),
          ),
          ListTile(
            leading: const Icon(Icons.event_outlined),
            title: Text(formatMoveDay(move.moveDate, locale)),
            subtitle: Text('${moveWindowLabel(t, move.window)} ${moveWindowTimes(move.window)}'),
          ),
          ListTile(
            leading: const Icon(Icons.trip_origin),
            title: Text(t.movePickupLabel),
            subtitle: Text('${_coords(move.pickup)}${note(move.pickupNote)}'),
          ),
          ListTile(
            leading: const Icon(Icons.place_outlined),
            title: Text(t.moveDestinationLabel),
            subtitle: Text('${_coords(move.destination)}${note(move.destinationNote)}'),
          ),
          ListTile(
            leading: const Icon(Icons.groups_outlined),
            title: Text(t.moveHelpersValue(move.helpers)),
            subtitle: move.tenantNote.isEmpty ? null : Text(move.tenantNote),
          ),
        ],
      ),
    );
  }

  static String _coords(LatLng? p) =>
      p == null ? '' : '${p.latitude.toStringAsFixed(4)}, ${p.longitude.toStringAsFixed(4)}';
}
