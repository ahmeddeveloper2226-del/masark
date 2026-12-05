import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../state/providers.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/glass_card.dart';
import 'quotes.dart';

/// حفّزني: a verse or quote that changes every three minutes (or on demand), plus the student's progress.
class MotivateScreen extends ConsumerStatefulWidget {
  const MotivateScreen({super.key});

  @override
  ConsumerState<MotivateScreen> createState() => _MotivateScreenState();
}

class _MotivateScreenState extends ConsumerState<MotivateScreen> {
  static const _rotate = 180;
  int _index = randomQuoteIndex();
  int _left = _rotate;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      setState(() {
        _left -= 1;
        if (_left <= 0) _next();
      });
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  void _next() {
    _index = randomQuoteIndex(_index);
    _left = _rotate;
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final q = kQuotes[_index];
    final p = ref.watch(progressProvider).valueOrNull;

    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s7), children: [
          Row(children: [
            IconButton(icon: Icon(Icons.arrow_back_rounded, color: c.ink900), onPressed: () => Navigator.of(context).pop()),
            Expanded(child: Text(s('motivate.title'), style: T.h1(context))),
          ]),
          const SizedBox(height: Sp.s4),
          GlassCard(
            gradient: c.gradientBrand,
            padding: const EdgeInsets.fromLTRB(Sp.s5, Sp.s6, Sp.s5, Sp.s5),
            child: Column(children: [
              Icon(q.verse ? Icons.menu_book_rounded : Icons.format_quote_rounded, color: Colors.white.withAlpha(200), size: 32),
              const SizedBox(height: Sp.s4),
              AnimatedSwitcher(
                duration: Motion.slow,
                switchInCurve: Motion.easeOut,
                transitionBuilder: (child, a) => FadeTransition(
                  opacity: a,
                  child: SlideTransition(position: Tween(begin: const Offset(0, 0.08), end: Offset.zero).animate(a), child: child),
                ),
                child: Column(key: ValueKey(_index), children: [
                  Text(
                    q.text,
                    textAlign: TextAlign.center,
                    textDirection: TextDirection.rtl,
                    style: T.h2(context).copyWith(color: Colors.white, height: 1.8, fontWeight: q.verse ? FontWeight.w700 : FontWeight.w800),
                  ),
                  if (q.source != null) ...[
                    const SizedBox(height: Sp.s3),
                    Text(q.source!, style: T.small(context).copyWith(color: Colors.white.withAlpha(210))),
                  ],
                ]),
              ),
              const SizedBox(height: Sp.s5),
              Text(s('motivate.next_in', {'s': '$_left'}), style: T.tiny(context).copyWith(color: Colors.white.withAlpha(200))),
            ]),
          ),
          const SizedBox(height: Sp.s4),
          BrandButton(
            label: s('motivate.next'),
            icon: Icons.refresh_rounded,
            kind: BrandButtonKind.ghost,
            onPressed: () => setState(_next),
          ),
          if (p != null) ...[
            const SizedBox(height: Sp.s5),
            Row(children: [
              _Stat(value: '${p.completed}', label: s('motivate.done')),
              const SizedBox(width: Sp.s3),
              _Stat(value: '${p.remaining}', label: s('motivate.left')),
              const SizedBox(width: Sp.s3),
              _Stat(value: '${p.percent.round()}%', label: s('motivate.percent')),
            ]),
          ],
        ]),
      ),
    );
  }
}

class _Stat extends StatelessWidget {
  final String value, label;
  const _Stat({required this.value, required this.label});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Expanded(
      child: GlassCard(
        padding: const EdgeInsets.symmetric(vertical: Sp.s4),
        child: Column(children: [
          Text(value, style: T.h1(context).copyWith(color: c.accentStrong)),
          Text(label, style: T.small(context)),
        ]),
      ),
    );
  }
}
