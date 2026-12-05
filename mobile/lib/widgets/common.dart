import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import 'brand_button.dart';
import 'glass_card.dart';

/// Section title row used on every screen.
class SectionTitle extends StatelessWidget {
  final String text;
  final Widget? trailing;
  const SectionTitle(this.text, {super.key, this.trailing});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, Sp.s5, 4, Sp.s3),
      child: Row(
        children: [
          Expanded(child: Text(text, style: T.h2(context))),
          if (trailing != null) trailing!,
        ],
      ),
    );
  }
}

/// Friendly empty / error state card.
class StateCard extends StatelessWidget {
  final IconData icon;
  final String title;
  final String? text;
  final String? actionLabel;
  final VoidCallback? onAction;
  const StateCard({super.key, required this.icon, required this.title, this.text, this.actionLabel, this.onAction});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return GlassCard(
      child: Column(
        children: [
          Container(
            width: 64,
            height: 64,
            decoration: BoxDecoration(color: c.recessed, shape: BoxShape.circle),
            child: Icon(icon, size: 30, color: c.accentStrong),
          ),
          const SizedBox(height: Sp.s4),
          Text(title, style: T.h3(context), textAlign: TextAlign.center),
          if (text != null) ...[
            const SizedBox(height: Sp.s2),
            Text(text!, style: T.muted(context), textAlign: TextAlign.center),
          ],
          if (actionLabel != null && onAction != null) ...[
            const SizedBox(height: Sp.s4),
            BrandButton(label: actionLabel!, onPressed: onAction, block: false),
          ],
        ],
      ),
    );
  }
}
