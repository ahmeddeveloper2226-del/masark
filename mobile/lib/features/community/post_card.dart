import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api/api_client.dart';
import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/social.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/chat.dart' show directionOf;
import '../../widgets/glass_card.dart';
import '../../widgets/subject_icon.dart';
import '../../widgets/tier_badge.dart';
import 'image_viewer.dart';

/// "5 min ago", "3 h", "2 d"...
String timeAgo(DateTime? t, S s) {
  if (t == null) return '';
  final d = DateTime.now().difference(t);
  if (d.inMinutes < 1) return s('com.just_now');
  if (d.inMinutes < 60) return s('com.min_ago', {'n': '${d.inMinutes}'});
  if (d.inHours < 24) return s('com.h_ago', {'n': '${d.inHours}'});
  if (d.inDays < 30) return s('com.d_ago', {'n': '${d.inDays}'});
  return '${t.day}/${t.month}/${t.year}';
}

const _avatarColors = [Color(0xFF14B8A2), Color(0xFF6366F1), Color(0xFFF59E0B), Color(0xFF0EA5E9), Color(0xFFEC4899),
  Color(0xFFA855F7), Color(0xFF65A30D), Color(0xFFF97316)];

/// Round initial with the author's rank medal on its corner.
class AuthorAvatar extends StatelessWidget {
  final String name, uid, tier;
  final double size;
  const AuthorAvatar({super.key, required this.name, required this.uid, this.tier = 'seed', this.size = 42});

  @override
  Widget build(BuildContext context) {
    final color = _avatarColors[uid.hashCode.abs() % _avatarColors.length];
    final initial = name.trim().isEmpty ? '?' : name.trim().characters.first.toUpperCase();
    return SizedBox(
      width: size + 4,
      height: size + 4,
      child: Stack(clipBehavior: Clip.none, children: [
        Container(
          width: size,
          height: size,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            gradient: LinearGradient(colors: [Color.lerp(color, Colors.white, 0.15)!, Color.lerp(color, Colors.black, 0.2)!]),
          ),
          alignment: Alignment.center,
          child: Text(initial,
              style: TextStyle(color: Colors.white, fontWeight: FontWeight.w800, fontSize: size * 0.42)),
        ),
        PositionedDirectional(end: -2, bottom: -2, child: TierBadge(tier: tier, size: size * 0.44)),
      ]),
    );
  }
}

Color subjectColorOf(String slug, List<CommunitySubject> subjects) {
  for (final x in subjects) {
    if (x.slug == slug) return Color(int.parse('FF${x.color.replaceAll('#', '')}', radix: 16));
  }
  return const Color(0xFF14B8A2);
}

/// summary | explanation | note | question
const kPostKinds = <String, IconData>{
  'summary': Icons.notes_rounded,
  'explanation': Icons.school_rounded,
  'note': Icons.sticky_note_2_outlined,
  'question': Icons.help_outline_rounded,
};

/// What a teacher said about a post: a recommendation, or a correction everybody sees.
class TeacherSays extends StatelessWidget {
  final CommunityPost post;
  final S s;
  const TeacherSays({super.key, required this.post, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    Widget box(IconData icon, Color fg, Color bg, String title, [String? text]) => Container(
          margin: const EdgeInsets.only(top: Sp.s3),
          padding: const EdgeInsets.all(Sp.s3),
          decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(14)),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Icon(icon, size: 20, color: fg),
            const SizedBox(width: Sp.s2),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(title, style: T.small(context).copyWith(color: fg, fontWeight: FontWeight.w800)),
                if (text != null) Text(text, textDirection: directionOf(text, context), style: T.body(context).copyWith(height: 1.6)),
              ]),
            ),
          ]),
        );
    final why = post.hiddenWhy;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      if (why != null)
        box(Icons.visibility_off_outlined, c.bad, c.badBg, s('com.hidden'), why == 'reports' ? s('com.hidden_reports') : (why.isEmpty ? null : why)),
      if (post.pickedBy != null)
        box(Icons.verified_rounded, c.good, c.goodBg, post.pickedBy!.isEmpty ? s('com.picked') : s('com.picked_by', {'name': post.pickedBy!})),
      if (post.correction != null)
        box(Icons.edit_note_rounded, c.accentStrong, c.recessed, s('com.correction', {'name': post.correctedBy ?? ''}), post.correction),
    ]);
  }
}

/// One post in the feed: author, subject, lesson, text preview, photos / PDFs, actions.
class PostCard extends ConsumerWidget {
  final CommunityPost post;
  final VoidCallback onOpen;
  final ValueChanged<CommunityPost> onChanged;
  final bool full; // the post page shows everything
  final ValueChanged<TopicSpace>? onTopic; // open the space of this topic
  const PostCard({super.key, required this.post, required this.onOpen, required this.onChanged, this.full = false, this.onTopic});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final subjects = ref.watch(communitySubjectsProvider).valueOrNull ?? const [];
    final color = subjectColorOf(post.subjectSlug, subjects);

    final body = Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Row(children: [
        AuthorAvatar(name: post.author.name, uid: post.author.uid, tier: post.author.tier),
        const SizedBox(width: Sp.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Flexible(
                child: Text(post.author.isMe ? s('com.lb_you') : post.author.name,
                    style: T.body(context).copyWith(fontWeight: FontWeight.w800), maxLines: 1,
                    overflow: TextOverflow.ellipsis),
              ),
              const SizedBox(width: 6),
              TierChip(tier: post.author.tier, s: s),
            ]),
            Text([timeAgo(post.createdAt, s), if (post.edited) s('com.edited')].join(' · '), style: T.tiny(context)),
          ]),
        ),
        if (post.weeklyWinner)
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
            decoration: BoxDecoration(
              gradient: const LinearGradient(colors: [Color(0xFFFDE68A), Color(0xFFF59E0B)]),
              borderRadius: BorderRadius.circular(Rd.pill),
            ),
            child: Row(mainAxisSize: MainAxisSize.min, children: [
              const Icon(Icons.emoji_events_rounded, size: 14, color: Color(0xFF7C2D12)),
              const SizedBox(width: 3),
              Text(s('com.winner'),
                  style: T.tiny(context).copyWith(color: const Color(0xFF7C2D12), fontWeight: FontWeight.w800)),
            ]),
          ),
      ]),
      const SizedBox(height: Sp.s3),
      // subject ribbon + kind + topic
      Wrap(spacing: 6, runSpacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
        Container(
          padding: const EdgeInsets.fromLTRB(6, 4, 10, 4),
          decoration: BoxDecoration(color: color.withAlpha(36), borderRadius: BorderRadius.circular(Rd.pill)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Container(
              width: 20,
              height: 20,
              decoration: BoxDecoration(color: color, shape: BoxShape.circle),
              alignment: Alignment.center,
              child: SubjectIcon(post.subjectSlug, size: 13, strokeWidth: 2.2),
            ),
            const SizedBox(width: 6),
            Text(post.subjectName, maxLines: 1, overflow: TextOverflow.ellipsis, style: T.tiny(context).copyWith(color: c.ink900, fontWeight: FontWeight.w800)),
          ]),
        ),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
          decoration: BoxDecoration(
              color: post.answered ? c.goodBg : c.recessed, borderRadius: BorderRadius.circular(Rd.pill)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Icon(post.answered ? Icons.check_circle_rounded : kPostKinds[post.kind] ?? Icons.notes_rounded,
                size: 14, color: post.answered ? c.good : c.accentStrong),
            const SizedBox(width: 4),
            Text(s(post.answered ? 'com.answered' : 'com.${kPostKinds.containsKey(post.kind) ? post.kind : 'summary'}'),
                style: T.tiny(context).copyWith(color: post.answered ? c.good : c.accentStrong, fontWeight: FontWeight.w800)),
          ]),
        ),
        if (post.topicName != null)
          InkWell(
            borderRadius: BorderRadius.circular(Rd.pill),
            onTap: onTopic == null ? null : () => onTopic!(TopicSpace(id: post.topicId!, name: post.topicName!)),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
              child: Text('# ${post.topicName!}',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: T.tiny(context).copyWith(color: c.ink700, fontWeight: FontWeight.w800)),
            ),
          ),
      ]),
      const SizedBox(height: Sp.s2),
      Text(post.lesson, textDirection: directionOf(post.lesson, context), style: T.h2(context).copyWith(height: 1.3)),
      if (post.text.isNotEmpty) ...[
        const SizedBox(height: Sp.s2),
        Text(
          post.text,
          textDirection: directionOf(post.text, context),
          style: T.body(context).copyWith(height: 1.75, color: c.ink700),
          maxLines: full ? null : 4,
          overflow: full ? null : TextOverflow.fade,
        ),
      ],
      if (post.images.isNotEmpty) ...[
        const SizedBox(height: Sp.s3),
        _ImageGrid(images: post.images, full: full),
      ],
      for (final pdf in post.pdfs) ...[
        const SizedBox(height: Sp.s2),
        PdfTile(att: pdf, s: s),
      ],
      TeacherSays(post: post, s: s),
      const SizedBox(height: Sp.s3),
      Divider(height: 1, color: c.border),
      const SizedBox(height: 4),
      PostActions(post: post, onChanged: onChanged, onComments: full ? null : onOpen),
    ]);

    return GlassCard(padding: const EdgeInsets.all(Sp.s4), onTap: full ? null : onOpen, child: body);
  }
}

class _ImageGrid extends StatelessWidget {
  final List<Attachment> images;
  final bool full;
  const _ImageGrid({required this.images, required this.full});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final shown = full ? images : images.take(4).toList();
    final extra = images.length - shown.length;
    void open(int i) => Navigator.of(context).push(PageRouteBuilder(
          opaque: false,
          barrierColor: Colors.black,
          pageBuilder: (_, __, ___) => ImageViewer(urls: [for (final a in images) ApiClient.fileUrl(a.url)], index: i),
          transitionsBuilder: (_, a, __, child) => FadeTransition(opacity: a, child: child),
        ));

    Widget tile(int i, {double? height}) => GestureDetector(
          onTap: () => open(i),
          child: Hero(
            tag: ApiClient.fileUrl(images[i].url),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(14),
              child: Container(
                height: height,
                color: c.recessed,
                child: Stack(fit: StackFit.expand, children: [
                  Image.network(
                    ApiClient.fileUrl(images[i].url),
                    fit: BoxFit.cover,
                    cacheWidth: 900,
                    loadingBuilder: (_, child, p) => p == null ? child : const SizedBox.shrink(),
                    errorBuilder: (_, __, ___) => Icon(Icons.broken_image_outlined, color: c.ink300),
                  ),
                  if (i == shown.length - 1 && extra > 0)
                    Container(
                      color: Colors.black.withAlpha(110),
                      alignment: Alignment.center,
                      child: Text('+$extra',
                          style: const TextStyle(color: Colors.white, fontSize: 26, fontWeight: FontWeight.w800)),
                    ),
                ]),
              ),
            ),
          ),
        );

    if (shown.length == 1) return tile(0, height: full ? 320 : 220);
    return GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: 6,
      crossAxisSpacing: 6,
      padding: EdgeInsets.zero,
      children: [for (int i = 0; i < shown.length; i++) tile(i)],
    );
  }
}

class PdfTile extends StatelessWidget {
  final Attachment att;
  final S s;
  const PdfTile({super.key, required this.att, required this.s});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final mb = att.size / (1024 * 1024);
    return Material(
      color: c.recessed,
      borderRadius: BorderRadius.circular(14),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () => launchUrl(Uri.parse(ApiClient.fileUrl(att.url)), mode: LaunchMode.externalApplication),
        child: Padding(
          padding: const EdgeInsets.all(Sp.s3),
          child: Row(children: [
            Container(
              width: 42,
              height: 42,
              decoration: BoxDecoration(color: const Color(0xFFE5484D), borderRadius: BorderRadius.circular(10)),
              alignment: Alignment.center,
              child: const Text('PDF', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w900, fontSize: 12)),
            ),
            const SizedBox(width: Sp.s3),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(att.name, style: T.body(context).copyWith(fontWeight: FontWeight.w700), maxLines: 1,
                    overflow: TextOverflow.ellipsis),
                Text('${mb < 0.1 ? '<0.1' : mb.toStringAsFixed(1)} MB · ${s('com.open_pdf')}', style: T.tiny(context)),
              ]),
            ),
            Icon(Icons.open_in_new_rounded, color: c.accentStrong, size: 20),
          ]),
        ),
      ),
    );
  }
}

/// Helpful · Comments · Vote, with instant (optimistic) feedback.
class PostActions extends ConsumerStatefulWidget {
  final CommunityPost post;
  final ValueChanged<CommunityPost> onChanged;
  final VoidCallback? onComments;
  const PostActions({super.key, required this.post, required this.onChanged, this.onComments});

  @override
  ConsumerState<PostActions> createState() => _PostActionsState();
}

class _PostActionsState extends ConsumerState<PostActions> {
  bool _busy = false;

  Future<void> _run(CommunityPost optimistic, Future<CommunityPost> Function() call) async {
    if (_busy) return;
    final before = widget.post;
    HapticFeedback.lightImpact();
    widget.onChanged(optimistic);
    _busy = true;
    try {
      widget.onChanged(await call());
    } on ApiException catch (e) {
      widget.onChanged(before);
      if (mounted) {
        final s = ref.read(stringsProvider);
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text(e.network ? s('common.offline') : (e.message == 'error' ? s('common.error') : e.message))));
      }
    } finally {
      _busy = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final p = widget.post;
    final social = ref.read(socialProvider);
    return Row(children: [
      _Action(
        icon: p.iFoundHelpful ? Icons.lightbulb_rounded : Icons.lightbulb_outline_rounded,
        label: '${s('com.helpful')}${p.helpfulCount > 0 ? ' · ${p.helpfulCount}' : ''}',
        active: p.iFoundHelpful,
        color: const Color(0xFFF59E0B),
        onTap: () => _run(
          p.copyWith(iFoundHelpful: !p.iFoundHelpful, helpfulCount: p.helpfulCount + (p.iFoundHelpful ? -1 : 1)),
          () async {
            final (on, n) = await social.toggleHelpful(p.id);
            return widget.post.copyWith(iFoundHelpful: on, helpfulCount: n);
          },
        ),
      ),
      _Action(
        icon: Icons.mode_comment_outlined,
        label: '${s(p.isQuestion ? 'com.answers' : 'com.comments')}${p.commentCount > 0 ? ' · ${p.commentCount}' : ''}',
        color: c.accentStrong,
        onTap: widget.onComments,
      ),
      if (p.isQuestion)
        const SizedBox.shrink() // the weekly vote is for summaries and explanations
      else if (!p.isMine)
        _Action(
          icon: p.iVoted ? Icons.emoji_events_rounded : Icons.emoji_events_outlined,
          label: p.votesThisWeek > 0 ? '${s(p.iVoted ? 'com.voted' : 'com.vote')} · ${p.votesThisWeek}' : s('com.vote'),
          active: p.iVoted,
          color: const Color(0xFFD97706),
          onTap: () => _run(
            p.copyWith(iVoted: !p.iVoted, votesThisWeek: p.votesThisWeek + (p.iVoted ? -1 : 1)),
            () async {
              final (on, n) = await social.vote(p.id);
              return widget.post.copyWith(iVoted: on, votesThisWeek: n);
            },
          ),
        )
      else if (p.votesThisWeek > 0)
        _Action(icon: Icons.emoji_events_rounded, label: s('com.votes', {'n': '${p.votesThisWeek}'}),
            color: const Color(0xFFD97706), active: true),
    ]);
  }
}

class _Action extends StatelessWidget {
  final IconData icon;
  final String label;
  final bool active;
  final Color color;
  final VoidCallback? onTap;
  const _Action({required this.icon, required this.label, required this.color, this.active = false, this.onTap});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 8),
          child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            AnimatedScale(
              scale: active ? 1.15 : 1,
              duration: Motion.base,
              curve: Motion.spring,
              child: Icon(icon, size: 20, color: active ? color : c.ink500),
            ),
            const SizedBox(width: 5),
            Flexible(
              child: Text(label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: T.small(context).copyWith(
                      color: active ? color : c.ink500, fontWeight: active ? FontWeight.w800 : FontWeight.w600)),
            ),
          ]),
        ),
      ),
    );
  }
}
