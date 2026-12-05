import 'dart:async';
import 'dart:io';

import 'package:flutter/services.dart';

/// Serves the bundled website tools (assets/web/**) on http://127.0.0.1:<random port>.
///
/// Why a server and not `loadFlutterAsset`: the website's tools are ES modules with an import map
/// and they `fetch()` their data. Browsers (Android WebView too) block all three on `file://`
/// pages, but allow them on http://127.0.0.1. Serving the files unchanged means the app runs the
/// exact same, tested code as the website.
///
/// Bound to the loopback interface only, GET/HEAD only, read-only, serves nothing but the public
/// bundled assets. Started on first use and kept for the life of the app.
class LocalAssetServer {
  LocalAssetServer._();

  static Future<HttpServer>? _starting;

  /// Base URL, e.g. http://127.0.0.1:41234
  static Future<Uri> start() async {
    final server = await (_starting ??= _bind());
    return Uri(scheme: 'http', host: '127.0.0.1', port: server.port);
  }

  static Future<HttpServer> _bind() async {
    try {
      final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      server.listen(_handle, onError: (_) {});
      return server;
    } catch (e) {
      _starting = null; // let the next attempt try again
      rethrow;
    }
  }

  /// True when the website files were copied into the app (tools/sync_web_tools.ps1).
  static Future<bool> hasAsset(String path) async {
    try {
      await rootBundle.load('assets/web$path');
      return true;
    } catch (_) {
      return false;
    }
  }

  static Future<void> _handle(HttpRequest req) async {
    final res = req.response;
    try {
      if (req.method != 'GET' && req.method != 'HEAD') {
        res.statusCode = HttpStatus.methodNotAllowed;
        return;
      }
      var path = Uri.decodeComponent(req.uri.path);
      if (path.isEmpty || path == '/') path = '/skeleton.html';
      if (path.contains('..') || path.contains('\\')) {
        res.statusCode = HttpStatus.notFound;
        return;
      }
      final ByteData data;
      try {
        data = await rootBundle.load('assets/web$path');
      } catch (_) {
        res.statusCode = HttpStatus.notFound;
        return;
      }
      res.headers.contentType = _type(path);
      res.headers.set(HttpHeaders.cacheControlHeader, 'no-cache');
      res.headers.set('X-Content-Type-Options', 'nosniff');
      if (req.method == 'GET') {
        res.contentLength = data.lengthInBytes;
        res.add(data.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes));
      }
    } catch (_) {
      try {
        res.statusCode = HttpStatus.internalServerError;
      } catch (_) {}
    } finally {
      try {
        await res.close();
      } catch (_) {}
    }
  }

  static ContentType _type(String path) {
    final ext = path.contains('.') ? path.substring(path.lastIndexOf('.') + 1).toLowerCase() : '';
    switch (ext) {
      case 'html':
        return ContentType.html;
      case 'js':
      case 'mjs':
        return ContentType('text', 'javascript', charset: 'utf-8'); // module scripts need a JS type
      case 'css':
        return ContentType('text', 'css', charset: 'utf-8');
      case 'json':
        return ContentType.json;
      case 'svg':
        return ContentType('image', 'svg+xml');
      case 'png':
        return ContentType('image', 'png');
      case 'jpg':
      case 'jpeg':
        return ContentType('image', 'jpeg');
      case 'webp':
        return ContentType('image', 'webp');
      case 'woff2':
        return ContentType('font', 'woff2');
      default:
        return ContentType.text;
    }
  }
}
