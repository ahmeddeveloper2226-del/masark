import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import '../../firebase_options.dart';
import '../api/api_client.dart';

/// Runs when a push arrives while the app is closed. Android shows the notification itself
/// (the backend sends a "notification" message), so nothing else is needed here.
@pragma('vm:entry-point')
Future<void> firebaseBackgroundHandler(RemoteMessage message) async {
  await Firebase.initializeApp(options: MasarkFirebase.options);
}

/// Registers this phone for push, keeps the token fresh on the backend, and routes taps.
class PushService {
  static final List<StreamSubscription<dynamic>> _subs = [];
  static String? _token;
  static const _native = MethodChannel('masark/notifications'); // android MainActivity.kt

  /// Registered with the backend on this run (false = permission denied or no token yet).
  static bool get registered => _token != null;

  /// Can this phone show our notifications? (permission granted and channel not blocked)
  static Future<bool> enabled() async {
    try {
      final native = await _native.invokeMethod<bool>('enabled');
      if (native != null) return native;
    } on MissingPluginException {
      // not Android: ask Firebase
    } catch (_) {}
    try {
      final st = await FirebaseMessaging.instance.getNotificationSettings();
      return st.authorizationStatus == AuthorizationStatus.authorized ||
          st.authorizationStatus == AuthorizationStatus.provisional;
    } catch (_) {
      return true;
    }
  }

  /// Opens the system notification settings of this app.
  static Future<void> openSettings() async {
    try {
      await _native.invokeMethod<void>('openSettings');
    } catch (_) {}
  }

  /// A real system notification (FCM shows nothing by itself while the app is open).
  static Future<bool> showLocal(String title, String body) async {
    try {
      await _native.invokeMethod<void>('show', {'title': title, 'body': body});
      return true;
    } catch (_) {
      return false;
    }
  }

  static Future<bool>? _registering;

  /// Asks for permission (if needed), gets this phone's push token and saves it on the backend.
  /// On a slow connection Google often answers the first token request with SERVICE_NOT_AVAILABLE
  /// and Firebase never retries by itself, so this retries with growing waits (about 2 minutes
  /// in all). Calls made while one is running share it. False = not allowed / still no token.
  static Future<bool> registerNow(ApiClient api, {bool quick = false}) =>
      _registering ??= _register(api, quick).whenComplete(() => _registering = null);

  static Future<bool> _register(ApiClient api, bool quick) async {
    final fm = FirebaseMessaging.instance;
    try {
      final settings = await fm.requestPermission(alert: true, badge: true, sound: true);
      if (settings.authorizationStatus == AuthorizationStatus.denied) return false;
    } catch (e) {
      debugPrint('push: permission check failed: $e');
    }
    final waits = quick ? const [0, 2, 5] : const [0, 3, 8, 20, 45, 60];
    for (final w in waits) {
      if (w > 0) await Future<void>.delayed(Duration(seconds: w));
      try {
        final token = await fm.getToken();
        if (token == null) continue;
        await api.post('/users/me/fcm-token', query: {'token': token});
        _token = token; // only once the backend really has it
        return true;
      } catch (e) {
        debugPrint('push: registration attempt failed: $e');
      }
    }
    return false;
  }

  static Future<void> start({
    required ApiClient api,
    required void Function(String route) onRoute,
    required void Function(String title, String body) onForeground,
  }) async {
    await _cancel();
    try {
      final fm = FirebaseMessaging.instance;
      // On Android 13+ this shows the system "allow notifications" prompt.
      final settings = await fm.requestPermission(alert: true, badge: true, sound: true);
      if (settings.authorizationStatus == AuthorizationStatus.denied) return;
      // iOS: show banners for pushes that arrive while the app is open
      await fm.setForegroundNotificationPresentationOptions(alert: true, badge: true, sound: true);

      // token: retried in the background (never blocks startup); refreshed tokens are saved too
      unawaited(registerNow(api));
      _subs.add(fm.onTokenRefresh.listen((token) async {
        try {
          await api.post('/users/me/fcm-token', query: {'token': token});
          _token = token;
        } catch (_) {
          _token = null; // the next resume retries
        }
      }));

      _subs.add(FirebaseMessaging.onMessage.listen((m) async {
        final n = m.notification;
        if (n == null) return;
        // Android: a real notification in the tray; elsewhere (or if that failed) an in-app banner
        if (defaultTargetPlatform == TargetPlatform.iOS) return; // iOS shows the banner itself (options above)
        if (!await showLocal(n.title ?? '', n.body ?? '')) onForeground(n.title ?? '', n.body ?? '');
      }));
      _subs.add(FirebaseMessaging.onMessageOpenedApp.listen((m) => _route(m, onRoute)));

      final initial = await fm.getInitialMessage();
      if (initial != null) _route(initial, onRoute);
    } catch (_) {
      // push is a bonus: never block the app because of it
    }
  }

  static void _route(RemoteMessage m, void Function(String) onRoute) {
    final route = m.data['route'];
    if (route is String && route.isNotEmpty) onRoute(route);
  }

  /// Sign-out: stop this phone receiving the previous account's reminders.
  static Future<void> stop(ApiClient api) async {
    await _cancel();
    final token = _token;
    _token = null;
    if (token != null) {
      try {
        await api.delete('/users/me/fcm-token', query: {'token': token});
      } catch (_) {}
    }
    try {
      await FirebaseMessaging.instance.deleteToken();
    } catch (_) {}
  }

  static Future<void> _cancel() async {
    for (final s in _subs) {
      await s.cancel();
    }
    _subs.clear();
  }
}
