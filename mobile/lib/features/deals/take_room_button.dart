import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import '../viewings/models.dart';
import '../viewings/viewings_providers.dart';
import 'deals_providers.dart';
import 'labels.dart';

/// "Take this room" on an attended viewing, or "View my deal" once a deal exists.
/// Plugged into viewing detail through `viewingDetailActionProvider` (main.dart).
class TakeRoomButton extends ConsumerStatefulWidget {
  const TakeRoomButton({super.key, required this.viewing});

  final MyViewing viewing;

  @override
  ConsumerState<TakeRoomButton> createState() => _TakeRoomButtonState();
}

class _TakeRoomButtonState extends ConsumerState<TakeRoomButton> {
  bool _busy = false;

  Future<void> _take() async {
    final t = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      final deal = await ref
          .read(dealActionsProvider)
          .create(widget.viewing.id);
      ref.invalidate(viewingDetailProvider(widget.viewing.id));
      ref.invalidate(myViewingsProvider);
      if (mounted) context.push('/deal/${deal.id}');
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(dealErrorText(t, e))));
      ref.invalidate(viewingDetailProvider(widget.viewing.id));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final dealId = widget.viewing.dealId;
    if (dealId != null) {
      return OutlinedButton.icon(
        key: const ValueKey('view-my-deal'),
        onPressed: () => context.push('/deal/$dealId'),
        icon: const Icon(Icons.description_outlined),
        label: Text(t.viewMyDeal),
      );
    }
    if (!widget.viewing.canTakeRoom) return const SizedBox.shrink();
    return FilledButton.icon(
      key: const ValueKey('take-room'),
      style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
      onPressed: _busy ? null : _take,
      icon: _busy
          ? const SizedBox.square(
              dimension: 18,
              child: CircularProgressIndicator(strokeWidth: 2),
            )
          : const Icon(Icons.key_outlined),
      label: Text(t.takeRoom),
    );
  }
}
