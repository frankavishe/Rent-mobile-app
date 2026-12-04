import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:latlong2/latlong.dart';

import '../../l10n/app_localizations.dart';
import '../landlord_request/my_requests_screen.dart';
import '../landlord_request/request_screen.dart' show requestMapTileLayerProvider;
import '../listings/labels.dart';
import 'assignments_screen.dart';
import 'consent_panel.dart';
import 'models.dart';
import 'scout_providers.dart';
import 'visit_queue.dart';

/// One assignment: landlord contact, pin, and the steps consent → record → checklist → upload.
class AssignmentScreen extends ConsumerWidget {
  const AssignmentScreen({super.key, required this.assignmentId});

  final int assignmentId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final assignment = ref.watch(assignmentsProvider).value?.byId(assignmentId);
    final draft = ref.watch(visitQueueProvider).value?[assignmentId];

    if (assignment == null) {
      return Scaffold(
        appBar: AppBar(),
        body: Center(
          child: ref.watch(assignmentsProvider).isLoading
              ? const CircularProgressIndicator()
              : Text(t.scoutNotFound),
        ),
      );
    }

    final a = assignment;
    final pin = LatLng(a.pinLat, a.pinLng);
    final title = a.listingType.isEmpty ? t.requestNumber(a.id) : listingTypeLabel(t, a.listingType);
    final videos = draft?.videos.length ?? 0;
    final photos = draft?.photos.length ?? 0;

    return ScoutNoticeListener(
      child: Scaffold(
        appBar: AppBar(title: Text(title)),
        body: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Row(
              children: [
                Expanded(child: Text(t.requestNumber(a.id), style: theme.textTheme.titleMedium)),
                RequestStatusChip(status: a.status),
              ],
            ),
            if (a.rejectionReason.isNotEmpty)
              Card(
                color: theme.colorScheme.errorContainer,
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Text(
                    t.requestRejectionReason(a.rejectionReason),
                    style: TextStyle(color: theme.colorScheme.onErrorContainer),
                  ),
                ),
              ),
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.phone_outlined),
              title: Text(a.contactPhone),
              subtitle: Text(t.scoutLandlordPhone),
            ),
            if (a.area != null)
              ListTile(contentPadding: EdgeInsets.zero, leading: const Icon(Icons.place_outlined), title: Text(a.area!)),
            if (a.note.isNotEmpty)
              ListTile(contentPadding: EdgeInsets.zero, leading: const Icon(Icons.notes), title: Text(a.note)),
            ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: SizedBox(
                height: 200,
                child: FlutterMap(
                  options: MapOptions(
                    initialCenter: pin,
                    initialZoom: 17,
                    // Pinch only: one-finger drags keep scrolling the page.
                    interactionOptions: const InteractionOptions(flags: InteractiveFlag.pinchZoom),
                  ),
                  children: [
                    ref.watch(requestMapTileLayerProvider),
                    MarkerLayer(
                      markers: [
                        Marker(
                          point: pin,
                          width: 40,
                          height: 40,
                          alignment: Alignment.topCenter,
                          child: Icon(Icons.location_pin, size: 40, color: theme.colorScheme.error),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            _Step(
              title: t.scoutStepConsent,
              done: a.consent != null || draft?.consentSlipPath != null,
              action: ConsentPanel(assignment: a, draft: draft),
            ),
            _Step(
              title: t.scoutStepRecord,
              done: videos > 0,
              subtitle: t.scoutMediaCount(videos, photos),
              action: OutlinedButton.icon(
                key: const ValueKey('scout-open-camera'),
                onPressed: draft?.state == DraftState.uploading
                    ? null
                    : () => context.push('/scout/${a.id}/capture'),
                icon: const Icon(Icons.videocam_outlined),
                label: Text(t.scoutOpenCamera),
              ),
            ),
            _Step(
              title: t.scoutStepChecklist,
              done: draft?.isQueued ?? false,
              action: OutlinedButton.icon(
                key: const ValueKey('scout-open-checklist'),
                onPressed: videos == 0 || draft?.state == DraftState.uploading
                    ? null
                    : () => context.push('/scout/${a.id}/checklist'),
                icon: const Icon(Icons.checklist),
                label: Text(t.scoutOpenChecklist),
              ),
            ),
            if (draft != null && draft.isQueued) _UploadStatus(draft: draft),
          ],
        ),
      ),
    );
  }
}

class _Step extends StatelessWidget {
  const _Step({required this.title, required this.done, this.subtitle, this.action});

  final String title;
  final bool done;
  final String? subtitle;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            done ? Icons.check_circle : Icons.radio_button_unchecked,
            color: done ? scheme.primary : scheme.outline,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: Theme.of(context).textTheme.titleSmall),
                if (subtitle != null) Text(subtitle!),
                if (action != null) Padding(padding: const EdgeInsets.only(top: 6), child: action!),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _UploadStatus extends ConsumerWidget {
  const _UploadStatus({required this.draft});

  final VisitDraft draft;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            DraftBadge(draft: draft),
            if (draft.state == DraftState.failed && draft.lastError != null) ...[
              const SizedBox(height: 6),
              Text(
                t.scoutUploadFailed(scoutErrorText(t, draft.lastError)),
                key: const ValueKey('scout-upload-error'),
              ),
            ],
            if (draft.state != DraftState.uploading) ...[
              const SizedBox(height: 8),
              FilledButton.icon(
                key: const ValueKey('scout-upload-now'),
                onPressed: () => ref.read(visitQueueProvider.notifier).submitPending(),
                icon: const Icon(Icons.cloud_upload_outlined),
                label: Text(t.scoutUploadNow),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
