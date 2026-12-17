import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';
import 'move_labels.dart';
import 'moving_providers.dart';

/// The tenant's moves, newest first (`/services/moves`), with "Book a truck".
class MovesScreen extends ConsumerWidget {
  const MovesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final moves = ref.watch(movesProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.servicesMyMoves)),
      floatingActionButton: FloatingActionButton.extended(
        key: const ValueKey('moves-new'),
        icon: const Icon(Icons.local_shipping_outlined),
        label: Text(t.moveNew),
        onPressed: () => context.push('/services/moves/new'),
      ),
      body: moves.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(moveErrorText(t, error)),
              const SizedBox(height: 12),
              FilledButton(onPressed: () => ref.invalidate(movesProvider), child: Text(t.retry)),
            ],
          ),
        ),
        data: (state) => RefreshIndicator(
          onRefresh: () => ref.refresh(movesProvider.future),
          child: NotificationListener<ScrollNotification>(
            onNotification: (n) {
              if (n.metrics.extentAfter < 300) ref.read(movesProvider.notifier).loadMore();
              return false;
            },
            child: ListView(
              key: const ValueKey('moves-list'),
              padding: const EdgeInsets.only(top: 8, bottom: 88),
              children: [
                if (state.items.isEmpty)
                  Padding(
                    padding: const EdgeInsets.all(24),
                    child: Text(
                      t.movesEmpty,
                      key: const ValueKey('moves-empty'),
                      textAlign: TextAlign.center,
                    ),
                  ),
                for (final m in state.items) _MoveTile(move: m),
                if (state.loadingMore)
                  const Padding(
                    padding: EdgeInsets.all(16),
                    child: Center(child: CircularProgressIndicator()),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _MoveTile extends StatelessWidget {
  const _MoveTile({required this.move});

  final Move move;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    final price = move.priceTsh;
    return ListTile(
      key: ValueKey('move-${move.id}'),
      leading: const Icon(Icons.local_shipping_outlined),
      title: Text('${truckSizeLabel(t, move.size)} · ${formatMoveDay(move.moveDate, locale)}'),
      subtitle: Text([moveWindowLabel(t, move.window), if (price != null) formatTsh(price)].join(' · ')),
      trailing: MoveStatusChip(status: move.status),
      onTap: () => context.push('/services/moves/${move.id}'),
    );
  }
}
