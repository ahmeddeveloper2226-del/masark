import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:webview_flutter/webview_flutter.dart';
import 'package:webview_flutter_android/webview_flutter_android.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/tokens.dart';
import '../../core/web/local_asset_server.dart';
import '../../state/providers.dart';
import '../../widgets/common.dart';

/// The website's two interactive tools, running unchanged in a WebView:
///   * [WebTool.skeleton] - 3D skeleton viewer with search, bone cards and a quiz (Biology, Three.js)
///   * [WebTool.geomap]   - interactive world map / globe with layers, search and quizzes (Geography)
///
/// The files are bundled in the app (assets/web, copied by tools/sync_web_tools.ps1) and served from
/// a localhost server, so they work offline and stay identical to the website.
enum WebTool { skeleton, geomap }

class WebToolScreen extends ConsumerStatefulWidget {
  final WebTool tool;
  const WebToolScreen({super.key, required this.tool});

  @override
  ConsumerState<WebToolScreen> createState() => _WebToolScreenState();
}

enum _Status { loading, ready, failed, missing }

class _WebToolScreenState extends ConsumerState<WebToolScreen> {
  WebViewController? _ctl;
  _Status _status = _Status.loading;
  Timer? _timeout;
  bool? _dark; // theme the page currently shows

  String get _page => widget.tool == WebTool.skeleton ? '/skeleton.html' : '/map.html';

  /// A small file of each tool, to know whether the website files were synced into the app.
  String get _probe =>
      widget.tool == WebTool.skeleton ? '/assets/js/skeleton/skeleton-data.js' : '/assets/js/geo/geo-data.js';

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final dark = Theme.of(context).brightness == Brightness.dark;
    if (_dark == null) {
      _dark = dark;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _load();
      });
    } else if (_dark != dark) {
      _dark = dark;
      _ctl?.runJavaScript('window.masarkSetTheme && window.masarkSetTheme("${dark ? 'dark' : 'light'}")');
    }
  }

  @override
  void dispose() {
    _timeout?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => _status = _Status.loading);
    if (!await LocalAssetServer.hasAsset(_probe)) {
      if (mounted) setState(() => _status = _Status.missing);
      return;
    }
    final Uri base;
    try {
      base = await LocalAssetServer.start();
    } catch (_) {
      if (mounted) setState(() => _status = _Status.failed);
      return;
    }
    if (!mounted) return;
    final lang = ref.read(localeProvider);
    final c = context.c;
    final url = base.replace(path: _page, queryParameters: {'lang': lang, 'theme': (_dark ?? false) ? 'dark' : 'light'});

    final ctl = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(c.bg)
      ..addJavaScriptChannel('MasarkApp', onMessageReceived: (m) {
        if (!mounted) return;
        if (m.message == 'ready') {
          _timeout?.cancel();
          setState(() => _status = _Status.ready);
        } else if (m.message.startsWith('error:') && _status != _Status.ready) {
          _timeout?.cancel();
          debugPrint('web tool error: ${m.message}');
          setState(() => _status = _Status.failed);
        }
      })
      ..setNavigationDelegate(NavigationDelegate(
        // the tool is a single page: never navigate away from the app's own server
        onNavigationRequest: (r) =>
            r.url.startsWith(base.toString()) ? NavigationDecision.navigate : NavigationDecision.prevent,
        onWebResourceError: (e) {
          if (e.isForMainFrame == true && mounted && _status != _Status.ready) {
            setState(() => _status = _Status.failed);
          }
        },
      ));
    setState(() => _ctl = ctl);
    _timeout?.cancel();
    // the 3D skeleton builds its geometry on the phone: give slow devices time
    _timeout = Timer(const Duration(seconds: 40), () {
      if (mounted && _status == _Status.loading) setState(() => _status = _Status.failed);
    });
    await ctl.loadRequest(url);
  }

  Future<void> _back() async {
    final ctl = _ctl;
    if (ctl != null && _status == _Status.ready) {
      try {
        final handled = await ctl.runJavaScriptReturningResult('window.masarkBack ? window.masarkBack() : false');
        if ('$handled' == 'true') return; // it closed a panel inside the tool
      } catch (_) {}
    }
    if (mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final c = context.c;
    final title = widget.tool == WebTool.skeleton ? s('tools.skeleton') : s('tools.map');

    Widget body;
    switch (_status) {
      case _Status.missing:
        body = _message(StateCard(icon: Icons.folder_off_outlined, title: s('tools.failed'), text: s('tools.missing')));
        break;
      case _Status.failed:
        body = _message(StateCard(
          icon: Icons.error_outline_rounded,
          title: s('tools.failed'),
          text: s('tools.failed_text'),
          actionLabel: s('common.retry'),
          onAction: _load,
        ));
        break;
      default:
        body = Stack(children: [
          if (_ctl != null) Positioned.fill(child: _webView(_ctl!)),
          // keep the loader above the page until the tool says it is ready
          IgnorePointer(
            ignoring: _status == _Status.ready,
            child: AnimatedOpacity(
              opacity: _status == _Status.ready ? 0 : 1,
              duration: Motion.base,
              child: Container(
                color: c.bg,
                alignment: Alignment.center,
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  Container(
                    width: 64,
                    height: 64,
                    decoration: BoxDecoration(gradient: c.gradientBrand, shape: BoxShape.circle, boxShadow: c.shadowBrand),
                    child: Icon(widget.tool == WebTool.skeleton ? Icons.accessibility_new_rounded : Icons.public_rounded,
                        color: Colors.white, size: 32),
                  ),
                  const SizedBox(height: Sp.s4),
                  SizedBox(width: 140, child: LinearProgressIndicator(color: c.accent, backgroundColor: c.recessed)),
                  const SizedBox(height: Sp.s3),
                  Text(s('tools.loading'), style: T.small(context)),
                ]),
              ),
            ),
          ),
        ]);
    }

    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _back();
      },
      child: Scaffold(
        backgroundColor: c.bg,
        body: SafeArea(
          bottom: false,
          child: Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(Sp.s1, Sp.s1, Sp.s4, Sp.s1),
              child: Row(children: [
                IconButton(
                  icon: Icon(Icons.arrow_back_rounded, color: c.ink900),
                  onPressed: () => Navigator.of(context).pop(),
                ),
                Expanded(child: Text(title, style: T.h2(context), maxLines: 1, overflow: TextOverflow.ellipsis)),
              ]),
            ),
            Expanded(child: body),
          ]),
        ),
      ),
    );
  }

  /// Android: hybrid composition. The WebView then draws straight to the screen and gets the
  /// finger directly, instead of being copied into a Flutter texture every frame: the 3D skeleton
  /// and the map turn and pan noticeably smoother. (Nothing Flutter draws overlaps it once loaded.)
  Widget _webView(WebViewController ctl) {
    if (ctl.platform is AndroidWebViewController) {
      return WebViewWidget.fromPlatformCreationParams(
        params: AndroidWebViewWidgetCreationParams(controller: ctl.platform, displayWithHybridComposition: true),
      );
    }
    return WebViewWidget(controller: ctl);
  }

  Widget _message(Widget child) => Center(
        child: SingleChildScrollView(padding: const EdgeInsets.all(Sp.s4), child: child),
      );
}
