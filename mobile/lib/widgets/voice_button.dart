import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:record/record.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import '../state/providers.dart';
import '../state/study_help_providers.dart';
import 'chat.dart' show chatErrorKey;

/// Answer out loud: tap to record, tap again to stop. The text lands in the answer box, where the
/// student can fix it before sending. The recording itself is deleted.
class VoiceButton extends ConsumerStatefulWidget {
  final TextEditingController controller;
  final String subjectSlug, subjectName; // help it hear the subject's words
  final VoidCallback? onSpoken;
  const VoiceButton({super.key, required this.controller, this.subjectSlug = '', this.subjectName = '', this.onSpoken});

  @override
  ConsumerState<VoiceButton> createState() => _VoiceButtonState();
}

class _VoiceButtonState extends ConsumerState<VoiceButton> {
  static const _maxSeconds = 120;
  AudioRecorder? _rec;
  Timer? _tick;
  int _seconds = 0;
  bool _starting = false, _recording = false, _working = false;

  @override
  void dispose() {
    _tick?.cancel();
    final rec = _rec;
    if (rec != null) unawaited(_drop(rec));
    super.dispose();
  }

  /// The screen was closed while recording: stop and throw the recording away.
  static Future<void> _drop(AudioRecorder rec) async {
    try {
      await rec.cancel();
    } catch (_) {}
    try {
      await rec.dispose();
    } catch (_) {}
  }

  void _say(String key) {
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(ref.read(stringsProvider)(key))));
    }
  }

  Future<void> _start() async {
    if (_starting) return;
    _starting = true;
    try {
      final rec = _rec ??= AudioRecorder();
      if (!await rec.hasPermission()) return _say('voice.denied');
      if (!mounted) return;
      final path = '${Directory.systemTemp.path}/answer_${DateTime.now().millisecondsSinceEpoch}.m4a';
      await rec.start(
          const RecordConfig(encoder: AudioEncoder.aacLc, bitRate: 48000, sampleRate: 16000, numChannels: 1),
          path: path);
    } catch (_) {
      return _say('voice.failed');
    } finally {
      _starting = false;
    }
    if (!mounted) return;
    HapticFeedback.mediumImpact();
    setState(() {
      _recording = true;
      _seconds = 0;
    });
    _tick = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      setState(() => _seconds++);
      if (_seconds >= _maxSeconds) _stop();
    });
  }

  Future<void> _stop() async {
    if (!_recording) return;
    _tick?.cancel();
    setState(() {
      _recording = false;
      _working = true;
    });
    final s = ref.read(stringsProvider);
    String? path;
    try {
      path = await _rec?.stop();
      if (path == null) return _say('voice.failed');
      if (_seconds < 1) return _say('voice.empty');
      // a language lesson may be answered in either language: let the server hear which one
      final lang = const ['english', 'french', 'english_plus'].contains(widget.subjectSlug) ? '' : s.lang;
      final text = await ref.read(studyHelpProvider).transcribe(path, language: lang, hint: widget.subjectName);
      if (!mounted) return;
      if (text.isEmpty) return _say('voice.empty');
      final before = widget.controller.text.trimRight();
      widget.controller.text = before.isEmpty ? text : '$before $text';
      widget.controller.selection = TextSelection.collapsed(offset: widget.controller.text.length);
      widget.onSpoken?.call();
    } catch (e) {
      _say(chatErrorKey(e));
    } finally {
      if (path != null) {
        try {
          await File(path).delete();
        } catch (_) {}
      }
      if (mounted) setState(() => _working = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final time = '${_seconds ~/ 60}:${(_seconds % 60).toString().padLeft(2, '0')}';
    return Semantics(
      button: true,
      label: s(_recording ? 'voice.stop' : 'voice.start'),
      child: GestureDetector(
        onTap: _working ? null : (_recording ? _stop : _start),
        child: AnimatedContainer(
          duration: Motion.fast,
          height: 48,
          width: _recording ? 92 : 48,
          padding: const EdgeInsets.symmetric(horizontal: 6),
          decoration: BoxDecoration(
            color: _recording ? c.bad : c.recessed,
            borderRadius: BorderRadius.circular(Rd.pill),
            border: Border.all(color: _recording ? c.bad : c.border),
          ),
          alignment: Alignment.center,
          child: _working
              ? SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.2, color: c.accentStrong))
              : _recording
                  ? FittedBox(
                      child: Row(mainAxisSize: MainAxisSize.min, children: [
                        const Icon(Icons.stop_rounded, color: Colors.white),
                        const SizedBox(width: 4),
                        Text(time, style: T.small(context).copyWith(color: Colors.white, fontWeight: FontWeight.w800)),
                      ]),
                    )
                  : Icon(Icons.mic_rounded, color: c.accentStrong),
        ),
      ),
    );
  }
}
