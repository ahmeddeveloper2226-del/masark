import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../core/config.dart';
import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import '../state/providers.dart';
import 'animation.dart';

/// An animation in three dimensions: what the player on the server (backend/app/stage) needs to play it. A better picture there
/// reaches every phone without a new version of the app.
class StageFilm {
  final String kind;
  final Map<String, dynamic> params;
  final List<String> say;
  const StageFilm._(this.kind, this.params, this.say);

  static StageFilm? read(Object? json) {
    if (json is! Map || json['v'] != 3 || json['params'] is! Map || json['say'] is! List) return null;
    return StageFilm._('${json['kind']}', Map<String, dynamic>.from(json['params'] as Map), [for (final x in json['say'] as List) '$x']);
  }

  String get json => jsonEncode({'kind': kind, 'params': params, 'say': say});
}

/// One page of the player. Starting it takes a second, so it is kept warm and handed from card to card: there is never more than one
/// on the screen, however many animations a lesson has.
class StagePlayer {
  final WebViewController web;
  void Function(Map<String, dynamic>)? onTold;
  bool here = false;
  StagePlayer._(this.web);

  static StagePlayer? _spare;
  static _Stage3dCardState? _owner;
  static final _cards = <_Stage3dCardState>{};

  /// This card needs it no longer: the one that is on the screen may have it.
  static void _release(_Stage3dCardState card) {
    if (_owner != card) return;
    _owner = null;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      for (final c in [..._cards]) {
        c._look();
      }
    });
    WidgetsBinding.instance.scheduleFrame();
  }

  static StagePlayer take(void Function(Map<String, dynamic>) onTold) {
    final warm = _spare;
    _spare = null;
    if (warm != null) return warm..onTold = onTold;
    final p = StagePlayer._(WebViewController());
    p.onTold = onTold;
    final page = Uri.parse(AppConfig.apiBaseUrl).replace(path: '/stage/player', query: null);
    p.web
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0xFF062A31))
      ..addJavaScriptChannel('MasarkStage', onMessageReceived: (m) {
        final Object? j;
        try {
          j = jsonDecode(m.message);
        } catch (_) {
          return;
        }
        if (j is! Map<String, dynamic>) return;
        if (j['hello'] == true) p.here = true;
        p.onTold?.call(j);
      })
      ..setNavigationDelegate(NavigationDelegate(
        onNavigationRequest: (r) => r.url.startsWith(page.toString()) ? NavigationDecision.navigate : NavigationDecision.prevent,
        onWebResourceError: (e) {
          if (e.isForMainFrame == true) p.onTold?.call({'fail': e.description});
        },
        onHttpError: (e) {
          if (e.request?.uri.path == page.path) p.onTold?.call({'fail': 'http ${e.response?.statusCode}'});
        },
      ))
      ..loadRequest(page);
    return p;
  }

  void call(String name, [Object? value]) => web.runJavaScript('window.masark && window.masark.$name(${jsonEncode(value)})').catchError((_) {});

  /// A moment later, when its old place on the screen is really gone.
  void giveBack({bool broken = false}) {
    onTold = null;
    if (broken) return;
    call('pause');
    Timer(const Duration(milliseconds: 120), () => _spare ??= this);
  }
}

/// The animation with its sentence for every step. It starts when it is seen; a tap stops it, a finger to the side walks around it.
class Stage3dCard extends ConsumerStatefulWidget {
  final StageFilm film;
  const Stage3dCard(this.film, {super.key});

  @override
  ConsumerState<Stage3dCard> createState() => _Stage3dCardState();
}

class _Stage3dCardState extends ConsumerState<Stage3dCard> {
  StagePlayer? _player;
  ScrollPosition? _scroll;
  Timer? _late, _wait;
  Uint8List? _picture; // what was seen last, while another card has the player
  int _step = 0;
  bool _ready = false, _playing = false, _ended = false, _seen = false, _broken = false;
  double _yaw = 0;

  StageFilm get f => widget.film;

  @override
  void initState() {
    super.initState();
    StagePlayer._cards.add(this);
  }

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
  void didUpdateWidget(Stage3dCard old) {
    super.didUpdateWidget(old);
    if (old.film.json == f.json) return;
    _step = 0;
    _ended = _playing = _seen = _ready = false;
    _picture = null;
    if (_player?.here ?? false) _player!('load', f.json);
    WidgetsBinding.instance.addPostFrameCallback((_) => _look());
  }

  @override
  void dispose() {
    _scroll?.removeListener(_look);
    _late?.cancel();
    _wait?.cancel();
    _player?.giveBack(broken: _broken);
    StagePlayer._cards.remove(this);
    StagePlayer._release(this);
    super.dispose();
  }

  double _top() => (context.findRenderObject() as RenderBox).localToGlobal(Offset.zero).dy;

  double _shown() {
    final box = context.findRenderObject();
    if (box is! RenderBox || !box.hasSize || !box.attached) return 0;
    final top = box.localToGlobal(Offset.zero).dy, height = math.min(box.size.height, box.size.width * 23 / 36);
    return (math.min(top + height, MediaQuery.sizeOf(context).height) - math.max(top, 0)) / height;
  }

  void _look() {
    if (!mounted || _broken) return;
    final shown = _shown(), other = StagePlayer._owner;
    if (shown < .3) {
      if (_playing) _player?.call('pause');
      return;
    }
    // of two on the screen the upper one plays first, and the next may have the player when it is done
    if (shown > .6 && _player == null && other != this && (other == null || other._shown() < .55 || (!_seen && (other._ended || (!other._seen && _top() < other._top()))))) _take();
    if (shown > .6 && _ready && !_seen) _begin();
  }

  void _take() {
    StagePlayer._owner?._leave();
    StagePlayer._owner = this;
    _wait?.cancel();
    _wait = Timer(const Duration(milliseconds: 180), () {
      if (!mounted || StagePlayer._owner != this) return;
      final StagePlayer p;
      try {
        p = StagePlayer.take(_told);
      } catch (_) {
        return _fail(); // a phone without a web view reads the sentences
      }
      setState(() => _player = p);
      if (p.here) p('load', f.json);
      _late?.cancel();
      var waited = 0; // seconds in which the phone was awake: a phone that stands still while it starts the web view is not late
      _late = Timer.periodic(const Duration(seconds: 1), (_) {
        if (mounted && !_ready && ++waited >= 30) _fail();
      });
    });
  }

  /// Another card is looked at now.
  void _leave() {
    if (StagePlayer._owner == this) StagePlayer._owner = null;
    _wait?.cancel();
    _late?.cancel();
    final p = _player;
    if (p == null) return;
    p.giveBack();
    if (mounted) {
      setState(() {
        _player = null;
        _ready = _playing = false;
      });
    }
  }

  void _fail() {
    _late?.cancel();
    final p = _player;
    setState(() {
      _broken = true;
      _player = null;
    });
    p?.giveBack(broken: true);
    StagePlayer._release(this);
  }

  void _told(Map<String, dynamic> m) {
    if (!mounted) return;
    if (m['fail'] != null || m['lost'] == true) return _fail();
    if (m['hello'] == true) _player?.call('load', f.json);
    if (m['ready'] == true) {
      _late?.cancel();
      setState(() => _ready = true);
      if (_seen) {
        final steps = m['steps'] as List? ?? const [];
        if (_ended) {
          _player?.call('end');
        } else if (_step < steps.length) {
          _player?.call('seek', (steps[_step] as num) + 0.01);
        }
      }
      _look();
    }
    if (m['step'] is num && _ready && (m['step'] as num) != _step) setState(() => _step = (m['step'] as num).toInt());
    if (m['playing'] is bool) {
      setState(() {
        _playing = m['playing'] as bool;
        _ended = m['ended'] == true;
      });
      if (!_playing) _player?.call('shot');
    }
    if (m['shot'] is String) {
      final data = m['shot'] as String;
      _picture = base64Decode(data.substring(data.indexOf(',') + 1));
    }
  }

  void _begin() {
    _seen = true;
    _player?.call(MediaQuery.disableAnimationsOf(context) ? 'end' : 'play');
  }

  void _press() {
    if (_player == null) return _take();
    if (!_ready) return;
    _seen = true;
    _player!(_playing ? 'pause' : 'play');
  }

  void _go(int i) {
    if (!_ready) return;
    _seen = true;
    _ended = false;
    _player!('step', i);
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    if (_broken && f.say.every((x) => x.isEmpty)) return const SizedBox.shrink();
    return AnimationFrame(
      say: f.say,
      step: _step,
      playing: _playing,
      ended: _ended,
      onPress: _broken ? null : _press,
      onStep: _go,
      stage: _broken
          ? null
          : AspectRatio(
              aspectRatio: 36 / 23,
              child: GestureDetector(
                behavior: HitTestBehavior.opaque,
                onTap: _press,
                onHorizontalDragStart: (_) => _yaw = 0,
                onHorizontalDragUpdate: (d) {
                  _yaw -= d.delta.dx * .35;
                  _player?.call('turn', [_yaw, 0]);
                },
                child: Stack(fit: StackFit.expand, children: [
                  const ColoredBox(color: Color(0xFF062A31)),
                  if (_picture != null) Image.memory(_picture!, fit: BoxFit.cover, gaplessPlayback: true),
                  if (_player != null)
                    AnimatedOpacity(opacity: _ready ? 1 : 0, duration: Motion.base, child: IgnorePointer(child: WebViewWidget(controller: _player!.web))),
                  if (!_ready)
                    Center(
                      child: _player == null
                          ? const Icon(Icons.play_circle_fill_rounded, size: 56, color: Color(0xCCFFFFFF))
                          : Column(mainAxisSize: MainAxisSize.min, children: [
                              const SizedBox(width: 26, height: 26, child: CircularProgressIndicator(strokeWidth: 3, color: Color(0xFF6FE9D6))),
                              const SizedBox(height: Sp.s3),
                              Text(s('an.loading'), style: T.small(context).copyWith(color: const Color(0xFFEAF6F4))),
                            ]),
                    ),
                ]),
              ),
            ),
    );
  }
}
