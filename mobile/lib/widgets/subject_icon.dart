import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';

/// The website's subject icons (frontend/assets/js/subject-meta.js), the same 24x24 line drawings,
/// so a subject looks identical on the website and in the app.
const Map<String, String> _kSubjectIcons = {
  'arabic':
      '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a6.8 6.8 0 0 0 10.5 10.5z"/><path d="m17 3.5.8 1.8 1.8.8-1.8.8-.8 1.8-.8-1.8-1.8-.8 1.8-.8z"/>',
  'english': '<path d="M4 5h16v11H9l-5 4z"/><path d="m8.5 13 2-5 2 5M9.3 11.4h2.4M15 9h2M15 12h1"/>',
  'french': '<path d="M12 2v3M10 22l1.6-10h.8L14 22M8.5 22h7M10.6 12 9 8h6l-1.6 4M11 5h2M7.5 17h9"/>',
  'math':
      '<rect x="4" y="3" width="16" height="18" rx="3"/><path d="M8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16h.01M12 16h.01M16 16h.01"/>',
  'physics':
      '<circle cx="12" cy="12" r="1.6"/><ellipse cx="12" cy="12" rx="10" ry="4"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(120 12 12)"/>',
  'chemistry': '<path d="M9 3h6M10 3v6l-5.6 9.6A2 2 0 0 0 6.1 21.5h11.8a2 2 0 0 0 1.7-2.9L14 9V3"/><path d="M7.4 15h9.2"/>',
  'biology': '<path d="M5 19C5 10 10 5 20 4c0 10-5 15-14 15z"/><path d="M5 19c3-5 6-8 10-10"/>',
  'geology': '<path d="m3 20 6-11 4 6 2-3 6 8z"/><path d="m7.5 12.5 1.5 1.2 1.5-1.2"/>',
  'history': '<path d="M3 9 12 4l9 5zM5.5 9v9M9.8 9v9M14.2 9v9M18.5 9v9M3 21h18"/>',
  'geography': '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3.2 3 3.2 15 0 18M12 3c-3.2 3-3.2 15 0 18"/>',
  'philosophy': '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
  'psychology':
      '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.5-4 3.3-6 6.5-6s6 2 6.5 6"/><circle cx="17" cy="9" r="2.5"/><path d="M17 14c2.5 0 4.2 1.7 4.5 5"/>',
  'economics': '<path d="M4 20V11M10 20V4M16 20v-7M22 20H2"/><path d="m13 8 3-3 3 3"/>',
  'religion': '<path d="M12 2c1 2.2 3 3 3 6H9c0-3 2-3.8 3-6zM6 22V13a6 6 0 0 1 12 0v9M4 22h16M12 22v-5"/>',
  '_default': '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h11"/>',
};

String _hex(Color c) => '#${(c.toARGB32() & 0xFFFFFF).toRadixString(16).padLeft(6, '0')}';

/// One subject icon in [color], as a line drawing ([strokeWidth] in the 24-unit drawing).
class SubjectIcon extends StatelessWidget {
  final String slug;
  final double size;
  final Color color;
  final double strokeWidth;
  const SubjectIcon(this.slug, {super.key, this.size = 24, this.color = Colors.white, this.strokeWidth = 1.8});

  @override
  Widget build(BuildContext context) {
    final body = _kSubjectIcons[slug] ?? _kSubjectIcons['_default']!;
    final svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="${_hex(color)}" '
        'stroke-opacity="${color.a.toStringAsFixed(3)}" stroke-width="$strokeWidth" stroke-linecap="round" '
        'stroke-linejoin="round">$body</svg>';
    return SvgPicture.string(svg, width: size, height: size);
  }
}
