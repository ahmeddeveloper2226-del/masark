import 'package:flutter/material.dart';

import '../core/l10n/strings.dart';
import '../core/theme/app_theme.dart';

/// Look of each rank (seed -> legend): an icon on its own gradient.
class TierStyle {
  final IconData icon;
  final List<Color> colors;
  const TierStyle(this.icon, this.colors);

  static const _styles = {
    'seed': TierStyle(Icons.eco_rounded, [Color(0xFF34D399), Color(0xFF059669)]),
    'explorer': TierStyle(Icons.explore_rounded, [Color(0xFF38BDF8), Color(0xFF0369A1)]),
    'achiever': TierStyle(Icons.local_fire_department_rounded, [Color(0xFFFBBF24), Color(0xFFEA580C)]),
    'star': TierStyle(Icons.star_rounded, [Color(0xFFFDE047), Color(0xFFCA8A04)]),
    'expert': TierStyle(Icons.workspace_premium_rounded, [Color(0xFFC084FC), Color(0xFF7E22CE)]),
    'master': TierStyle(Icons.military_tech_rounded, [Color(0xFFF472B6), Color(0xFFBE185D)]),
    'legend': TierStyle(Icons.emoji_events_rounded, [Color(0xFFFDE68A), Color(0xFFF59E0B), Color(0xFFB45309)]),
  };

  static TierStyle of(String key) => _styles[key] ?? _styles['seed']!;
}

/// Round rank medal; [size] is the diameter.
class TierBadge extends StatelessWidget {
  final String tier;
  final double size;
  const TierBadge({super.key, required this.tier, this.size = 28});

  @override
  Widget build(BuildContext context) {
    final st = TierStyle.of(tier);
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: st.colors),
        border: Border.all(color: Colors.white.withAlpha(140), width: size > 40 ? 2 : 1),
        boxShadow: [BoxShadow(color: st.colors.last.withAlpha(90), blurRadius: size * 0.35, offset: Offset(0, size * 0.1))],
      ),
      child: Icon(st.icon, color: Colors.white, size: size * 0.58),
    );
  }
}

/// Medal + rank name ("Star"), e.g. under a name.
class TierChip extends StatelessWidget {
  final String tier;
  final S s;
  const TierChip({super.key, required this.tier, required this.s});

  @override
  Widget build(BuildContext context) {
    final st = TierStyle.of(tier);
    return Row(mainAxisSize: MainAxisSize.min, children: [
      TierBadge(tier: tier, size: 16),
      const SizedBox(width: 4),
      Text(s('tier.$tier'), style: T.tiny(context).copyWith(color: st.colors.last, fontWeight: FontWeight.w800)),
    ]);
  }
}
