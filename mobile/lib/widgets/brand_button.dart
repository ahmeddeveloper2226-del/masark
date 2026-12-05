import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import 'pressable.dart';

enum BrandButtonKind { primary, ghost, outline, danger }

/// .btn / .btn-primary / .btn-ghost / .btn-outline from the website: pill, gradient, soft glow.
class BrandButton extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool loading;
  final BrandButtonKind kind;
  final bool block;
  final bool small;

  const BrandButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon,
    this.loading = false,
    this.kind = BrandButtonKind.primary,
    this.block = true,
    this.small = false,
  });

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final enabled = onPressed != null && !loading;

    Color fg;
    BoxDecoration deco;
    switch (kind) {
      case BrandButtonKind.primary:
        fg = Colors.white;
        deco = BoxDecoration(
          gradient: c.gradientBrand,
          borderRadius: BorderRadius.circular(Rd.pill),
          boxShadow: c.shadowBrand,
        );
        break;
      case BrandButtonKind.ghost:
        fg = c.ink900;
        deco = BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.pill));
        break;
      case BrandButtonKind.outline:
        fg = c.accentStrong;
        deco = BoxDecoration(
          color: Colors.transparent,
          borderRadius: BorderRadius.circular(Rd.pill),
          border: Border.all(color: c.border, width: 1.5),
        );
        break;
      case BrandButtonKind.danger:
        fg = c.bad;
        deco = BoxDecoration(color: c.badBg, borderRadius: BorderRadius.circular(Rd.pill));
        break;
    }

    final textStyle = (small ? T.small(context) : T.h3(context)).copyWith(color: fg, fontWeight: FontWeight.w700);
    final content = Row(
      mainAxisSize: block ? MainAxisSize.max : MainAxisSize.min,
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        if (loading)
          SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2.2, color: fg))
        else ...[
          if (icon != null) ...[Icon(icon, size: small ? 16 : 20, color: fg), const SizedBox(width: Sp.s2)],
          Flexible(child: Text(label, style: textStyle, overflow: TextOverflow.ellipsis, maxLines: 1)),
        ],
      ],
    );

    return Opacity(
      opacity: onPressed == null && !loading ? 0.5 : 1,
      child: PressableScale(
        onTap: enabled ? onPressed : null,
        child: Container(
          height: small ? 38 : 50,
          padding: EdgeInsets.symmetric(horizontal: small ? 16 : 22),
          decoration: deco,
          child: content,
        ),
      ),
    );
  }
}
