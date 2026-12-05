import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import 'glass_card.dart';

/// Splits [items] into one list per subject, keeping the order the subjects first appear in
/// (the backend sorts by urgency, so the most urgent subject comes first).
List<List<E>> groupBySubject<E>(Iterable<E> items, String Function(E) subjectKey) {
  final groups = <String, List<E>>{};
  for (final it in items) {
    groups.putIfAbsent(subjectKey(it), () => <E>[]).add(it);
  }
  return groups.values.toList();
}

/// One card per subject: a coloured header (dot, name, count) and its rows underneath,
/// separated by hairlines. Tapping the header folds the rows away.
class SubjectGroupCard extends StatefulWidget {
  final String name;
  final Color color;
  final String? count; // e.g. "3 left"
  final List<Widget> children;
  final bool initiallyOpen;

  const SubjectGroupCard({
    super.key,
    required this.name,
    required this.color,
    required this.children,
    this.count,
    this.initiallyOpen = true,
  });

  @override
  State<SubjectGroupCard> createState() => _SubjectGroupCardState();
}

class _SubjectGroupCardState extends State<SubjectGroupCard> {
  late bool _open = widget.initiallyOpen;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final color = widget.color;
    return GlassCard(
      padding: EdgeInsets.zero,
      radius: 24,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        InkWell(
          onTap: () => setState(() => _open = !_open),
          child: Container(
            padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s3, Sp.s3, Sp.s3),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: AlignmentDirectional.centerStart,
                end: AlignmentDirectional.centerEnd,
                colors: [color.withAlpha(46), color.withAlpha(0)],
              ),
            ),
            child: Row(children: [
              Container(
                width: 12,
                height: 12,
                decoration: BoxDecoration(
                  color: color,
                  shape: BoxShape.circle,
                  boxShadow: [BoxShadow(color: color.withAlpha(110), blurRadius: 8)],
                ),
              ),
              const SizedBox(width: Sp.s2),
              Expanded(
                child: Text(widget.name, style: T.h3(context), maxLines: 1, overflow: TextOverflow.ellipsis),
              ),
              if (widget.count != null)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                  decoration: BoxDecoration(color: color.withAlpha(34), borderRadius: BorderRadius.circular(Rd.pill)),
                  child: Text(widget.count!,
                      style: T.tiny(context).copyWith(color: c.ink900, fontWeight: FontWeight.w800)),
                ),
              const SizedBox(width: 4),
              AnimatedRotation(
                turns: _open ? 0 : -0.25,
                duration: Motion.base,
                curve: Motion.easeOut,
                child: Icon(Icons.expand_more_rounded, color: c.ink500),
              ),
            ]),
          ),
        ),
        AnimatedSize(
          duration: Motion.base,
          curve: Motion.easeOut,
          alignment: Alignment.topCenter,
          child: _open
              ? Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  for (int i = 0; i < widget.children.length; i++) ...[
                    if (i > 0) Divider(height: 1, thickness: 1, indent: Sp.s4, endIndent: Sp.s4, color: c.border),
                    widget.children[i],
                  ],
                ])
              : const SizedBox(width: double.infinity),
        ),
      ]),
    );
  }
}
