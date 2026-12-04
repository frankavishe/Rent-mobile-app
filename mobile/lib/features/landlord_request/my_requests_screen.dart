import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import '../listings/labels.dart';
import 'landlord_request_providers.dart';
import 'models.dart';

String requestStatusLabel(AppLocalizations t, RequestStatus status) => switch (status) {
  RequestStatus.newRequest => t.requestStatusNew,
  RequestStatus.assigned => t.requestStatusAssigned,
  RequestStatus.visited => t.requestStatusVisited,
  RequestStatus.submitted => t.requestStatusSubmitted,
  RequestStatus.approved => t.requestStatusApproved,
  RequestStatus.rejected => t.requestStatusRejected,
};

class RequestStatusChip extends StatelessWidget {
  const RequestStatusChip({super.key, required this.status});

  final RequestStatus status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (bg, fg) = switch (status) {
      RequestStatus.approved => (scheme.primaryContainer, scheme.onPrimaryContainer),
      RequestStatus.rejected => (scheme.errorContainer, scheme.onErrorContainer),
      RequestStatus.newRequest => (scheme.surfaceContainerHighest, scheme.onSurfaceVariant),
      _ => (scheme.secondaryContainer, scheme.onSecondaryContainer),
    };
    return Chip(
      label: Text(requestStatusLabel(AppLocalizations.of(context), status)),
      labelStyle: TextStyle(color: fg),
      backgroundColor: bg,
      side: BorderSide.none,
      visualDensity: VisualDensity.compact,
    );
  }
}

class MyRequestsScreen extends ConsumerWidget {
  const MyRequestsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final requests = ref.watch(myRequestsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.myRequestsTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(myRequestsProvider.future),
        child: requests.when(
          data: (state) => state.items.isEmpty
              ? _Message(icon: Icons.home_work_outlined, text: t.myRequestsEmpty)
              : NotificationListener<ScrollNotification>(
                  onNotification: (n) {
                    if (n.metrics.extentAfter < 400) ref.read(myRequestsProvider.notifier).loadMore();
                    return false;
                  },
                  child: ListView.builder(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.symmetric(vertical: 8),
                    itemCount: state.items.length + (state.hasNext ? 1 : 0),
                    itemBuilder: (context, i) => i >= state.items.length
                        ? const Padding(
                            padding: EdgeInsets.all(16),
                            child: Center(child: CircularProgressIndicator()),
                          )
                        : _RequestTile(request: state.items[i]),
                  ),
                ),
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (error, _) => _Message(
            icon: Icons.wifi_off,
            text: error is ApiException && error.isNetwork ? t.offline : t.loadError,
            action: FilledButton(onPressed: () => ref.invalidate(myRequestsProvider), child: Text(t.retry)),
          ),
        ),
      ),
    );
  }
}

class _RequestTile extends StatelessWidget {
  const _RequestTile({required this.request});

  final MyRequest request;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final locale = Localizations.localeOf(context).languageCode;
    return Card(
      key: ValueKey('my-request-${request.id}'),
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(child: Text(t.requestNumber(request.id), style: theme.textTheme.titleMedium)),
                RequestStatusChip(status: request.status),
              ],
            ),
            if (request.listingType.isNotEmpty) Text(listingTypeLabel(t, request.listingType)),
            if (request.note.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(request.note, style: theme.textTheme.bodyMedium),
              ),
            if (request.createdAt != null)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(
                  t.requestSentOn(formatDate(request.createdAt!, locale)),
                  style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
                ),
              ),
            if (request.status == RequestStatus.rejected && request.rejectionReason.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(
                  t.requestRejectionReason(request.rejectionReason),
                  style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.error),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({required this.icon, required this.text, this.action});

  final IconData icon;
  final String text;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      children: [
        const SizedBox(height: 120),
        Icon(icon, size: 56, color: Theme.of(context).colorScheme.outline),
        const SizedBox(height: 12),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Text(text, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleMedium),
        ),
        if (action != null) ...[const SizedBox(height: 12), Center(child: action!)],
      ],
    );
  }
}
