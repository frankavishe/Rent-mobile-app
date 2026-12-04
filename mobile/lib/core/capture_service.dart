import 'package:camera/camera.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Live-camera capture only: there is deliberately no gallery picker (FR-011).
///
/// Behind an interface so widget tests use a fake (Constitution VI).
abstract class CaptureService {
  /// Longest walkthrough recording (Assumptions: 3 minutes).
  static const maxDuration = Duration(minutes: 3);

  Future<void> initialize();

  /// Live preview; only valid after [initialize].
  Widget preview();

  /// Still image used as the video poster, taken just before recording (research R5).
  Future<String> takePoster();

  Future<void> startRecording();

  /// Returns the path of the recorded MP4.
  Future<String> stopRecording();

  /// A photo of the room or of a signed consent slip.
  Future<String> takePhoto();

  Future<void> dispose();
}

class CameraUnavailable implements Exception {
  const CameraUnavailable([this.message = '']);

  final String message;

  @override
  String toString() => 'CameraUnavailable($message)';
}

class CameraCaptureService implements CaptureService {
  CameraController? _controller;

  CameraController get _ready {
    final c = _controller;
    if (c == null || !c.value.isInitialized) throw const CameraUnavailable('not initialized');
    return c;
  }

  @override
  Future<void> initialize() async {
    if (_controller?.value.isInitialized ?? false) return;
    final cameras = await availableCameras();
    if (cameras.isEmpty) throw const CameraUnavailable('no camera');
    final back = cameras.firstWhere(
      (c) => c.lensDirection == CameraLensDirection.back,
      orElse: () => cameras.first,
    );
    // ~480p keeps a 3-minute walkthrough around 20–40 MB for mobile data (research R5).
    final controller = CameraController(back, ResolutionPreset.medium, enableAudio: true);
    try {
      await controller.initialize();
    } on CameraException catch (e) {
      await controller.dispose();
      throw CameraUnavailable(e.code);
    }
    _controller = controller;
  }

  @override
  Widget preview() => CameraPreview(_ready);

  @override
  Future<String> takePoster() async => (await _ready.takePicture()).path;

  @override
  Future<void> startRecording() => _ready.startVideoRecording();

  @override
  Future<String> stopRecording() async => (await _ready.stopVideoRecording()).path;

  @override
  Future<String> takePhoto() async => (await _ready.takePicture()).path;

  @override
  Future<void> dispose() async {
    await _controller?.dispose();
    _controller = null;
  }
}

/// A fresh capture service per screen; the screen disposes it.
final captureServiceProvider = Provider.autoDispose<CaptureService>((ref) => CameraCaptureService());
