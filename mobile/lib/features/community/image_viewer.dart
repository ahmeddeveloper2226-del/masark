import 'package:flutter/material.dart';

/// Full-screen photos: swipe between them, pinch / double-tap to zoom, tap ✕ to close.
class ImageViewer extends StatefulWidget {
  final List<String> urls;
  final int index;
  const ImageViewer({super.key, required this.urls, this.index = 0});

  @override
  State<ImageViewer> createState() => _ImageViewerState();
}

class _ImageViewerState extends State<ImageViewer> {
  late final PageController _page = PageController(initialPage: widget.index);
  late int _i = widget.index;

  @override
  void dispose() {
    _page.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: Stack(children: [
        PageView.builder(
          controller: _page,
          itemCount: widget.urls.length,
          onPageChanged: (i) => setState(() => _i = i),
          itemBuilder: (_, i) => _Zoomable(url: widget.urls[i]),
        ),
        SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(8),
            child: Row(children: [
              IconButton(
                icon: const Icon(Icons.close_rounded, color: Colors.white, size: 28),
                onPressed: () => Navigator.of(context).pop(),
              ),
              const Spacer(),
              if (widget.urls.length > 1)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                  decoration: BoxDecoration(color: Colors.white24, borderRadius: BorderRadius.circular(99)),
                  child: Text('${_i + 1} / ${widget.urls.length}',
                      style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
                ),
              const SizedBox(width: 8),
            ]),
          ),
        ),
      ]),
    );
  }
}

class _Zoomable extends StatefulWidget {
  final String url;
  const _Zoomable({required this.url});

  @override
  State<_Zoomable> createState() => _ZoomableState();
}

class _ZoomableState extends State<_Zoomable> with SingleTickerProviderStateMixin {
  final _tc = TransformationController();
  late final AnimationController _a = AnimationController(vsync: this, duration: const Duration(milliseconds: 220));
  Offset _tap = Offset.zero;

  @override
  void dispose() {
    _tc.dispose();
    _a.dispose();
    super.dispose();
  }

  void _toggleZoom() {
    final zoomed = _tc.value.getMaxScaleOnAxis() > 1.01;
    final end = zoomed
        ? Matrix4.identity()
        : (Matrix4.identity()
          ..translateByDouble(-_tap.dx * 1.5, -_tap.dy * 1.5, 0, 1)
          ..scaleByDouble(2.5, 2.5, 1, 1));
    final anim = Matrix4Tween(begin: _tc.value, end: end).animate(CurvedAnimation(parent: _a, curve: Curves.easeOut));
    void listener() => _tc.value = anim.value;
    anim.addListener(listener);
    _a.forward(from: 0).whenComplete(() => anim.removeListener(listener));
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onDoubleTapDown: (d) => _tap = d.localPosition,
      onDoubleTap: _toggleZoom,
      child: InteractiveViewer(
        transformationController: _tc,
        minScale: 1,
        maxScale: 5,
        child: Center(
          child: Hero(
            tag: widget.url,
            child: Image.network(
              widget.url,
              fit: BoxFit.contain,
              loadingBuilder: (_, child, p) => p == null
                  ? child
                  : const SizedBox(width: 40, height: 40, child: CircularProgressIndicator(color: Colors.white)),
              errorBuilder: (_, __, ___) => const Icon(Icons.broken_image_outlined, color: Colors.white54, size: 48),
            ),
          ),
        ),
      ),
    );
  }
}
