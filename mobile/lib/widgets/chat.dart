import 'package:flutter/material.dart';

import '../core/api/api_client.dart';
import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import 'math_text.dart';

final _strong = RegExp(r'[A-Za-z\u0600-\u06FF]');

/// The direction of a piece of content (a question, an answer), whatever language the app is in:
/// an English question inside the Arabic app keeps its punctuation in the right place.
TextDirection directionOf(String text, BuildContext context) {
  final first = _strong.firstMatch(text)?.group(0);
  if (first == null) return Directionality.of(context);
  // a formula ("a = F/m") says nothing about the language: look for a whole word first
  final word = RegExp(r'[A-Za-z]{3,}|[\u0600-\u06FF]{2,}').firstMatch(text)?.group(0) ?? first;
  return word.codeUnitAt(0) >= 0x600 ? TextDirection.rtl : TextDirection.ltr;
}

/// AI text formatter (port of the website's renderRich): "## heading", "- bullet", **bold**, `formula`.
/// Plain Text widgets only, so model output can never inject anything.
class RichAiText extends StatelessWidget {
  final String text;
  final Color? color;
  final bool board; // a line that is only a `formula` is drawn as a line on a board
  final bool large; // an explanation to read slowly: bigger letters, more air between the lines
  const RichAiText(this.text, {super.key, this.color, this.board = false, this.large = false});

  List<InlineSpan> _inline(String line, TextStyle base) {
    final bold = base.copyWith(fontWeight: FontWeight.w800);
    final formula = bold.copyWith(letterSpacing: 0.2);
    final arabic = _strong.hasMatch(line) && RegExp(r'[\u0600-\u06FF]').hasMatch(line);
    final spans = <InlineSpan>[];
    var last = 0;
    for (final m in RegExp(r'\*\*(.+?)\*\*').allMatches(line)) {
      spans.addAll(textWithMath(line.substring(last, m.start), base, formula: formula, arabic: arabic));
      spans.add(TextSpan(children: textWithMath(m.group(1)!, bold, arabic: arabic), style: bold));
      last = m.end;
    }
    return spans..addAll(textWithMath(line.substring(last), base, formula: formula, arabic: arabic));
  }

  @override
  Widget build(BuildContext context) {
    final base = T.body(context).copyWith(color: color, fontSize: large ? 16.5 : null, height: large ? 1.85 : null);
    final title = T.h3(context).copyWith(color: color ?? context.c.accentStrong);
    final children = <Widget>[];
    final lines = text.split(RegExp(r'\r?\n'));
    for (int i = 0; i < lines.length; i++) {
      final line = lines[i].trimRight();
      if (board && _boardLine.hasMatch(line)) {
        final rows = <String>[];
        while (i < lines.length && _boardLine.hasMatch(lines[i])) {
          rows.add(lines[i++].trim().replaceAll('`', ''));
        }
        i--;
        children.add(_Board(rows));
        continue;
      }
      if (line.trim().isEmpty) {
        if (children.isNotEmpty) children.add(const SizedBox(height: 6));
        continue;
      }
      final heading = RegExp(r'^\s*#{1,4}\s+(.*)$').firstMatch(line);
      final bullet = RegExp(r'^\s*[-*•]\s+(.*)$').firstMatch(line);
      if (heading != null) {
        children.add(Padding(
          padding: const EdgeInsets.only(top: 6, bottom: 2),
          child: RichMath((st) => _inline(heading.group(1)!, st), style: title),
        ));
      } else if (bullet != null) {
        children.add(Padding(
          padding: const EdgeInsetsDirectional.only(start: 4, bottom: 2),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Padding(
              padding: const EdgeInsets.only(top: 9),
              child: Container(
                width: 6,
                height: 6,
                decoration: BoxDecoration(color: color ?? context.c.accent, shape: BoxShape.circle),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(child: RichMath((st) => _inline(bullet.group(1)!, st), style: base)),
          ]),
        ));
      } else {
        for (final (t, own) in liftFormulas(line)) {
          children.add(own ? _Board([t]) : RichMath((st) => _inline(t, st), style: base));
        }
      }
    }
    return Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: children);
  }
}

final _boardLine = RegExp(r'^\s*`[^`]+`\s*$');

/// Lines of working, written large and left to right like on the classroom board.
class _Board extends StatelessWidget {
  final List<String> rows;
  const _Board(this.rows);

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final arabic = rows.any((r) => RegExp(r'[\u0600-\u06FF]').hasMatch(r));
    return Directionality(
      textDirection: arabic ? TextDirection.rtl : TextDirection.ltr,
      child: Container(
        width: double.infinity,
        margin: const EdgeInsets.symmetric(vertical: 6),
        padding: const EdgeInsets.symmetric(horizontal: Sp.s3, vertical: 10),
        decoration: BoxDecoration(
            color: c.recessed,
            borderRadius: BorderRadius.circular(Rd.md),
            border: Border.all(color: c.border)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          for (final r in rows)
            Padding(
                padding: const EdgeInsets.symmetric(vertical: 3),
                child: BoardLine(r,
                    style: T.body(context).copyWith(fontSize: 17.5, fontWeight: FontWeight.w800, height: 1.5))),
        ]),
      ),
    );
  }
}

/// One message bubble. User = brand gradient on the end side; AI = glass on the start side.
class ChatBubble extends StatelessWidget {
  final String text;
  final bool fromUser;
  final Widget? footer;
  const ChatBubble({super.key, required this.text, required this.fromUser, this.footer});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final radius = BorderRadiusDirectional.only(
      topStart: const Radius.circular(20),
      topEnd: const Radius.circular(20),
      bottomStart: Radius.circular(fromUser ? 20 : 6),
      bottomEnd: Radius.circular(fromUser ? 6 : 20),
    );
    return Align(
      alignment: fromUser ? AlignmentDirectional.centerEnd : AlignmentDirectional.centerStart,
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.82),
        child: Container(
          margin: const EdgeInsets.only(bottom: Sp.s3),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            gradient: fromUser ? c.gradientBrand : null,
            color: fromUser ? null : c.card,
            borderRadius: radius,
            border: fromUser ? null : Border.all(color: c.border),
            boxShadow: fromUser ? c.shadowBrand : null,
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
            fromUser
                ? MathText(text, style: T.body(context).copyWith(color: Colors.white))
                : RichAiText(text, board: true),
            if (footer != null) ...[const SizedBox(height: Sp.s2), footer!],
          ]),
        ),
      ),
    );
  }
}

/// Three bouncing dots while the AI is thinking.
class TypingDots extends StatefulWidget {
  const TypingDots({super.key});

  @override
  State<TypingDots> createState() => _TypingDotsState();
}

class _TypingDotsState extends State<TypingDots> with SingleTickerProviderStateMixin {
  late final AnimationController _ac = AnimationController(vsync: this, duration: const Duration(milliseconds: 900))..repeat();

  @override
  void dispose() {
    _ac.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Align(
      alignment: AlignmentDirectional.centerStart,
      child: Container(
        margin: const EdgeInsets.only(bottom: Sp.s3),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        decoration: BoxDecoration(color: c.card, borderRadius: BorderRadius.circular(20), border: Border.all(color: c.border)),
        child: AnimatedBuilder(
          animation: _ac,
          builder: (_, __) => Row(mainAxisSize: MainAxisSize.min, children: [
            for (int i = 0; i < 3; i++)
              Transform.translate(
                offset: Offset(0, -4 * _bump((_ac.value - i * 0.18) % 1)),
                child: Container(
                  width: 8,
                  height: 8,
                  margin: const EdgeInsets.symmetric(horizontal: 3),
                  decoration: BoxDecoration(color: c.accent.withAlpha(200), shape: BoxShape.circle),
                ),
              ),
          ]),
        ),
      ),
    );
  }

  double _bump(double t) => t < 0.5 ? (t < 0.25 ? t * 4 : (0.5 - t) * 4) : 0;
}

/// Text box + round send button, pinned above the keyboard.
class ChatInput extends StatelessWidget {
  final TextEditingController controller;
  final String hint;
  final bool busy;
  final VoidCallback onSend;
  final int maxLength;
  final Widget? leading; // e.g. the voice button
  const ChatInput({
    super.key,
    required this.controller,
    required this.hint,
    required this.busy,
    required this.onSend,
    this.maxLength = 2000,
    this.leading,
  });

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
      if (leading != null) ...[leading!, const SizedBox(width: Sp.s2)],
      Expanded(
        child: TextField(
          controller: controller,
          minLines: 1,
          maxLines: 5,
          maxLength: maxLength,
          textInputAction: TextInputAction.newline,
          style: T.body(context),
          cursorColor: c.accent,
          decoration: InputDecoration(
            hintText: hint,
            hintStyle: T.muted(context).copyWith(color: c.ink300),
            counterText: '',
            filled: true,
            fillColor: c.card,
            contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(24), borderSide: BorderSide(color: c.border)),
            enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(24), borderSide: BorderSide(color: c.border)),
            focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(24), borderSide: BorderSide(color: c.accent, width: 1.5)),
          ),
        ),
      ),
      const SizedBox(width: Sp.s2),
      GestureDetector(
        onTap: busy ? null : onSend,
        child: AnimatedOpacity(
          duration: Motion.fast,
          opacity: busy ? 0.5 : 1,
          child: Container(
            width: 48,
            height: 48,
            decoration: BoxDecoration(gradient: c.gradientBrand, shape: BoxShape.circle, boxShadow: c.shadowBrand),
            child: busy
                ? const Padding(
                    padding: EdgeInsets.all(14),
                    child: CircularProgressIndicator(strokeWidth: 2.2, color: Colors.white),
                  )
                : Transform.flip(
                    flipX: Directionality.of(context) == TextDirection.rtl,
                    child: const Icon(Icons.send_rounded, color: Colors.white),
                  ),
          ),
        ),
      ),
    ]);
  }
}

/// Tappable suggestion chips above the input.
class SuggestionChips extends StatelessWidget {
  final List<String> items;
  final ValueChanged<String> onTap;
  const SuggestionChips({super.key, required this.items, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    if (items.isEmpty) return const SizedBox.shrink();
    return SizedBox(
      height: 40,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: items.length,
        separatorBuilder: (_, __) => const SizedBox(width: 8),
        itemBuilder: (_, i) => GestureDetector(
          onTap: () => onTap(items[i]),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
            decoration: BoxDecoration(
              color: c.recessed,
              borderRadius: BorderRadius.circular(Rd.pill),
              border: Border.all(color: c.border),
            ),
            child: Text(items[i], style: T.small(context).copyWith(color: c.accentStrong, fontWeight: FontWeight.w700)),
          ),
        ),
      ),
    );
  }
}

/// Message text for an API failure in a chat.
String chatErrorKey(Object e) {
  if (e is ApiException) {
    if (e.network) return 'common.offline';
    if (e.status == 429) return 'common.too_many';
    if (e.status == 409 && e.message.contains('enough papers')) return 'pap.day_limit';
    if (e.message.startsWith('photo limit')) return 'pq.limit';
    if (e.message.startsWith('photo rest')) return 'pq.rest';
    if (e.message.startsWith('photo unreadable')) return 'pap.err_unreadable';
    if (e.message.startsWith('Nothing to test yet')) return 'ex.no_topics';
    if (e.status == 503 || e.status == 502) return 'common.ai_error';
  }
  return 'common.error';
}
