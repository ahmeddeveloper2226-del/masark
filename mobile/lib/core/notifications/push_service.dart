import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';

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

      Future<void> register(String token) async {
        _token = token;
        try {
          await api.post('/users/me/fcm-token', query: {'token': token});
        } catch (_) {
          // retried on the next app start / token refresh
        }
      }

      final token = await fm.getToken();
      if (token != null) await register(token);
      _subs.add(fm.onTokenRefresh.listen(register));

      _subs.add(FirebaseMessaging.onMessage.listen((m) {
        final n = m.notification;
        if (n != null) onForeground(n.title ?? '', n.body ?? '');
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
