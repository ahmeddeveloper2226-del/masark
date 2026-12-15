import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/api/api_client.dart';
import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import '../state/providers.dart';
import 'common.dart';
import 'skeleton_box.dart';

/// A pushed page with a title, pull-to-refresh, and the loading / error states every list needs.
class AsyncPage<V> extends ConsumerWidget {
  final String title;
  final String? subtitle;
  final AsyncValue<V> value;
  final VoidCallback reload;
  final List<Widget> Function(V data) builder;
  final Widget? action; // shown under the subtitle, also while loading
  const AsyncPage(
      {super.key,
      required this.title,
      this.subtitle,
      required this.value,
      required this.reload,
      required this.builder,
      this.action});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          color: c.accent,
          onRefresh: () async {
            reload();
            await Future<void>.delayed(const Duration(milliseconds: 400));
          },
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(Sp.s4, Sp.s2, Sp.s4, Sp.s6),
            children: [
              Row(children: [
                IconButton(
                    tooltip: s('common.back'),
                    icon: Icon(Icons.arrow_back_rounded, color: c.ink900),
                    onPressed: () => Navigator.of(context).pop()),
                Expanded(child: Text(title, style: T.h1(context))),
              ]),
              if (subtitle != null)
                Padding(
                    padding: const EdgeInsets.fromLTRB(4, 0, 4, Sp.s3), child: Text(subtitle!, style: T.muted(context))),
              if (action != null) Padding(padding: const EdgeInsets.only(bottom: Sp.s4), child: action!),
              ...value.when(
                skipLoadingOnRefresh: true,
                skipLoadingOnReload: true,
                loading: () => [
                  for (int i = 0; i < 3; i++)
                    const Padding(padding: EdgeInsets.only(bottom: Sp.s3), child: SkeletonBox(height: 110, radius: Rd.lg)),
                ],
                error: (e, _) => [
                  StateCard(
                    icon: Icons.cloud_off_rounded,
                    title: s('home.load_error'),
                    text: e is ApiException && e.network ? s('common.offline') : s('common.error'),
                    actionLabel: s('common.retry'),
                    onAction: reload,
                  ),
                ],
                data: builder,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
