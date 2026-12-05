/// Build-time settings.
///
/// API address, per situation:
///   Android emulator -> http://10.0.2.2:8000/api/v1      (default below; 10.0.2.2 is your PC)
///   Real phone, same Wi-Fi -> http://<your PC's LAN IP>:8000/api/v1
///   Production -> https://<your server>/api/v1
/// Pass it when running:  flutter run --dart-define=API_BASE_URL=http://192.168.1.20:8000/api/v1
class AppConfig {
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000/api/v1',
  );

  /// Web OAuth client of the Firebase project (client_type 3 in google-services.json).
  /// Google Sign-In needs it to hand Firebase an idToken on Android.
  static const String googleServerClientId =
      '363744534715-86qek9041cfrl626c14c0oqjsargli39.apps.googleusercontent.com';
}
