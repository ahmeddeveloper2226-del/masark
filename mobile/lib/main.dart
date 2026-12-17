import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app.dart';
import 'core/error_reporter.dart';
import 'core/notifications/push_service.dart';
import 'firebase_options.dart';
import 'state/providers.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  GoogleFonts.config.allowRuntimeFetching = false; // Cairo is part of the app
  LicenseRegistry.addLicense(() async* {
    yield LicenseEntryWithLineBreaks(const ['Cairo'], await rootBundle.loadString('assets/fonts/OFL.txt'));
  });
  ErrorReporter.install();
  await Firebase.initializeApp(options: MasarkFirebase.options);
  FirebaseMessaging.onBackgroundMessage(firebaseBackgroundHandler);
  final prefs = await SharedPreferences.getInstance();

  runApp(ProviderScope(
    overrides: [sharedPrefsProvider.overrideWithValue(prefs)],
    child: const MasarkApp(),
  ));
}
