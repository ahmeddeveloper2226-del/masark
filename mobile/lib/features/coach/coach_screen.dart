import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/l10n/strings.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../data/models/models.dart';
import '../../state/providers.dart';
import '../../state/study_help_providers.dart';
import '../../widgets/visual.dart';
import '../../widgets/brand_button.dart';
import '../../widgets/chat.dart';
import '../../widgets/masark_chip.dart';
import '../../widgets/sheet.dart';
import '../../widgets/skeleton_box.dart';

/// The AI tab: (1) the study coach, which sees the student's real subjects/lectures/plan and never
/// writes its own timetable (it sends the student to the real planner), (2) a tutor per subject.
class CoachScreen extends ConsumerStatefulWidget {
  const CoachScreen({super.key});

  @override
  ConsumerState<CoachScreen> createState() => _CoachScreenState();
}

class _CoachScreenState extends ConsumerState<CoachScreen> {
  int _mode = 0; // 0 coach, 1 subject
  final _input = TextEditingController();
  final _scroll = ScrollController();

  // coach chat
  List<ChatMsg>? _coach; // null until the saved history is loaded
  List<String> _suggestions = const [];
  // subject chats, per subject slug
  final Map<String, List<ChatMsg>> _subjectChats = {};
  String? _slug;
  bool _busy = false;

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _toBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(_scroll.position.maxScrollExtent, duration: Motion.base, curve: Motion.easeOut);
      }
    });
  }

  List<ChatMsg> get _messages => _mode == 0 ? (_coach ?? const []) : (_subjectChats[_slug] ?? const []);

  Future<void> _send([String? preset]) async {
    final s = ref.read(stringsProvider);
    final text = (preset ?? _input.text).trim();
    if (text.isEmpty || _busy) return;
    if (_mode == 1 && _slug == null) return;
    _input.clear();
    final mode = _mode, slug = _slug;
    setState(() {
      _busy = true;
      if (mode == 0) {
        _coach = [...?_coach, ChatMsg('user', text)];
      } else {
        _subjectChats[slug!] = [...?_subjectChats[slug], ChatMsg('user', text)];
      }
    });
    _toBottom();
    try {
      final reply = mode == 0
          ? await ref.read(actionsProvider).coachSend(text)
          : ChatMsg('model', await ref.read(actionsProvider).subjectAsk(slug!, text));
      if (!mounted) return;
      setState(() {
        if (mode == 0) {
          _coach = [...?_coach, reply];
        } else {
          _subjectChats[slug!] = [...?_subjectChats[slug], reply];
        }
      });
    } catch (e) {
      if (!mounted) return;
      // take the message back out so it can be re-sent
      setState(() {
        if (mode == 0) {
          _coach = [...?_coach]..removeLast();
        } else {
          _subjectChats[slug!] = [...?_subjectChats[slug]]..removeLast();
        }
      });
      _input.text = text;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s(chatErrorKey(e)))));
    } finally {
      if (mounted) setState(() => _busy = false);
      _toBottom();
    }
  }

  /// A photo of one question: it goes into the subject's chat as text, and the tutor gives the first push.
  Future<void> _photo() async {
    final s = ref.read(stringsProvider);
    final slug = _slug;
    if (_busy || slug == null) return;
    final from = await showModalBottomSheet<ImageSource>(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (ctx) => SheetShell(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
          SheetHeader(icon: Icons.photo_camera_rounded, title: s('pq.title'), subtitle: s('pq.text')),
          const SizedBox(height: Sp.s4),
          BrandButton(label: s('pap.camera'), icon: Icons.photo_camera_rounded, onPressed: () => Navigator.of(ctx).pop(ImageSource.camera)),
          const SizedBox(height: Sp.s2),
          BrandButton(
              label: s('com.add_photos'),
              icon: Icons.photo_library_rounded,
              kind: BrandButtonKind.ghost,
              onPressed: () => Navigator.of(ctx).pop(ImageSource.gallery)),
        ]),
      ),
    );
    if (from == null) return;
    try {
      final file = await ImagePicker().pickImage(source: from, maxWidth: 2000, maxHeight: 2000, imageQuality: 88);
      if (file == null || !mounted) return;
      setState(() => _busy = true);
      _toBottom();
      final (question, answer) = await ref.read(studyHelpProvider).photoQuestion(file.path, slug);
      if (!mounted) return;
      setState(() => _subjectChats[slug] = [...?_subjectChats[slug], ChatMsg('user', question), ChatMsg('model', answer)]);
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s(chatErrorKey(e)))));
    } finally {
      if (mounted) setState(() => _busy = false);
      _toBottom();
    }
  }

  /// Replies of this visit and the last one before it get their animation; a long old chat does not draw itself all over again.
  final _fresh = Set<ChatMsg>.identity();
  bool _draws(int i, ChatMsg m) {
    if (m.fromUser || m.action != null || m.content.length < 160) return false;
    if (i == _messages.length - 1) _fresh.add(m);
    return _fresh.contains(m);
  }

  Future<void> _reset() async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s('coach.reset')),
        content: Text(s('coach.reset_confirm')),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: Text(s('common.cancel'))),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(s('common.confirm'))),
        ],
      ),
    );
    if (ok != true) return;
    try {
      if (_mode == 0) {
        await ref.read(actionsProvider).coachReset();
        setState(() => _coach = []);
      } else if (_slug != null) {
        await ref.read(actionsProvider).subjectChatReset(_slug!);
        setState(() => _subjectChats[_slug!] = []);
      }
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s(chatErrorKey(e)))));
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;

    // "Ask the coach" from a subject page opens that subject's chat
    ref.listen<String?>(coachSubjectRequestProvider, (_, slug) {
      if (slug == null) return;
      setState(() {
        _mode = 1;
        _slug = slug;
      });
      ref.read(coachSubjectRequestProvider.notifier).state = null;
    });

    // load the saved coach chat once
    if (_coach == null) {
      final h = ref.watch(coachHistoryProvider);
      if (h.hasError && _coach == null) {
        // offline or failing: still let the student chat
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted && _coach == null) setState(() => _coach = []);
        });
      } else if (h.valueOrNull != null && _coach == null) {
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted && _coach == null) {
            setState(() {
              _coach = h.valueOrNull!.messages;
              _suggestions = h.valueOrNull!.suggestions;
            });
            _toBottom();
          }
        });
      }
    }

    final subjects = ref.watch(subjectsProvider).valueOrNull ?? const <Subject>[];
    if (_mode == 1 && _slug == null && subjects.isNotEmpty) {
      _slug = subjects.first.slug;
    }
    if (_mode == 1 && _slug != null && !_subjectChats.containsKey(_slug)) {
      final h = ref.watch(subjectChatProvider(_slug!));
      final slug = _slug!;
      if (h.hasValue || h.hasError) {
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted && !_subjectChats.containsKey(slug)) {
            setState(() => _subjectChats[slug] = h.valueOrNull?.messages ?? []);
            _toBottom();
          }
        });
      }
    }

    final loading = _mode == 0 ? _coach == null : (_slug != null && !_subjectChats.containsKey(_slug));
    final named = subjects.where((e) => e.slug == _slug);
    final subjectName = named.isEmpty ? '' : named.first.name;
    final bottomPad = MediaQuery.of(context).padding.bottom;

    return SafeArea(
      bottom: false,
      child: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s4, Sp.s2, 0),
          child: Row(children: [
            Expanded(child: Text(s('coach.title'), style: T.h1(context))),
            IconButton(
              tooltip: s('coach.reset'),
              onPressed: _busy || _messages.isEmpty ? null : _reset,
              icon: Icon(Icons.restart_alt_rounded, color: c.ink500),
            ),
          ]),
        ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: Sp.s2),
          child: _Segmented(
            labels: [s('coach.tab_coach'), s('coach.tab_subject')],
            icons: const [Icons.auto_awesome, Icons.school_rounded],
            index: _mode,
            onChanged: (i) => setState(() => _mode = i),
          ),
        ),
        if (_mode == 1)
          SizedBox(
            height: 48,
            child: subjects.isEmpty
                ? Center(child: Text(s('coach.no_subjects'), style: T.small(context)))
                : ListView.separated(
                    padding: const EdgeInsets.symmetric(horizontal: Sp.s4, vertical: 4),
                    scrollDirection: Axis.horizontal,
                    itemCount: subjects.length,
                    separatorBuilder: (_, __) => const SizedBox(width: 8),
                    itemBuilder: (_, i) => MasarkChip(
                      label: subjects[i].name,
                      dot: Color(hexToArgb(subjects[i].color)),
                      selected: subjects[i].slug == _slug,
                      onTap: () => setState(() => _slug = subjects[i].slug),
                    ),
                  ),
          ),
        Expanded(
          child: loading
              ? const Padding(
                  padding: EdgeInsets.all(Sp.s4),
                  child: Column(children: [
                    SkeletonBox(height: 70, radius: 20),
                    SizedBox(height: Sp.s3),
                    SkeletonBox(height: 50, radius: 20),
                  ]),
                )
              : ListView(
                  controller: _scroll,
                  padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s3, Sp.s4, Sp.s3),
                  children: [
                    ChatBubble(
                      fromUser: false,
                      text: _mode == 0 ? s('coach.intro') : s('coach.subject_intro', {'subject': subjectName}),
                    ),
                    for (final (i, m) in _messages.indexed) ...[
                      ChatBubble(
                        text: m.content,
                        fromUser: m.fromUser,
                        footer: m.action == 'plan'
                            ? BrandButton(
                                label: s('coach.open_plan'),
                                icon: Icons.event_note_rounded,
                                small: true,
                                block: false,
                                onPressed: () => ref.read(tabRequestProvider.notifier).state = 2,
                              )
                            : null,
                      ),
                      if (_draws(i, m)) VisualFor(m.content, subject: _mode == 1 ? _slug ?? '' : '', margin: const EdgeInsets.only(bottom: Sp.s4)),
                    ],
                    if (_busy) const TypingDots(),
                    if (_mode == 1 && _messages.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(top: Sp.s2),
                        child: Text(s('coach.disclaimer'), style: T.tiny(context), textAlign: TextAlign.center),
                      ),
                  ],
                ),
        ),
        Padding(
          padding: EdgeInsets.fromLTRB(Sp.s4, 0, Sp.s4, bottomPad + Sp.s2),
          child: Column(children: [
            if (_mode == 0 && !_busy && (_coach?.length ?? 0) < 2) ...[
              SuggestionChips(items: _suggestions.isEmpty ? _defaultSuggestions(s) : _suggestions, onTap: _send),
              const SizedBox(height: Sp.s2),
            ],
            ChatInput(
              controller: _input,
              hint: s('coach.input_hint'),
              busy: _busy,
              onSend: _send,
              leading: _mode == 1 && _slug != null
                  ? IconButton(
                      tooltip: s('pq.title'),
                      onPressed: _busy ? null : _photo,
                      icon: Icon(Icons.photo_camera_rounded, color: c.accentStrong))
                  : null,
            ),
          ]),
        ),
      ]),
    );
  }

  List<String> _defaultSuggestions(S s) => s.isAr
      ? const ['أذاكر إيه دلوقتي؟', 'أنا متراكم عليا محاضرات، ساعدني', 'اعملي خطة للأسبوع', 'مش عارف أركز']
      : const ['What should I study now?', "I'm behind on my lectures, help me", 'Build me a plan for this week', "I can't focus"];
}

class _Segmented extends StatelessWidget {
  final List<String> labels;
  final List<IconData> icons;
  final int index;
  final ValueChanged<int> onChanged;
  const _Segmented({required this.labels, required this.icons, required this.index, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return Container(
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(color: c.recessed, borderRadius: BorderRadius.circular(Rd.pill), border: Border.all(color: c.border)),
      child: Row(children: [
        for (int i = 0; i < labels.length; i++)
          Expanded(
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTap: () => onChanged(i),
              child: AnimatedContainer(
                duration: Motion.base,
                curve: Motion.easeOut,
                padding: const EdgeInsets.symmetric(vertical: 9),
                decoration: BoxDecoration(
                  gradient: i == index ? c.gradientBrand : null,
                  borderRadius: BorderRadius.circular(Rd.pill),
                  boxShadow: i == index ? c.shadowBrand : null,
                ),
                child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                  Icon(icons[i], size: 16, color: i == index ? Colors.white : c.ink500),
                  const SizedBox(width: 6),
                  Flexible(
                    child: Text(labels[i],
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: T.small(context).copyWith(color: i == index ? Colors.white : c.ink700, fontWeight: FontWeight.w800)),
                  ),
                ]),
              ),
            ),
          ),
      ]),
    );
  }
}
