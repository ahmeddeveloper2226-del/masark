import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_fonts/google_fonts.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import '../state/providers.dart';
import 'math_text.dart';

/// Plays an animation the server made (backend/app/services/animation/stage.py says what a program is). The dashboard has the
/// same player in dashboard/src/stage.ts: what changes here changes there.
class AnimationProgram {
  final double w, h, seconds;
  final List<({double t, String say})> steps;
  final List<_Item> _items;
  const AnimationProgram._(this.w, this.h, this.seconds, this.steps, this._items);

  /// null when there is no animation, or one this version of the app cannot read.
  static AnimationProgram? read(Object? json) {
    if (json is! Map || json['items'] is! List || json['v'] != 1) return null;
    try {
      return AnimationProgram._(_d(json['w']), _d(json['h']), _d(json['d']), [
        for (final s in json['steps'] as List) (t: _d(s['t']), say: '${s['say'] ?? ''}'),
      ], [
        for (final i in json['items'] as List) _Item(i as Map),
      ]);
    } catch (_) {
      return null; // an explanation is never lost because its drawing is broken
    }
  }
}

double _d(Object? v, [double other = 0]) => v is num ? v.toDouble() : other;

class _Item {
  final String kind, text;
  final String? fill, line;
  final Map<String, double> look = {};
  final Map<String, List<(double, double, String)>> moves = {};
  final Map<String, List<double>> loops = {};
  final List<Offset> pts;
  final bool dash, close, head, flip, bold;
  final int glow, lines;

  _Item(Map j)
      : kind = '${j['k']}',
        text = '${j['t'] ?? ''}',
        fill = j['f'] as String?,
        line = j['c'] as String?,
        pts = [for (final p in (j['pts'] as List? ?? const [])) Offset(_d(p[0]), _d(p[1]))],
        dash = _d(j['dash']) > 0,
        close = _d(j['close']) > 0,
        head = j['k'] == 'p' && _d(j['h']) > 0,
        flip = j['flip'] == true,
        bold = _d(j['b'], 1) > 0,
        glow = _d(j['g']).toInt(),
        lines = _d(j['ml'], 1).toInt() {
    j.forEach((k, v) {
      if (v is num) look['$k'] = v.toDouble();
    });
    (j['a'] as Map? ?? const {}).forEach((p, keys) => moves['$p'] = [for (final k in keys) (_d(k[0]), _d(k[1]), k.length > 2 ? '${k[2]}' : '')]);
    (j['l'] as Map? ?? const {}).forEach((p, v) => loops['$p'] = [for (final x in v) _d(x)]);
  }

  static const _rest = {'o': 1.0, 's': 1.0, 'd': 1.0};

  double at(String p, double t, double clock) {
    final keys = moves[p], loop = loops[p];
    var x = keys != null ? _on(keys, t) : (p == 'd' ? 1.0 : look[p] ?? _rest[p] ?? 0);
    if (loop != null) x += loop[0] * math.sin(2 * math.pi * (clock / loop[1] + loop[2]));
    return x;
  }

  static double _on(List<(double, double, String)> keys, double t) {
    if (t < keys.first.$1) return keys.first.$2;
    for (var i = keys.length - 1; i >= 0; i--) {
      if (t < keys[i].$1) continue;
      if (i == keys.length - 1) return keys[i].$2;
      final next = keys[i + 1];
      return keys[i].$2 + (next.$2 - keys[i].$2) * _ease(next.$3, (t - keys[i].$1) / (next.$1 - keys[i].$1));
    }
    return keys.first.$2;
  }

  static double _ease(String kind, double x) => switch (kind) {
        'l' => x,
        'o' => 1 - math.pow(1 - x, 3).toDouble(),
        'b' => 1 + 2.2 * math.pow(x - 1, 3) + 1.2 * math.pow(x - 1, 2),
        _ => x < 0.5 ? 4 * x * x * x : 1 - math.pow(-2 * x + 2, 3) / 2,
      };
}

const _colours = {
  'ink': Color(0xFFEAF6F4), 'soft': Color(0xFF7FA6A6), 'line': Color(0xFF16434C), 'panel': Color(0xFF0A2F38), 'night': Color(0xFF062A31), //
  'brand': Color(0xFF14B8A2), 'mint': Color(0xFF6FE9D6), 'sun': Color(0xFFFFC64D), 'rose': Color(0xFFFF7D8B), 'violet': Color(0xFFA78BFA), //
  'sky': Color(0xFF5CB8FF), 'good': Color(0xFF3DDC97), 'bad': Color(0xFFFF6B6F),
};
const _flat = {'line', 'panel', 'ink', 'soft', 'night'};
Color _colour(String? n) => _colours[n] ?? _colours['brand']!;

class AnimationPainter extends CustomPainter {
  final AnimationProgram p;
  final double t, clock;
  final Map<Object, TextPainter> words; // measured once
  AnimationPainter(this.p, this.t, this.clock, this.words);

  @override
  bool shouldRepaint(AnimationPainter old) => old.t != t || old.clock != clock || old.p != p;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.clipRect(Offset.zero & size);
    canvas.scale(size.width / p.w);
    final all = Rect.fromLTWH(0, 0, p.w, p.h);
    canvas.drawRect(
        all,
        Paint()
          ..shader = const LinearGradient(begin: Alignment.topLeft, end: Alignment(0.2, 1), colors: [Color(0xFF0B4650), Color(0xFF052229)]).createShader(all));
    for (final (at, r, c) in [(Offset(p.w * .12, p.h * .05), 130.0, const Color(0xFF14B8A2)), (Offset(p.w * .95, p.h), 150.0, const Color(0xFF7C62DC))]) {
      canvas.drawRect(all, Paint()..shader = RadialGradient(colors: [c.withValues(alpha: .26), c.withValues(alpha: 0)]).createShader(Rect.fromCircle(center: at, radius: r)));
    }
    final dot = Paint()..color = const Color(0x0DFFFFFF);
    for (var x = 12.0; x < p.w; x += 24) {
      for (var y = 11.0; y < p.h; y += 24) {
        canvas.drawRect(Rect.fromLTWH(x, y, 1.2, 1.2), dot);
      }
    }
    for (final it in p._items) {
      _item(canvas, it);
    }
    canvas.restore();
  }

  void _item(Canvas g, _Item it) {
    final o = it.at('o', t, clock).clamp(0.0, 1.0), s = it.at('s', t, clock);
    if (o < 0.004 || s <= 0) return;
    g.save();
    g.translate(it.at('x', t, clock), it.at('y', t, clock));
    final rt = it.at('rt', t, clock);
    if (rt != 0) g.rotate(rt * math.pi / 180);
    if (s != 1) g.scale(s);
    final light = MaskFilter.blur(BlurStyle.normal, it.glow == 2 ? 13 : 6);
    Paint ink(String? c) => Paint()..color = _colour(c).withValues(alpha: o);
    Paint stroke(String? c, double w) => ink(c)
      ..style = PaintingStyle.stroke
      ..strokeWidth = w
      ..strokeCap = it.look['cap'] == 0 ? StrokeCap.butt : StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    switch (it.kind) {
      case 'c' || 'r':
        final r = math.max(0.0, it.at('r', t, clock));
        final w = math.max(0.0, it.kind == 'c' ? r * 2 : it.at('w', t, clock)), h = math.max(0.0, it.kind == 'c' ? r * 2 : it.at('h', t, clock));
        final rect = Rect.fromCenter(center: Offset.zero, width: w, height: h);
        final shape = RRect.fromRectAndRadius(rect, Radius.circular(it.kind == 'c' ? r : math.min(it.look['q'] ?? 0, math.min(w, h) / 2)));
        if (it.fill != null) {
          if (it.glow > 0) g.drawRRect(shape, ink(it.fill)..maskFilter = light);
          final c = _colour(it.fill);
          g.drawRRect(
              shape,
              _flat.contains(it.fill)
                  ? ink(it.fill)
                  : (Paint()
                    ..shader = LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [
                      Color.lerp(c, Colors.white, .24)!.withValues(alpha: o),
                      Color.lerp(c, Colors.black, .16)!.withValues(alpha: o),
                    ]).createShader(rect)));
        }
        if (it.line != null && (it.look['sw'] ?? 0) > 0) g.drawRRect(shape, stroke(it.line, it.at('sw', t, clock)));
      case 'p':
        final path = Path()..addPolygon(it.pts, it.close || it.fill != null);
        if (it.fill != null) g.drawPath(path, ink(it.fill));
        final d = it.at('d', t, clock), sw = it.at('sw', t, clock);
        if (it.line == null || sw <= 0 || d <= 0.002) break;
        final (line, tip, angle) = _cut(it.close ? [...it.pts, it.pts.first] : it.pts, d);
        if (it.glow > 0) g.drawPath(line, stroke(it.line, sw)..maskFilter = light);
        g.drawPath(it.dash ? _dashed(line, sw) : line, stroke(it.line, sw));
        if (it.head) {
          final a = 5 + sw * 1.7;
          g.translate(tip.dx, tip.dy);
          g.rotate(angle);
          g.drawPath(Path()..addPolygon([Offset(sw * .9, 0), Offset(-a, -a * .72), Offset(-a * .6, 0), Offset(-a, a * .72)], true), ink(it.line));
        }
      case 't':
        final tp = words.putIfAbsent(it, () => _fit(it));
        if (it.flip) g.scale(-1, 1);
        final al = it.look['al'] ?? 0;
        final at = Offset(al == -1 ? 0 : (al == 1 ? -tp.width : -tp.width / 2), -tp.height / 2);
        if (o > 0.99) {
          tp.paint(g, at);
        } else {
          g.saveLayer((at & tp.size).inflate(16), Paint()..color = Colors.white.withValues(alpha: o));
          tp.paint(g, at);
          g.restore();
        }
      case 'flow':
        final all = _length(it.pts), n = it.look['n']!.toInt();
        for (var i = 0; i < n; i++) {
          final (_, tip, _) = _cut(it.pts, math.max(1e-4, (i / n + clock * it.look['sp']! / all) % 1));
          g.drawCircle(tip, it.look['r']! * 1.7, ink(it.line)..color = _colour(it.line).withValues(alpha: o * .3));
          g.drawCircle(tip, it.look['r']!, ink(it.line));
        }
      case 'wave':
        final wave = Path();
        for (var x = 0.0; x <= it.look['w']!; x += 3) {
          final y = -it.look['A']! * math.sin(2 * math.pi * (x - it.look['sp']! * clock) / it.look['L']!);
          x == 0 ? wave.moveTo(x, y) : wave.lineTo(x, y);
        }
        if (it.glow > 0) g.drawPath(wave, stroke(it.line, it.look['sw']!)..maskFilter = light);
        g.drawPath(wave, stroke(it.line, it.look['sw']!));
      case 'gas':
        final m = it.at('m', t, clock);
        for (var i = 0; i < it.look['n']!; i++) {
          g.drawCircle(_particle(it, i, m), it.look['r']!, ink(it.line));
        }
    }
    g.restore();
  }

  // ----------------------------------------------------------------- lines
  static double _length(List<Offset> pts) {
    var sum = 0.0;
    for (var i = 1; i < pts.length; i++) {
      sum += (pts[i] - pts[i - 1]).distance;
    }
    return sum;
  }

  /// The first part of a line, where it ends and which way it points there.
  static (Path, Offset, double) _cut(List<Offset> pts, double part) {
    var left = _length(pts) * math.min(1, part), angle = 0.0, tip = pts.first;
    final line = Path()..moveTo(tip.dx, tip.dy);
    for (var i = 1; i < pts.length; i++) {
      final step = pts[i] - pts[i - 1], len = step.distance;
      if (len > 0) angle = step.direction;
      tip = len >= left ? pts[i - 1] + step * (len > 0 ? left / len : 0) : pts[i];
      line.lineTo(tip.dx, tip.dy);
      if (len >= left) break;
      left -= len;
    }
    return (line, tip, angle);
  }

  static Path _dashed(Path line, double sw) {
    final out = Path();
    for (final m in line.computeMetrics()) {
      for (var x = 0.0; x < m.length; x += sw * 4.8) {
        out.addPath(m.extractPath(x, math.min(m.length, x + sw * 2.2)), Offset.zero);
      }
    }
    return out;
  }

  // ----------------------------------------------------------------- words
  static TextPainter _fit(_Item it) {
    final z0 = it.look['z'] ?? 14, wide = it.look['mw'] ?? 340, c = _colour(it.line);
    final rtl = RegExp('[\u0590-\u08FF]').hasMatch(it.text);
    for (var z = z0;; z -= .5) {
      final tp = TextPainter(
        textDirection: rtl ? TextDirection.rtl : TextDirection.ltr,
        textAlign: TextAlign.center,
        maxLines: it.lines,
        text: TextSpan(
            text: it.text,
            style: GoogleFonts.cairo(fontSize: z, height: 1.32, fontWeight: it.bold ? FontWeight.w800 : FontWeight.w600, color: c)
                .copyWith(shadows: it.glow > 0 ? [Shadow(color: c.withValues(alpha: .7), blurRadius: 12)] : null)),
      )..layout(maxWidth: it.lines == 1 ? double.infinity : wide);
      if (z <= z0 * .55 || (!tp.didExceedMaxLines && tp.width <= wide + .5)) return tp;
      tp.dispose();
    }
  }

  // ----------------------------------------------------------------- particles
  static double _seed(int i, int k) {
    final v = math.sin(i * 12.9898 + k * 78.233) * 43758.5453;
    return v - v.floorToDouble();
  }

  static double _bounce(double v) {
    final x = v % 2;
    return x > 1 ? 2 - x : x;
  }

  Offset _particle(_Item it, int i, double m) {
    final r = it.look['r']!, w = it.look['w']! - 2 * r - 6, h = it.look['h']! - 2 * r - 6;
    Offset state(int kind) => switch (kind) {
          0 => Offset((i % 6 - 2.5) * r * 2.25 + math.sin(clock * 9 + i * 2) * .9, h / 2 - (i ~/ 6) * r * 2.25 + math.cos(clock * 8 + i * 3) * .9),
          1 => Offset((i % 9 - 4) * (w / 8) * .98 + math.sin(clock * 1.7 + i * 1.9) * 5, h / 2 - (i ~/ 9) * r * 2.1 + math.cos(clock * 2.1 + i * 1.3) * 3),
          _ => Offset((_bounce(_seed(i, 1) * 2 + clock * (.35 + _seed(i, 2) * .5)) - .5) * w, (_bounce(_seed(i, 3) * 2 + clock * (.35 + _seed(i, 4) * .5)) - .5) * h),
        };
    final k = math.min(m, 1.999).floor();
    return Offset.lerp(state(k), state(k + 1), m - k)!;
  }
}

/// The animation with its sentence for every step. It starts when it is seen; any step can be played again with a tap.
class AnimationCard extends ConsumerStatefulWidget {
  final AnimationProgram program;
  const AnimationCard(this.program, {super.key});

  @override
  ConsumerState<AnimationCard> createState() => _AnimationCardState();
}

class _AnimationCardState extends ConsumerState<AnimationCard> with SingleTickerProviderStateMixin {
  static const _after = 6; // seconds that things still sway after the end
  late final Ticker _ticker = createTicker(_tick);
  final _words = <Object, TextPainter>{};
  final _time = ValueNotifier<(double, double)>((0, 0)); // the program, and what never stands still
  Duration _last = Duration.zero;
  ScrollPosition? _scroll;
  int _step = 0;
  bool _ended = false, _seen = false;

  AnimationProgram get p => widget.program;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final scroll = Scrollable.maybeOf(context)?.position;
    if (scroll != _scroll) {
      _scroll?.removeListener(_look);
      _scroll = scroll?..addListener(_look);
    }
    WidgetsBinding.instance.addPostFrameCallback((_) => _look());
  }

  @override
  void didUpdateWidget(AnimationCard old) {
    super.didUpdateWidget(old);
    if (old.program == p) return;
    _clear();
    _time.value = (0, 0);
    _step = 0;
    _ended = false;
  }

  void _clear() {
    for (final w in _words.values) {
      w.dispose();
    }
    _words.clear();
  }

  @override
  void dispose() {
    _scroll?.removeListener(_look);
    _ticker.dispose();
    _time.dispose();
    _clear();
    super.dispose();
  }

  /// Is most of it on the screen? Then it starts, once; out of sight it stops.
  void _look() {
    if (!mounted) return;
    final box = context.findRenderObject();
    if (box is! RenderBox || !box.hasSize || !box.attached) return;
    final top = box.localToGlobal(Offset.zero).dy, height = box.size.height, screen = MediaQuery.sizeOf(context).height;
    final shown = math.min(top + height, screen) - math.max(top, 0);
    if (shown < height * .3) {
      if (_ticker.isActive) setState(_ticker.stop);
    } else if (!_seen && shown > height * .6) {
      _seen = true;
      if (MediaQuery.disableAnimationsOf(context)) {
        _time.value = (p.seconds, 0);
        setState(() {
          _step = p.steps.length - 1;
          _ended = true;
        });
      } else {
        _play();
      }
    }
  }

  void _play() {
    _last = Duration.zero;
    setState(() {
      if (!_ticker.isActive) _ticker.start();
    });
  }

  void _tick(Duration at) {
    final dt = math.min(.1, (at - _last).inMicroseconds / 1e6);
    _last = at;
    final (t0, c0) = _time.value;
    final t = t0 + dt;
    _time.value = (t, c0 + dt);
    final step = p.steps.lastIndexWhere((s) => s.t <= t + .001), ended = t >= p.seconds;
    if (step != _step || ended != _ended) {
      setState(() {
        _step = math.max(0, step);
        _ended = ended;
      });
    }
    if (t >= p.seconds + _after) setState(_ticker.stop);
  }

  void _go(int i) {
    _time.value = (p.steps[i].t, _time.value.$2);
    _ended = false;
    _step = i;
    if (_ticker.isActive) _ticker.stop();
    _play();
  }

  void _press() {
    if (_ended) return _go(0);
    _ticker.isActive ? setState(_ticker.stop) : _play();
  }

  @override
  Widget build(BuildContext context) {
    return AnimationFrame(
      say: [for (final x in p.steps) x.say],
      step: _step,
      playing: _ticker.isActive && !_ended,
      ended: _ended,
      onPress: _press,
      onStep: _go,
      stage: GestureDetector(
        onTap: _press,
        child: AspectRatio(
          aspectRatio: p.w / p.h,
          child: RepaintBoundary(
            child: ValueListenableBuilder(
              valueListenable: _time,
              builder: (_, v, __) => CustomPaint(painter: AnimationPainter(p, v.$1 > 0 ? v.$1 : (p.steps.length > 1 ? p.steps[1].t : p.seconds) - 0.05, v.$2, _words), size: Size.infinite),
            ),
          ),
        ),
      ),
    );
  }
}

/// What stands around every animation: the button, one line for every step, and the sentence of this step.
class AnimationFrame extends ConsumerWidget {
  final List<String> say;
  final int step;
  final bool playing, ended;
  final VoidCallback? onPress; // null: it cannot play here, only its sentences are left
  final void Function(int) onStep;
  final Widget? stage;
  const AnimationFrame({super.key, required this.say, required this.step, required this.playing, required this.ended, required this.onPress, required this.onStep, required this.stage});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final rtl = RegExp('[\u0600-\u06FF]{2}').hasMatch(say.join());
    final style = T.body(context).copyWith(color: _colours['ink'], fontSize: 15.5, height: 1.65, fontWeight: FontWeight.w600);
    return Container(
      margin: const EdgeInsets.symmetric(vertical: Sp.s3),
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(color: const Color(0xFF052A31), borderRadius: BorderRadius.circular(Rd.md)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
        if (stage != null) Semantics(image: true, label: say.where((x) => x.isNotEmpty).join(' '), child: stage),
        if (onPress != null) Row(children: [
          IconButton(
              onPressed: onPress,
              tooltip: s(ended ? 'an.again' : (playing ? 'an.pause' : 'an.play')),
              color: _colours['mint'],
              icon: Icon(ended ? Icons.replay_rounded : (playing ? Icons.pause_rounded : Icons.play_arrow_rounded))),
          if (say.length > 1)
            for (int i = 0; i < say.length; i++)
              Expanded(
                child: Semantics(
                  button: true,
                  label: s('an.step', {'n': '${i + 1}'}),
                  child: GestureDetector(
                    behavior: HitTestBehavior.opaque,
                    onTap: () => onStep(i),
                    child: Padding(
                      padding: const EdgeInsetsDirectional.only(end: 6, top: 20, bottom: 20),
                      child: AnimatedContainer(
                        duration: Motion.base,
                        height: 6,
                        decoration: BoxDecoration(
                            color: i == step ? _colours['sun'] : (i < step ? _colours['brand'] : const Color(0xFF1D5560)),
                            borderRadius: BorderRadius.circular(Rd.pill)),
                      ),
                    ),
                  ),
                ),
              ),
          const SizedBox(width: Sp.s3),
        ]),
        if (say.any((x) => x.isNotEmpty))
          Padding(
            padding: EdgeInsets.fromLTRB(Sp.s4, onPress == null ? Sp.s4 : 0, Sp.s4, Sp.s4),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 52),
              child: AnimatedSwitcher(
                duration: Motion.base,
                layoutBuilder: (now, old) => Stack(alignment: AlignmentDirectional.topStart, children: [...old, if (now != null) now]),
                child: SizedBox(
                  key: ValueKey(step),
                  width: double.infinity,
                  child: MathText(onPress == null ? say.join('\n') : (step < say.length ? say[step] : ''), textDirection: rtl ? TextDirection.rtl : TextDirection.ltr, style: style),
                ),
              ),
            ),
          ),
      ]),
    );
  }
}
