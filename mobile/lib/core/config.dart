/// Build-time settings.
///
/// API address. The default is the public backend (https, reachable from anywhere; see
/// docs/INTERNET_AND_QR_HANDOFF.md), so every build works for real users without extra flags.
/// Override it only for testing against the PC directly on the same Wi-Fi, e.g.:
///   flutter run --dart-define=API_BASE_URL=http://<PC IP>:8001/api/v1
///   Android emulator -> flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8001/api/v1
class AppConfig {
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://masark.weghtk.dpdns.org/api/v1',
  );

  /// Web OAuth client of the Firebase project (client_type 3 in google-services.json).
  /// Google Sign-In needs it to hand Firebase an idToken on Android.
  static const String googleServerClientId =
      '363744534715-86qek9041cfrl626c14c0oqjsargli39.apps.googleusercontent.com';
}
