import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';

/// Rounded bottom-sheet shell with the grab handle, keyboard-aware (same look as the add-lecture sheet).
/// [scroll] = false lets the child manage its own scrolling (e.g. a chat that fills the sheet).
class SheetShell extends StatelessWidget {
  final Widget child;
  final bool scroll;
  final double? height;
  const SheetShell({super.key, required this.child, this.scroll = true, this.height});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final handle = Center(
      child: Container(
        width: 44,
        height: 5,
        decoration: BoxDecoration(color: c.border, borderRadius: BorderRadius.circular(Rd.pill)),
      ),
    );
    final content = scroll
        ? SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(Sp.s5, Sp.s3, Sp.s5, Sp.s5),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
              handle,
              const SizedBox(height: Sp.s4),
              child,
            ]),
          )
        : Padding(
            padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s3, Sp.s4, Sp.s3),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              handle,
              const SizedBox(height: Sp.s3),
              Expanded(child: child),
            ]),
          );
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: Container(
        height: height,
        decoration: BoxDecoration(
          color: c.bg,
          borderRadius: const BorderRadius.vertical(top: Radius.circular(Rd.lg)),
          border: Border.all(color: c.border),
        ),
        child: SafeArea(top: false, child: content),
      ),
    );
  }
}

/// Title row used at the top of tool sheets: icon bubble + title + subtitle + close button.
class SheetHeader extends StatelessWidget {
  final IconData icon;
  final String title;
  final String? subtitle;
  final List<Widget> actions;
  const SheetHeader({super.key, required this.icon, required this.title, this.subtitle, this.actions = const []});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Row(children: [
      Container(
        width: 42,
        height: 42,
        decoration: BoxDecoration(gradient: c.gradientBrand, shape: BoxShape.circle, boxShadow: c.shadowBrand),
        child: Icon(icon, color: Colors.white, size: 22),
      ),
      const SizedBox(width: Sp.s3),
      Expanded(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(title, style: T.h3(context)),
          if (subtitle != null && subtitle!.isNotEmpty)
            Text(subtitle!, style: T.small(context), maxLines: 1, overflow: TextOverflow.ellipsis),
        ]),
      ),
      ...actions,
      IconButton(
        icon: Icon(Icons.close_rounded, color: c.ink500),
        onPressed: () => Navigator.of(context).maybePop(),
      ),
    ]);
  }
}
