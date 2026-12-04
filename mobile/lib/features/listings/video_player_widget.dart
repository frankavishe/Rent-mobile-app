import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:video_player/video_player.dart';

import '../../l10n/app_localizations.dart';

/// Shows the poster first (low bandwidth); loads the video only when tapped.
class WalkthroughVideo extends StatefulWidget {
  const WalkthroughVideo({super.key, required this.url, this.posterUrl});

  final String url;
  final String? posterUrl;

  @override
  State<WalkthroughVideo> createState() => _WalkthroughVideoState();
}

class _WalkthroughVideoState extends State<WalkthroughVideo> {
  VideoPlayerController? _controller;
  bool _loading = false;
  bool _failed = false;

  Future<void> _start() async {
    setState(() {
      _loading = true;
      _failed = false;
    });
    final controller = VideoPlayerController.networkUrl(Uri.parse(widget.url));
    try {
      await controller.initialize();
      await controller.play();
      if (!mounted) {
        await controller.dispose();
        return;
      }
      setState(() {
        _controller = controller;
        _loading = false;
      });
    } catch (_) {
      await controller.dispose();
      if (mounted) {
        setState(() {
          _loading = false;
          _failed = true;
        });
      }
    }
  }

  @override
  void dispose() {
    _controller?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final controller = _controller;
    if (controller != null && controller.value.isInitialized) {
      return GestureDetector(
        onTap: () => setState(() {
          controller.value.isPlaying ? controller.pause() : controller.play();
        }),
        child: Stack(
          alignment: Alignment.bottomCenter,
          children: [
            Center(
              child: AspectRatio(
                aspectRatio: controller.value.aspectRatio,
                child: VideoPlayer(controller),
              ),
            ),
            VideoProgressIndicator(controller, allowScrubbing: true),
          ],
        ),
      );
    }
    final t = AppLocalizations.of(context);
    return Stack(
      fit: StackFit.expand,
      children: [
        if (widget.posterUrl != null)
          CachedNetworkImage(
            imageUrl: widget.posterUrl!,
            fit: BoxFit.cover,
            errorWidget: (_, _, _) => const ColoredBox(color: Colors.black12),
          )
        else
          const ColoredBox(color: Colors.black12),
        Center(
          child: _loading
              ? const CircularProgressIndicator()
              : Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    IconButton.filled(
                      iconSize: 40,
                      onPressed: _start,
                      icon: Icon(_failed ? Icons.refresh : Icons.play_arrow),
                    ),
                    if (_failed)
                      Container(
                        margin: const EdgeInsets.only(top: 8),
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                        color: Colors.black54,
                        child: Text(t.videoError, style: const TextStyle(color: Colors.white)),
                      ),
                  ],
                ),
        ),
      ],
    );
  }
}
