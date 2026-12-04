import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'labels.dart';
import 'models.dart';
import 'viewings_providers.dart';

/// Waits for the deposit payment of a booking (`/viewing/:id/pay`).
///
/// Polls the booking until it is confirmed (then opens the viewing) or expires (then offers
/// to pick another time). Shows a countdown to the end of the slot hold.
class PaymentWaitScreen extends ConsumerStatefulWidget {
  const PaymentWaitScreen({super.key, required this.viewingId});

  final int viewingId;

  @override
  ConsumerState<PaymentWaitScreen> createState() => _PaymentWaitScreenState();
}

class _PaymentWaitScreenState extends ConsumerState<PaymentWaitScreen> {
  Timer? _tick;
  bool _left = false;

  @override
  void initState() {
    super.initState();
    _tick = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _tick?.cancel();
    super.dispose();
  }

  void _openViewing() {
    if (_left) return;
    _left = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.pushReplacement('/viewing/${widget.viewingId}');
    });
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final status = ref.watch(paymentStatusProvider(widget.viewingId));
    return Scaffold(
      appBar: AppBar(title: Text(t.paymentWaitTitle)),
      body: status.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => _Body(
          icon: Icons.error_outline,
          title: viewingErrorText(t, error),
          action: FilledButton(
            onPressed: () =>
                ref.invalidate(paymentStatusProvider(widget.viewingId)),
            child: Text(t.retry),
          ),
        ),
        data: (viewing) {
          switch (viewing.status) {
            case ViewingStatus.awaitingPayment:
              return _waiting(context, t, viewing);
            case ViewingStatus.expired:
              return _Body(
                key: const ValueKey('payment-failed'),
                icon: Icons.money_off_outlined,
                title: t.paymentFailedTitle,
                body: t.paymentFailedBody,
                action: FilledButton(
                  key: const ValueKey('payment-pick-another'),
                  onPressed: () => context.pushReplacement(
                    '/listing/${viewing.listing.id}/book',
                  ),
                  child: Text(t.paymentPickAnother),
                ),
              );
            default:
              _openViewing();
              return const Center(child: CircularProgressIndicator());
          }
        },
      ),
    );
  }

  Widget _waiting(BuildContext context, AppLocalizations t, MyViewing viewing) {
    final amount = formatTsh(viewing.deposit?.amountTsh ?? 0);
    final until = viewing.holdExpiresAt;
    final left = until == null
        ? Duration.zero
        : until.difference(DateTime.now());
    final clamped = left.isNegative ? Duration.zero : left;
    final mm = clamped.inMinutes.toString().padLeft(2, '0');
    final ss = (clamped.inSeconds % 60).toString().padLeft(2, '0');
    return _Body(
      key: const ValueKey('payment-waiting'),
      icon: Icons.phone_android_outlined,
      title: t.paymentWaitTitle,
      body: t.paymentWaitBody(amount),
      footer: until == null ? null : t.paymentWaitCountdown('$mm:$ss'),
      progress: true,
    );
  }
}

class _Body extends StatelessWidget {
  const _Body({
    super.key,
    required this.icon,
    required this.title,
    this.body,
    this.footer,
    this.action,
    this.progress = false,
  });

  final IconData icon;
  final String title;
  final String? body;
  final String? footer;
  final Widget? action;
  final bool progress;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 56, color: theme.colorScheme.primary),
            const SizedBox(height: 12),
            Text(
              title,
              textAlign: TextAlign.center,
              style: theme.textTheme.titleMedium,
            ),
            if (body != null) ...[
              const SizedBox(height: 8),
              Text(body!, textAlign: TextAlign.center),
            ],
            if (progress) ...[
              const SizedBox(height: 20),
              const LinearProgressIndicator(),
            ],
            if (footer != null) ...[
              const SizedBox(height: 12),
              Text(footer!, style: theme.textTheme.bodySmall),
            ],
            if (action != null) ...[const SizedBox(height: 16), action!],
          ],
        ),
      ),
    );
  }
}
