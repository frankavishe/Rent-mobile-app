import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import '../landlord_request/my_requests_screen.dart';
import '../listings/labels.dart';
import 'models.dart';
import 'scout_providers.dart';
import 'visit_queue.dart';

/// Message for an upload error code kept on a failed draft.
String scoutErrorText(AppLocalizations t, String? code) => switch (code) {
  'network' => t.offline,
  'consent_required' => t.errorConsentRequired,
  'mismatch_explanation_required' => t.errorMismatchExplanation,
  'video_required' => t.errorVideoRequired,
  'not_scout' => t.errorNotScout,
  _ => t.loadError,
};

String scoutNoticeText(AppLocalizations t, ScoutNotice notice) => switch (notice.kind) {
  ScoutNoticeKind.uploaded => t.scoutNoticeUploaded(notice.assignmentId),
  ScoutNoticeKind.discarded => t.scoutNoticeDiscarded(notice.assignmentId),
  ScoutNoticeKind.removed => t.scoutNoticeRemoved(notice.assignmentId),
};

/// Shows queue notices as SnackBars while [child] is on screen.
class ScoutNoticeListener extends ConsumerWidget {
  const ScoutNoticeListener({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    ref.listen(scoutNoticeProvider, (_, notice) {
      if (notice == null) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(scoutNoticeText(AppLocalizations.of(context), notice))),
      );
    });
    return child;
  }
}

class AssignmentsScreen extends ConsumerStatefulWidget {
  const AssignmentsScreen({super.key});

  @override
  ConsumerState<AssignmentsScreen> createState() => _AssignmentsScreenState();
}

class _AssignmentsScreenState extends ConsumerState<AssignmentsScreen> {
  @override
  void initState() {
    super.initState();
    // Opening the Scout tab retries anything waiting to upload (R7).
    Future.microtask(() => ref.read(visitQueueProvider.notifier).submitPending());
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final assignments = ref.watch(assignmentsProvider);
    final drafts = ref.watch(visitQueueProvider).value ?? const <int, VisitDraft>{};

    return ScoutNoticeListener(
      child: Scaffold(
        appBar: AppBar(
          title: Text(t.scoutAssignmentsTitle),
          actions: [
            IconButton(
              key: const ValueKey('scout-earnings'),
              icon: const Icon(Icons.payments_outlined),
              tooltip: t.earningsTitle,
              onPressed: () => context.push('/scout/earnings'),
            ),
          ],
        ),
        body: RefreshIndicator(
          onRefresh: () async {
            await ref.read(assignmentsProvider.notifier).refresh();
            await ref.read(visitQueueProvider.notifier).submitPending();
          },
          child: assignments.when(
            data: (state) => ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: [
                if (state.offline) const OfflineBanner(),
                if (state.items.isEmpty)
                  Padding(
                    padding: const EdgeInsets.all(32),
                    child: Column(
                      children: [
                        Icon(Icons.assignment_outlined, size: 56, color: Theme.of(context).colorScheme.outline),
                        const SizedBox(height: 12),
                        Text(t.scoutAssignmentsEmpty, textAlign: TextAlign.center),
                      ],
                    ),
                  ),
                for (final a in state.items) _AssignmentTile(assignment: a, draft: drafts[a.id]),
              ],
            ),
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (error, _) => ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: [
                Padding(
                  padding: const EdgeInsets.all(32),
                  child: Column(
                    children: [
                      const Icon(Icons.wifi_off, size: 48),
                      const SizedBox(height: 12),
                      Text(
                        error is ApiException ? scoutErrorText(t, error.code) : t.loadError,
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 12),
                      FilledButton(onPressed: () => ref.invalidate(assignmentsProvider), child: Text(t.retry)),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      key: const ValueKey('scout-offline-banner'),
      color: scheme.tertiaryContainer,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      child: Row(
        children: [
          Icon(Icons.cloud_off, color: scheme.onTertiaryContainer),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              AppLocalizations.of(context).offlineBanner,
              style: TextStyle(color: scheme.onTertiaryContainer),
            ),
          ),
        ],
      ),
    );
  }
}

/// "Waiting to upload" / "Uploading…" / "Upload failed" for a queued draft.
class DraftBadge extends StatelessWidget {
  const DraftBadge({super.key, required this.draft});

  final VisitDraft draft;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final scheme = Theme.of(context).colorScheme;
    final (icon, text, color) = switch (draft.state) {
      DraftState.uploading => (Icons.cloud_upload_outlined, t.scoutUploading, scheme.primary),
      DraftState.failed => (Icons.error_outline, t.scoutWaitingUpload, scheme.error),
      _ => (Icons.schedule, t.scoutWaitingUpload, scheme.tertiary),
    };
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 16, color: color),
        const SizedBox(width: 4),
        Text(text, style: TextStyle(color: color, fontSize: 12)),
      ],
    );
  }
}

class _AssignmentTile extends StatelessWidget {
  const _AssignmentTile({required this.assignment, required this.draft});

  final Assignment assignment;
  final VisitDraft? draft;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final a = assignment;
    final title = a.listingType.isEmpty ? t.requestNumber(a.id) : listingTypeLabel(t, a.listingType);
    final queued = draft != null && draft!.isQueued;
    return ListTile(
      key: ValueKey('assignment-${a.id}'),
      title: Text(title),
      subtitle: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text([if (a.area != null) a.area!, a.contactPhone].join(' · ')),
          if (queued) Padding(padding: const EdgeInsets.only(top: 4), child: DraftBadge(draft: draft!)),
        ],
      ),
      isThreeLine: queued,
      trailing: RequestStatusChip(status: a.status),
      onTap: () => context.go('/scout/${a.id}'),
    );
  }
}
