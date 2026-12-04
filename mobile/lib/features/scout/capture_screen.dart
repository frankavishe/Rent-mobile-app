import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:latlong2/latlong.dart';

import '../../core/capture_service.dart';
import '../../core/location_service.dart';
import '../../l10n/app_localizations.dart';
import 'models.dart';
import 'scout_providers.dart';
import 'visit_queue.dart';

/// Live-camera capture for one assignment (FR-011, FR-012). No gallery: files only come from
/// [CaptureService]. Each recording takes a GPS fix first and is blocked without one.
class CaptureScreen extends ConsumerStatefulWidget {
  const CaptureScreen({super.key, required this.assignmentId});

  final int assignmentId;

  @override
  ConsumerState<CaptureScreen> createState() => _CaptureScreenState();
}

class _CaptureScreenState extends ConsumerState<CaptureScreen> {
  late final CaptureService _camera = ref.read(captureServiceProvider);
  VisitDraft? _draft;
  bool _cameraReady = false;
  bool _cameraFailed = false;
  bool _busy = false;
  String? _blocked;

  // Recording in progress.
  bool _recording = false;
  String? _posterPath;
  Timer? _ticker;
  Duration _left = CaptureService.maxDuration;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    await ref.read(visitQueueProvider.future);
    if (!mounted) return;
    setState(() => _draft = draftFor(ref, widget.assignmentId));
    try {
      await _camera.initialize();
      if (mounted) setState(() => _cameraReady = true);
    } on CameraUnavailable {
      if (mounted) setState(() => _cameraFailed = true);
    }
  }

  @override
  void dispose() {
    _ticker?.cancel();
    _camera.dispose();
    super.dispose();
  }

  Future<void> _save(VisitDraft draft) async {
    // Any new media means the draft needs the checklist again before it uploads.
    draft.state = DraftState.editing;
    await ref.read(visitQueueProvider.notifier).save(draft.copy());
    if (mounted) setState(() => _draft = draft);
  }

  String _locationMessage(AppLocalizations t, LocationProblem problem) => switch (problem) {
    LocationProblem.serviceOff => t.scoutLocationOff,
    LocationProblem.denied || LocationProblem.deniedForever => t.scoutLocationDenied,
    LocationProblem.timeout => t.scoutLocationTimeout,
  };

  Future<void> _record() async {
    final t = AppLocalizations.of(context);
    final draft = _draft;
    if (draft == null || _busy) return;
    setState(() {
      _busy = true;
      _blocked = null;
    });
    try {
      final assignment = await _assignment();
      LocationFix fix;
      try {
        fix = await ref.read(locationServiceProvider).currentFix();
      } on LocationUnavailable catch (e) {
        if (mounted) setState(() => _blocked = _locationMessage(t, e.problem));
        return;
      }
      if (!mounted) return;
      if (fix.isPoor && !await _confirmPoorFix(fix)) return;

      // Early, offline warning; the server makes the final check (R6).
      var explanation = '';
      if (assignment != null) {
        final metres = const Distance().as(
          LengthUnit.Meter,
          LatLng(fix.lat, fix.lng),
          LatLng(assignment.pinLat, assignment.pinLng),
        );
        if (metres > scoutMatchRadiusM) {
          if (!mounted) return;
          final given = await _askExplanation(metres.round(), draft.mismatchExplanation);
          if (given == null) return;
          explanation = given;
        }
      }

      _posterPath = await _camera.takePoster();
      await _camera.startRecording();
      draft
        ..fix = fix
        ..mismatchExplanation = explanation;
      if (!mounted) return;
      setState(() {
        _recording = true;
        _left = CaptureService.maxDuration;
      });
      _ticker = Timer.periodic(const Duration(seconds: 1), (_) {
        if (!mounted) return;
        setState(() => _left -= const Duration(seconds: 1));
        if (_left <= Duration.zero) _stop();
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<Assignment?> _assignment() async {
    try {
      return (await ref.read(assignmentsProvider.future)).byId(widget.assignmentId);
    } catch (_) {
      return null;
    }
  }

  Future<void> _stop() async {
    final draft = _draft;
    if (!_recording || draft == null) return;
    _ticker?.cancel();
    _ticker = null;
    setState(() => _recording = false);
    final queue = ref.read(visitQueueProvider.notifier);
    final video = await queue.adoptFile(widget.assignmentId, await _camera.stopRecording());
    final poster = await queue.adoptFile(widget.assignmentId, _posterPath!);
    draft.videos.add(CapturedVideo(path: video, posterPath: poster));
    await _save(draft);
  }

  Future<void> _photo() async {
    final draft = _draft;
    if (draft == null || _busy) return;
    setState(() => _busy = true);
    try {
      final queue = ref.read(visitQueueProvider.notifier);
      draft.photos.add(await queue.adoptFile(widget.assignmentId, await _camera.takePhoto()));
      await _save(draft);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<bool> _confirmPoorFix(LocationFix fix) async {
    final t = AppLocalizations.of(context);
    final anyway = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        icon: const Icon(Icons.gps_not_fixed),
        title: Text(t.scoutGpsPoorTitle),
        content: Text(t.scoutGpsPoorBody(fix.accuracyM.round())),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: Text(t.retry)),
          FilledButton(
            key: const ValueKey('scout-record-anyway'),
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(t.scoutRecordAnyway),
          ),
        ],
      ),
    );
    return anyway ?? false;
  }

  /// Returns the explanation, or null when the scout would rather move closer.
  Future<String?> _askExplanation(int metres, String previous) {
    final t = AppLocalizations.of(context);
    // Not disposed here: the dialog's closing animation still uses it.
    final controller = TextEditingController(text: previous);
    final formKey = GlobalKey<FormState>();
    return showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        icon: const Icon(Icons.wrong_location_outlined),
        title: Text(t.scoutMismatchTitle),
        content: Form(
          key: formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(t.scoutMismatchBody(metres)),
              const SizedBox(height: 12),
              TextFormField(
                key: const ValueKey('scout-mismatch-explanation'),
                controller: controller,
                maxLength: 500,
                maxLines: 3,
                decoration: InputDecoration(labelText: t.scoutMismatchHint, border: const OutlineInputBorder()),
                validator: (v) => (v ?? '').trim().isEmpty ? t.scoutRequired : null,
              ),
            ],
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(t.cancel)),
          FilledButton(
            key: const ValueKey('scout-mismatch-continue'),
            onPressed: () {
              if (formKey.currentState!.validate()) Navigator.of(context).pop(controller.text.trim());
            },
            child: Text(t.scoutContinue),
          ),
        ],
      ),
    );
  }

  static String _clock(Duration d) =>
      '${d.inMinutes}:${(d.inSeconds % 60).toString().padLeft(2, '0')}';

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final draft = _draft;
    final videos = draft?.videos.length ?? 0;
    final photos = draft?.photos.length ?? 0;
    final canRecord = _cameraReady && !_busy && !_recording && videos < scoutMaxVideos;
    final canPhoto = _cameraReady && !_busy && !_recording && photos < scoutMaxPhotos;

    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        title: Text(t.scoutStepRecord),
        actions: [
          TextButton(
            key: const ValueKey('scout-capture-done'),
            onPressed: _recording ? null : () => context.pop(),
            child: Text(t.scoutDone),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: Stack(
              fit: StackFit.expand,
              children: [
                if (_cameraReady) _camera.preview(),
                if (_cameraFailed)
                  Center(child: Text(t.scoutCameraUnavailable, style: const TextStyle(color: Colors.white))),
                if (!_cameraReady && !_cameraFailed) const Center(child: CircularProgressIndicator()),
                if (_recording)
                  Positioned(
                    top: 12,
                    left: 0,
                    right: 0,
                    child: Center(
                      child: Chip(
                        key: const ValueKey('scout-countdown'),
                        avatar: const Icon(Icons.fiber_manual_record, color: Colors.red, size: 16),
                        label: Text(t.scoutRecordingLeft(_clock(_left))),
                      ),
                    ),
                  ),
                if (_blocked != null)
                  Positioned(
                    left: 12,
                    right: 12,
                    bottom: 12,
                    child: Card(
                      color: Theme.of(context).colorScheme.errorContainer,
                      child: Padding(
                        padding: const EdgeInsets.all(12),
                        child: Text(_blocked!, key: const ValueKey('scout-capture-blocked')),
                      ),
                    ),
                  ),
              ],
            ),
          ),
          Container(
            color: Colors.black,
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
            child: Column(
              children: [
                Text(t.scoutMediaCount(videos, photos), style: const TextStyle(color: Colors.white)),
                if (videos >= scoutMaxVideos)
                  Text(t.scoutMaxVideos, style: const TextStyle(color: Colors.white70)),
                if (draft != null && draft.videos.isNotEmpty)
                  Wrap(
                    spacing: 8,
                    children: [
                      for (var i = 0; i < draft.videos.length; i++)
                        InputChip(
                          label: Text('${i + 1}'),
                          // The poster still taken at recording start, so the scout sees what was captured.
                          avatar: ClipOval(
                            child: Image.file(
                              File(draft.videos[i].posterPath),
                              key: ValueKey('scout-video-poster-$i'),
                              width: 24,
                              height: 24,
                              fit: BoxFit.cover,
                              errorBuilder: (_, _, _) => const Icon(Icons.videocam, size: 16),
                            ),
                          ),
                          onDeleted: _recording
                              ? null
                              : () {
                                  draft.videos.removeAt(i);
                                  _save(draft);
                                },
                        ),
                    ],
                  ),
                const SizedBox(height: 12),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                  children: [
                    OutlinedButton.icon(
                      key: const ValueKey('scout-take-photo'),
                      style: OutlinedButton.styleFrom(foregroundColor: Colors.white),
                      onPressed: canPhoto ? _photo : null,
                      icon: const Icon(Icons.photo_camera_outlined),
                      label: Text(t.scoutTakePhoto),
                    ),
                    _recording
                        ? FilledButton.icon(
                            key: const ValueKey('scout-stop'),
                            style: FilledButton.styleFrom(backgroundColor: Colors.red),
                            onPressed: _stop,
                            icon: const Icon(Icons.stop),
                            label: Text(t.scoutStop),
                          )
                        : FilledButton.icon(
                            key: const ValueKey('scout-record'),
                            onPressed: canRecord ? _record : null,
                            icon: const Icon(Icons.fiber_manual_record),
                            label: Text(t.scoutRecord),
                          ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
