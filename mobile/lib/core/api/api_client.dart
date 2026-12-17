import 'dart:async';

import 'package:dio/dio.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/foundation.dart';

import '../config.dart';
import '../error_reporter.dart';
import 'offline_store.dart';

/// Any failure of an API call, already turned into something we can show.
class ApiException implements Exception {
  final String message;
  final int? status;
  final bool network; // true = no connection / timeout (show the "offline" text)
  const ApiException(this.message, {this.status, this.network = false});

  @override
  String toString() => message;
}

/// Thin Dio wrapper: adds the Firebase ID token to every request, refreshes it once on a 401,
/// and converts errors to [ApiException].
class ApiClient {
  late final Dio _dio;
  final OfflineStore? offline;

  /// false while the server cannot be reached (the app shows saved data and queues ticks).
  final ValueNotifier<bool> online = ValueNotifier(true);

  /// How many offline ticks are still waiting to be sent.
  final ValueNotifier<int> pending = ValueNotifier(0);

  /// Goes up each time queued ticks were sent after being offline: screens reload then.
  final ValueNotifier<int> synced = ValueNotifier(0);

  Timer? _probe;
  bool _flushing = false;

  /// Absolute URL of a server path such as "/api/v1/community/files/<id>".
  static String fileUrl(String path) {
    if (path.startsWith('http')) return path;
    final base = Uri.parse(AppConfig.apiBaseUrl);
    return base.replace(path: path, query: null).toString();
  }

  /// true while the phone shows the parent's side (see parentSideProvider).
  final bool Function()? parentSide;

  ApiClient({this.offline, this.parentSide}) {
    pending.value = offline?.outbox.length ?? 0;
    _dio = Dio(BaseOptions(
      baseUrl: AppConfig.apiBaseUrl,
      connectTimeout: const Duration(seconds: 15),
      sendTimeout: const Duration(seconds: 30),
      receiveTimeout: const Duration(seconds: 90), // generating an AI plan can take a while
      headers: {'Accept': 'application/json'},
    ));

    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
        if (parentSide?.call() ?? false) options.headers['X-Masark-Side'] = 'staff';
        final user = FirebaseAuth.instance.currentUser;
        if (user != null) {
          try {
            final token = await user.getIdToken();
            if (token != null) options.headers['Authorization'] = 'Bearer $token';
          } catch (_) {
            // no token: the request goes out unauthenticated and fails with 401 below
          }
        }
        handler.next(options);
      },
      onError: (error, handler) async {
        final req = error.requestOptions;
        if (error.response?.statusCode == 401 && req.extra['retried'] != true) {
          try {
            final token = await FirebaseAuth.instance.currentUser?.getIdToken(true);
            if (token != null) {
              req.headers['Authorization'] = 'Bearer $token';
              req.extra['retried'] = true;
              final response = await _dio.fetch<dynamic>(req);
              return handler.resolve(response);
            }
          } catch (_) {
            // fall through to the original error
          }
        }
        handler.next(error);
      },
    ));
  }

  /// GET; without a connection it answers with the last saved copy (if there is one).
  Future<dynamic> get(String path, {Map<String, dynamic>? query}) async {
    final key = OfflineStore.keyFor(path, query);
    try {
      final data = await _run(() => _dio.get<dynamic>(path, queryParameters: query));
      offline?.save(key, data);
      return data;
    } on ApiException catch (e) {
      if (e.network && offline != null && offline!.has(key)) return offline!.read(key);
      rethrow;
    }
  }

  Future<dynamic> post(String path, {Map<String, dynamic>? query, Object? body}) =>
      _run(() => _dio.post<dynamic>(path, queryParameters: query, data: body));

  /// PATCH; ticks (lecture flags, plan tasks) made offline are queued and sent later.
  Future<dynamic> patch(String path, {Map<String, dynamic>? query, Object? body}) async {
    try {
      return await _run(() => _dio.patch<dynamic>(path, queryParameters: query, data: body));
    } on ApiException catch (e) {
      if (e.network && offline != null && OfflineStore.canQueue('PATCH', path)) {
        offline!.enqueue('PATCH', path, query: query, body: body);
        pending.value = offline!.outbox.length;
        return null;
      }
      rethrow;
    }
  }

  Future<dynamic> put(String path, {Map<String, dynamic>? query, Object? body}) =>
      _run(() => _dio.put<dynamic>(path, queryParameters: query, data: body));

  Future<dynamic> delete(String path, {Map<String, dynamic>? query}) =>
      _run(() => _dio.delete<dynamic>(path, queryParameters: query));

  /// Uploads one file (multipart field "file"); [onProgress] gets 0..1.
  Future<dynamic> upload(String path, String filePath, String fileName, {void Function(double)? onProgress}) async {
    final form = FormData.fromMap({'file': await MultipartFile.fromFile(filePath, filename: fileName)});
    return _run(() => _dio.post<dynamic>(path, data: form, onSendProgress: (sent, total) {
          if (total > 0) onProgress?.call(sent / total);
        }));
  }

  /// Several files and fields in one multipart request. files: (field, path, file name)
  Future<dynamic> uploadForm(String path,
      {Map<String, String> fields = const {},
      required List<(String, String, String)> files,
      void Function(double)? onProgress}) async {
    final data = FormData.fromMap(fields);
    for (final (field, file, name) in files) {
      data.files.add(MapEntry(field, await MultipartFile.fromFile(file, filename: name)));
    }
    return _run(() => _dio.post<dynamic>(path,
        data: data,
        options: Options(sendTimeout: const Duration(minutes: 3)), // photos on a slow connection
        onSendProgress: (sent, total) {
          if (total > 0) onProgress?.call(sent / total);
        }));
  }

  /// A private file (needs the student's sign-in), e.g. a photo of their paper.
  Future<Uint8List> bytes(String path) async {
    final data = await _run(() => _dio.get<List<int>>(path, options: Options(responseType: ResponseType.bytes)));
    return Uint8List.fromList((data as List).cast<int>());
  }

  Future<dynamic> _run(Future<Response<dynamic>> Function() call) async {
    try {
      final res = await call();
      _markOnline();
      return res.data;
    } on DioException catch (e) {
      final ex = _toException(e);
      if (ex.network) _markOffline();
      if ((ex.status ?? 0) >= 500 && ex.status != 503) {
        ErrorReporter.report('${e.requestOptions.method} ${e.requestOptions.path}', 'server ${ex.status}');
      }
      throw ex;
    }
  }

  // ------------------------------------------------------------------ connection
  void _markOffline() {
    if (online.value) online.value = false;
    // check every 12 s whether the server is reachable again
    _probe ??= Timer.periodic(const Duration(seconds: 12), (_) => _ping());
  }

  void _markOnline() {
    if (!online.value) online.value = true;
    _probe?.cancel();
    _probe = null;
    if ((offline?.outbox.isNotEmpty ?? false) && !_flushing) unawaited(_flush());
  }

  Future<void> _ping() async {
    try {
      final base = Uri.parse(AppConfig.apiBaseUrl);
      await Dio(BaseOptions(connectTimeout: const Duration(seconds: 6), receiveTimeout: const Duration(seconds: 6)))
          .getUri<dynamic>(base.replace(path: '/health', query: null));
      _markOnline();
    } catch (_) {
      // still offline
    }
  }

  /// Sends the queued ticks in order. A tick the server refuses (e.g. the lecture was deleted
  /// meanwhile) is dropped; a lost connection stops and waits for the next chance.
  Future<void> _flush() async {
    final box = offline;
    if (box == null) return;
    _flushing = true;
    var sentAny = false;
    try {
      while (box.outbox.isNotEmpty) {
        final item = box.outbox.first;
        try {
          await _dio.request<dynamic>(item['path'] as String,
              queryParameters: (item['query'] as Map?)?.cast<String, dynamic>(),
              data: item['body'],
              options: Options(method: item['method'] as String));
          sentAny = true;
        } on DioException catch (e) {
          if (_toException(e).network) break;
        }
        box.dropFirst();
        pending.value = box.outbox.length;
      }
    } finally {
      _flushing = false;
      pending.value = box.outbox.length;
      if (sentAny) synced.value++;
    }
  }

  ApiException _toException(DioException e) {
    switch (e.type) {
      case DioExceptionType.connectionError:
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
        return const ApiException('network', network: true);
      default:
        break;
    }
    final status = e.response?.statusCode;
    final data = e.response?.data;
    var message = 'error';
    if (data is Map && data['detail'] is String) {
      message = data['detail'] as String;
    }
    return ApiException(message, status: status);
  }
}
