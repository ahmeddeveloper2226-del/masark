import 'package:flutter/material.dart';

import '../core/theme/tokens.dart';

/// Like IndexedStack (every tab stays alive: scroll position, chats, loaded data), but the tab
/// that becomes visible fades in and rises a few pixels. Hidden tabs are not painted and their
/// animations are paused (TickerMode), so they cost nothing while you're on another tab.
class FadeIndexedStack extends StatefulWidget {
  final int index;
  final List<Widget> children;
  final Duration duration;
  const FadeIndexedStack({
    super.key,
    required this.index,
    required this.children,
    this.duration = const Duration(milliseconds: 340),
  });

  @override
  State<FadeIndexedStack> createState() => _FadeIndexedStackState();
}

class _FadeIndexedStackState extends State<FadeIndexedStack> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: widget.duration, value: 1);
  late final Animation<double> _fade = CurvedAnimation(parent: _c, curve: Motion.easeOut);
  late final Animation<Offset> _slide =
      Tween(begin: const Offset(0, 0.012), end: Offset.zero).animate(CurvedAnimation(parent: _c, curve: Motion.easeOut));
  static const _still = AlwaysStoppedAnimation<double>(1);
  static const _noSlide = AlwaysStoppedAnimation<Offset>(Offset.zero);

  @override
  void didUpdateWidget(covariant FadeIndexedStack old) {
    super.didUpdateWidget(old);
    if (old.index != widget.index) _c.forward(from: 0);
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Stack(fit: StackFit.expand, children: [
      for (int i = 0; i < widget.children.length; i++)
        // the same widget types for every child in every state, so no tab ever loses its state
        Offstage(
          offstage: i != widget.index,
          child: TickerMode(
            enabled: i == widget.index,
            child: FadeTransition(
              opacity: i == widget.index ? _fade : _still,
              child: SlideTransition(
                position: i == widget.index ? _slide : _noSlide,
                child: KeyedSubtree(key: ValueKey(i), child: widget.children[i]),
              ),
            ),
          ),
        ),
    ]);
  }
}
