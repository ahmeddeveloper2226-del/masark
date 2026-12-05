import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/social.dart';
import '../../state/providers.dart';
import '../../state/social_providers.dart';
import '../../widgets/entrance.dart';
import 'community_rules.dart';
import 'post_card.dart';

/// One post in full: text, all photos / PDFs, actions and the comments.
/// Pops with the updated post (or null when it was deleted) so the feed stays in sync.
class PostDetailScreen extends ConsumerStatefulWidget {
  final CommunityPost post;
  const PostDetailScreen({super.key, required this.post});

  @override
  ConsumerState<PostDetailScreen> createState() => _PostDetailScreenState();
}

class _PostDetailScreenState extends ConsumerState<PostDetailScreen> {
  late CommunityPost _post = widget.post;
  final _comment = TextEditingController();
  bool _sending = false;
  bool _deleted = false;

  @override
  void initState() {
    super.initState();
    // fresh counts (someone may have voted / commented since the feed loaded)
    ref.read(socialProvider).getPost(widget.post.id).then((p) {
      if (mounted) setState(() => _post = p);
    }).catchError((_) {});
  }

  @override
  void dispose() {
    _comment.dispose();
    super.dispose();
  }

  void _toast(String text) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));

  Future<void> _send() async {
    final s = ref.read(stringsProvider);
    final text = _comment.text.trim();
    if (text.isEmpty || _sending) return;
    if (!await ensureCommunityRules(context, ref)) return;
    setState(() => _sending = true);
    try {
      final list = await ref.read(socialProvider).addComment(_post.id, text);
      _comment.clear();
      if (mounted) setState(() => _post = _post.copyWith(commentCount: list.length));
    } catch (e) {
      _toast(e is ApiException && e.network ? s('common.offline') : s('common.error'));
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  /// Asks, then blocks [uid]: their posts and comments disappear (both ways).
  Future<bool> _block(String uid) async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('com.block')),
        content: Text(s('com.block_confirm')),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('com.block'))),
        ],
      ),
    );
    if (ok != true) return false;
    try {
      await ref.read(socialProvider).block(uid);
      ref.invalidate(postCommentsProvider(_post.id));
      _toast(s('com.blocked'));
      return true;
    } catch (_) {
      _toast(s('common.error'));
      return false;
    }
  }

  Future<void> _menu(String action) async {
    final s = ref.read(stringsProvider);
    if (action == 'report') {
      try {
        await ref.read(socialProvider).report(_post.id, '');
        _toast(s('com.reported'));
      } catch (_) {
        _toast(s('common.error'));
      }
    } else if (action == 'block') {
      if (await _block(_post.author.uid) && mounted) {
        _deleted = true; // gone from this student's feed
        Navigator.of(context).pop();
      }
    } else if (action == 'delete') {
      final ok = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text(s('com.delete')),
          content: Text(s('com.delete_confirm')),
          actions: [
            TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
            TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('common.delete'))),
          ],
        ),
      );
      if (ok != true) return;
      try {
        await ref.read(socialProvider).deletePost(_post.id);
        _deleted = true;
        if (mounted) Navigator.of(context).pop();
      } catch (_) {
        _toast(s('common.error'));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final comments = ref.watch(postCommentsProvider(_post.id));

    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) Navigator.of(context).pop(_deleted ? null : _post);
      },
      child: Scaffold(
        body: SafeArea(
          child: Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(Sp.s2, Sp.s2, Sp.s2, 0),
              child: Row(children: [
                IconButton(
                  icon: Icon(Icons.arrow_back_rounded, color: c.ink900),
                  onPressed: () => Navigator.of(context).pop(_deleted ? null : _post),
                ),
                Expanded(child: Text(_post.subjectName, style: T.h3(context))),
                PopupMenuButton<String>(
                  icon: Icon(Icons.more_vert_rounded, color: c.ink700),
                  onSelected: _menu,
                  itemBuilder: (_) => [
                    if (_post.isMine)
                      PopupMenuItem(value: 'delete', child: Text(s('com.delete')))
                    else ...[
                      PopupMenuItem(value: 'report', child: Text(s('com.report'))),
                      PopupMenuItem(value: 'block', child: Text(s('com.block'))),
                    ],
                  ],
                ),
              ]),
            ),
            Expanded(
              child: ListView(
                padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s4),
                children: [
                  PostCard(post: _post, full: true, onOpen: () {}, onChanged: (p) => setState(() => _post = p)),
                  const SizedBox(height: Sp.s4),
                  Text(s('com.comments'), style: T.h3(context)),
                  const SizedBox(height: Sp.s2),
                  ...comments.when(
                    loading: () => [
                      const Padding(padding: EdgeInsets.all(Sp.s4), child: Center(child: CircularProgressIndicator()))
                    ],
                    error: (_, __) => [Text(s('common.error'), style: T.small(context))],
                    data: (list) => list.isEmpty
                        ? [
                            Padding(
                                padding: const EdgeInsets.symmetric(vertical: Sp.s3),
                                child: Text(s('com.no_comments'), style: T.muted(context)))
                          ]
                        : [
                            for (int i = 0; i < list.length; i++)
                              Entrance(
                                key: ValueKey(list[i].id),
                                index: i,
                                child: _CommentTile(
                                  comment: list[i],
                                  onBlock: list[i].isMine || list[i].authorUid.isEmpty
                                      ? null
                                      : () => _block(list[i].authorUid),
                                  canDelete: list[i].isMine || _post.isMine,
                                  onDelete: () async {
                                    await ref.read(socialProvider).deleteComment(_post.id, list[i].id);
                                    if (mounted) {
                                      setState(() => _post = _post.copyWith(commentCount: _post.commentCount - 1));
                                    }
                                  },
                                ),
                              ),
                          ],
                  ),
                ],
              ),
            ),
            Container(
              padding: const EdgeInsets.fromLTRB(Sp.s3, Sp.s2, Sp.s3, Sp.s2),
              decoration: BoxDecoration(color: c.card, border: Border(top: BorderSide(color: c.border))),
              child: Row(children: [
                Expanded(
                  child: TextField(
                    controller: _comment,
                    minLines: 1,
                    maxLines: 4,
                    textInputAction: TextInputAction.send,
                    onSubmitted: (_) => _send(),
                    decoration: InputDecoration(hintText: s('com.write_comment'), isDense: true),
                  ),
                ),
                const SizedBox(width: Sp.s2),
                IconButton.filled(
                  onPressed: _sending ? null : _send,
                  icon: _sending
                      ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                      : const Icon(Icons.send_rounded),
                ),
              ]),
            ),
          ]),
        ),
      ),
    );
  }
}

class _CommentTile extends ConsumerWidget {
  final PostComment comment;
  final bool canDelete;
  final VoidCallback onDelete;
  final VoidCallback? onBlock; // someone else's comment: long-press to block its author
  const _CommentTile({required this.comment, required this.canDelete, required this.onDelete, this.onBlock});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    return GestureDetector(
      onLongPress: onBlock == null
          ? null
          : () => showModalBottomSheet<void>(
                context: context,
                builder: (ctx) => SafeArea(
                  child: ListTile(
                    leading: const Icon(Icons.block_rounded),
                    title: Text(s('com.block')),
                    onTap: () {
                      Navigator.of(ctx).pop();
                      onBlock!();
                    },
                  ),
                ),
              ),
      child: Padding(
        padding: const EdgeInsets.only(bottom: Sp.s2),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          AuthorAvatar(
              name: comment.authorName,
              uid: comment.authorUid.isEmpty ? comment.authorName : comment.authorUid,
              size: 32),
          const SizedBox(width: Sp.s2),
          Expanded(
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: Sp.s3, vertical: Sp.s2),
              decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(16)),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Expanded(
                    child: Text(comment.isMine ? s('com.lb_you') : comment.authorName,
                        style: T.small(context).copyWith(fontWeight: FontWeight.w800, color: c.ink900)),
                  ),
                  Text(timeAgo(comment.createdAt, s), style: T.tiny(context)),
                  if (canDelete)
                    GestureDetector(
                      onTap: onDelete,
                      child: Padding(
                        padding: const EdgeInsetsDirectional.only(start: 6),
                        child: Icon(Icons.close_rounded, size: 16, color: c.ink300),
                      ),
                    ),
                ]),
                const SizedBox(height: 2),
                Text(comment.text, style: T.body(context).copyWith(height: 1.55)),
              ]),
            ),
          ),
        ]),
      ),
    );
  }
}

/// Small helper used by the feed: opens a post and applies what changed on return.
Future<void> openPost(BuildContext context, WidgetRef ref, CommunityPost post) async {
  final result = await Navigator.of(context).push<CommunityPost?>(
    MaterialPageRoute(builder: (_) => PostDetailScreen(post: post)),
  );
  final feed = ref.read(feedProvider.notifier);
  if (result == null) {
    feed.remove(post.id);
  } else {
    feed.replace(result);
  }
}
