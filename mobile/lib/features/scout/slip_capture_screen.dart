import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/capture_service.dart';
import '../../l10n/app_localizations.dart';
import 'scout_providers.dart';
import 'visit_queue.dart';

/// Live-camera photo of a signed paper consent slip (FR-020a). No gallery, works offline:
/// the photo goes into the visit draft and uploads with the visit.
class SlipCaptureScreen extends ConsumerStatefulWidget {
  const SlipCaptureScreen({super.key, required this.assignmentId});

  final int assignmentId;

  @override
  ConsumerState<SlipCaptureScreen> createState() => _SlipCaptureScreenState();
}

class _SlipCaptureScreenState extends ConsumerState<SlipCaptureScreen> {
  late final CaptureService _camera = ref.read(captureServiceProvider);
  bool _ready = false;
  bool _failed = false;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    try {
      await _camera.initialize();
      if (mounted) setState(() => _ready = true);
    } on CameraUnavailable {
      if (mounted) setState(() => _failed = true);
    }
  }

  @override
  void dispose() {
    _camera.dispose();
    super.dispose();
  }

  Future<void> _photograph() async {
    setState(() => _busy = true);
    try {
      final queue = ref.read(visitQueueProvider.notifier);
      await ref.read(visitQueueProvider.future);
      final path = await queue.adoptFile(widget.assignmentId, await _camera.takePhoto());
      if (!mounted) return;
      await queue.save(draftFor(ref, widget.assignmentId)..consentSlipPath = path);
      if (mounted) context.pop();
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(title: Text(t.scoutSlipTitle)),
      body: Column(
        children: [
          Expanded(
            child: Stack(
              fit: StackFit.expand,
              children: [
                if (_ready) _camera.preview(),
                if (_failed)
                  Center(child: Text(t.scoutCameraUnavailable, style: const TextStyle(color: Colors.white))),
                if (!_ready && !_failed) const Center(child: CircularProgressIndicator()),
              ],
            ),
          ),
          Container(
            color: Colors.black,
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
            child: Column(
              children: [
                Text(
                  t.scoutSlipInstructions,
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white),
                ),
                const SizedBox(height: 12),
                FilledButton.icon(
                  key: const ValueKey('slip-photograph'),
                  onPressed: _ready && !_busy ? _photograph : null,
                  icon: const Icon(Icons.photo_camera),
                  label: Text(t.scoutSlipPhotograph),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
