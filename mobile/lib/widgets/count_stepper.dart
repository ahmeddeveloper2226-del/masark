import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';

/// "label   [-] 12 [+]" with a number that rolls when it changes. Long-press repeats.
class CountStepper extends StatelessWidget {
  final String label;
  final String? hint;
  final int value;
  final int min, max;
  final ValueChanged<int> onChanged;
  const CountStepper({
    super.key,
    required this.label,
    required this.value,
    required this.onChanged,
    this.hint,
    this.min = 0,
    this.max = 200,
  });

  void _set(int v) {
    final n = v.clamp(min, max);
    if (n != value) {
      HapticFeedback.selectionClick();
      onChanged(n);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    Widget btn(IconData icon, int delta, bool enabled) => _RepeatButton(
          enabled: enabled,
          onStep: () => _set(value + delta),
          child: AnimatedContainer(
            duration: Motion.fast,
            width: 36,
            height: 36,
            decoration: BoxDecoration(
              color: enabled ? c.card : c.recessed,
              shape: BoxShape.circle,
              border: Border.all(color: c.border, width: 1.5),
            ),
            child: Icon(icon, size: 18, color: enabled ? c.accentStrong : c.ink300),
          ),
        );

    return Row(children: [
      Expanded(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: T.body(context).copyWith(fontWeight: FontWeight.w700)),
          if (hint != null) Text(hint!, style: T.tiny(context)),
        ]),
      ),
      const SizedBox(width: Sp.s2),
      btn(Icons.remove_rounded, -1, value > min),
      SizedBox(
        width: 44,
        child: AnimatedSwitcher(
          duration: Motion.fast,
          transitionBuilder: (child, a) => SlideTransition(
            position: Tween(begin: const Offset(0, 0.4), end: Offset.zero).animate(a),
            child: FadeTransition(opacity: a, child: child),
          ),
          child: Text('$value',
              key: ValueKey(value),
              textAlign: TextAlign.center,
              style: T.h2(context).copyWith(color: c.accentStrong, fontFeatures: const [FontFeature.tabularFigures()])),
        ),
      ),
      btn(Icons.add_rounded, 1, value < max),
    ]);
  }
}

/// Tap = one step; hold = repeat, faster over time.
class _RepeatButton extends StatefulWidget {
  final bool enabled;
  final VoidCallback onStep;
  final Widget child;
  const _RepeatButton({required this.enabled, required this.onStep, required this.child});

  @override
  State<_RepeatButton> createState() => _RepeatButtonState();
}

class _RepeatButtonState extends State<_RepeatButton> {
  bool _holding = false;

  Future<void> _repeat() async {
    _holding = true;
    var delay = 260;
    while (_holding && mounted && widget.enabled) {
      widget.onStep();
      await Future.delayed(Duration(milliseconds: delay));
      delay = (delay * 0.82).clamp(50, 260).round();
    }
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: widget.enabled ? widget.onStep : null,
      onLongPressStart: widget.enabled ? (_) => _repeat() : null,
      onLongPressEnd: (_) => _holding = false,
      onLongPressCancel: () => _holding = false,
      child: widget.child,
    );
  }
}
