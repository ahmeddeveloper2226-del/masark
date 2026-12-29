import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import '../state/providers.dart';
import 'animation.dart';
import 'stage3d.dart';

/// What the server needs to choose an animation: the explanation itself, and where it stands.
typedef VisualOf = ({String text, String subject, String? lang, String? session});

/// A [StageFilm], or an [AnimationProgram] for what has only a flat picture; null = this explanation has nothing to draw. It never fails: a drawing is an extra, the words are there anyway.
final visualProvider = FutureProvider.autoDispose.family<Object?, VisualOf>((ref, v) async {
  final keep = ref.keepAlive(); // scrolling away and back does not ask again
  try {
    final j = await ref.read(apiProvider).post('/visuals', body: {
      'text': v.text.length > 12000 ? v.text.substring(0, 12000) : v.text,
      'subject': v.subject,
      'stage': 3,
      if (v.lang != null) 'lang': v.lang,
      if (v.session != null) 'session': v.session,
    });
    final a = (j as Map)['animation'];
    return StageFilm.read(a) ?? AnimationProgram.read(a);
  } catch (_) {
    keep.close(); // the next time it is on the screen it tries again
    return null;
  }
});

/// The animation of an explanation, under it. While it is being chosen one quiet line says so.
class VisualFor extends ConsumerWidget {
  final String text, subject;
  final String? lang, session;
  final EdgeInsetsGeometry margin;
  const VisualFor(this.text,
      {super.key, this.subject = '', this.lang, this.session, this.margin = const EdgeInsets.symmetric(vertical: Sp.s4)});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final got = ref.watch(visualProvider((text: text, subject: subject, lang: lang, session: session)));
    final s = ref.watch(stringsProvider), c = context.c;
    if (got.isLoading) {
      return Padding(
        padding: margin,
        child: Row(children: [
          Icon(Icons.auto_awesome_motion_rounded, size: 18, color: c.accentStrong),
          const SizedBox(width: Sp.s2),
          Expanded(child: Text(s('an.drawing'), style: T.small(context).copyWith(color: c.accentStrong))),
        ]),
      );
    }
    final program = got.valueOrNull;
    if (program == null) return const SizedBox.shrink();
    return Padding(padding: margin, child: program is StageFilm ? Stage3dCard(program) : AnimationCard(program as AnimationProgram));
  }
}
