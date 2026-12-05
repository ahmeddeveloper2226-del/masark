import 'dart:io' show Platform;

import 'package:firebase_core/firebase_core.dart';

/// Firebase settings taken from google-services.json (project masark-38cee).
/// These are public client identifiers, not secrets.
///
/// Android is initialised from this file, so the Gradle "google-services" plugin is NOT needed.
/// iPhone: returns null, which makes Firebase read GoogleService-Info.plist instead
/// (add that file to ios/Runner when the iPhone build is set up).
class MasarkFirebase {
  static FirebaseOptions? get options {
    if (Platform.isAndroid) {
      return const FirebaseOptions(
        apiKey: 'AIzaSyBXjbrzyS-GtdCFdTdC7w_wUfEez_3m01I',
        appId: '1:363744534715:android:307019785dc4b03b03c99e',
        messagingSenderId: '363744534715',
        projectId: 'masark-38cee',
        storageBucket: 'masark-38cee.firebasestorage.app',
      );
    }
    return null;
  }
}
