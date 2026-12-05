/// Build-time settings.
///
/// API address. The default is the backend running in Docker on the development PC
/// (docker-compose.yml publishes it on port 8001), reachable by a phone on the same Wi-Fi.
/// Override it when running, e.g.:
///   Android emulator -> flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8001/api/v1
///   PC got a new IP  -> flutter run --dart-define=API_BASE_URL=http://<new IP>:8001/api/v1
///   Production       -> flutter build apk --dart-define=API_BASE_URL=https://<your server>/api/v1
class AppConfig {
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://192.168.1.7:8001/api/v1',
  );

  /// Web OAuth client of the Firebase project (client_type 3 in google-services.json).
  /// Google Sign-In needs it to hand Firebase an idToken on Android.
  static const String googleServerClientId =
      '363744534715-86qek9041cfrl626c14c0oqjsargli39.apps.googleusercontent.com';
}
