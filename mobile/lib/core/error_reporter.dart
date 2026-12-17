import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:package_info_plus/package_info_plus.dart';

import 'config.dart';

/// Failures report themselves, so a student does not have to send a screenshot.
///
/// What is sent: the kind of the error, the places in the code it passed through, the app's version and Android or
/// iOS. Never who it was, what they typed or what was on the screen: an error's own message can hold that, so it is
/// only sent for the few layout messages Flutter writes itself.
class ErrorReporter {
  static const _max = 8; // in one run of the app
  static final _sent = <String>{};
  static final _dio = Dio(BaseOptions(
      baseUrl: AppConfig.apiBaseUrl, connectTimeout: const Duration(seconds: 10), receiveTimeout: const Duration(seconds: 10)));

  static void install() {
    final before = FlutterError.onError;
    FlutterError.onError = (d) {
      before?.call(d);
      report('screen', kindOf(d.exception), d.stack);
    };
    PlatformDispatcher.instance.onError = (e, stack) {
      report('app', kindOf(e), stack);
      return false;
    };
  }

  static String kindOf(Object e) {
    final text = e.toString();
    final layout = RegExp(r'^(A RenderFlex overflowed|RenderBox was not laid out|Vertical viewport was given|setState\(\) called after dispose)').stringMatch(text);
    return layout ?? e.runtimeType.toString();
  }

  /// Ids in a path are not needed to find the place: /papers/4f3a.../retry -> /papers/{id}/retry
  static String placeOf(String where) =>
      where.split('?').first.replaceAll(RegExp(r'(?<=/)(?=[^/]*\d)[\w~:.\-]{6,}'), '{id}');

  static Future<void> report(String where, String kind, [StackTrace? stack]) async {
    if (kDebugMode || _sent.length >= _max) return;
    final place = placeOf(where);
    final frames = (stack?.toString() ?? '').split('\n').where((l) => l.startsWith('#')).take(14).join('\n');
    if (!_sent.add('$place|$kind|${frames.split('\n').take(3).join()}')) return;
    try {
      final info = await PackageInfo.fromPlatform();
      await _dio.post<dynamic>('/client-errors', data: {
        'source': 'app',
        'where': place,
        'kind': kind,
        'stack': frames,
        'version': info.version,
        'platform': Platform.isIOS ? 'iOS' : 'Android',
      });
    } catch (_) {
      // offline, or the server is the problem: nothing more to do
    }
  }
}
