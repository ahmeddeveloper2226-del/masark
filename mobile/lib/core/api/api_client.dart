import 'package:dio/dio.dart';
import 'package:firebase_auth/firebase_auth.dart';

import '../config.dart';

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

  ApiClient() {
    _dio = Dio(BaseOptions(
      baseUrl: AppConfig.apiBaseUrl,
      connectTimeout: const Duration(seconds: 15),
      sendTimeout: const Duration(seconds: 30),
      receiveTimeout: const Duration(seconds: 90), // generating an AI plan can take a while
      headers: {'Accept': 'application/json'},
    ));

    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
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

  Future<dynamic> get(String path, {Map<String, dynamic>? query}) =>
      _run(() => _dio.get<dynamic>(path, queryParameters: query));

  Future<dynamic> post(String path, {Map<String, dynamic>? query, Object? body}) =>
      _run(() => _dio.post<dynamic>(path, queryParameters: query, data: body));

  Future<dynamic> patch(String path, {Map<String, dynamic>? query, Object? body}) =>
      _run(() => _dio.patch<dynamic>(path, queryParameters: query, data: body));

  Future<dynamic> put(String path, {Map<String, dynamic>? query, Object? body}) =>
      _run(() => _dio.put<dynamic>(path, queryParameters: query, data: body));

  Future<dynamic> delete(String path, {Map<String, dynamic>? query}) =>
      _run(() => _dio.delete<dynamic>(path, queryParameters: query));

  Future<dynamic> _run(Future<Response<dynamic>> Function() call) async {
    try {
      final res = await call();
      return res.data;
    } on DioException catch (e) {
      throw _toException(e);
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
