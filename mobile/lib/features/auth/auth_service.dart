import 'dart:convert';
import 'dart:math';

import 'package:crypto/crypto.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/services.dart';
import 'package:google_sign_in/google_sign_in.dart';
import 'package:sign_in_with_apple/sign_in_with_apple.dart';

import '../../core/config.dart';
import '../../core/l10n/strings.dart';

/// The student closed the Google / Apple sheet: not an error, show nothing.
class AuthCancelled implements Exception {
  const AuthCancelled();
}

/// All sign-in methods. Firebase Auth does the real work; the backend only verifies the token.
class AuthService {
  static final FirebaseAuth _auth = FirebaseAuth.instance;

  static Future<void> signInWithGoogle() async {
    final google = GoogleSignIn(serverClientId: AppConfig.googleServerClientId, scopes: ['email']);
    await google.signOut(); // always show the account chooser (lets a student switch accounts)
    final account = await google.signIn();
    if (account == null) throw const AuthCancelled();
    final tokens = await account.authentication;
    final credential = GoogleAuthProvider.credential(accessToken: tokens.accessToken, idToken: tokens.idToken);
    await _auth.signInWithCredential(credential);
  }

  /// iPhone only (Apple requires it whenever another social login is offered).
  static Future<void> signInWithApple() async {
    final rawNonce = _randomNonce();
    final hashed = sha256.convert(utf8.encode(rawNonce)).toString();
    try {
      final apple = await SignInWithApple.getAppleIDCredential(
        scopes: [AppleIDAuthorizationScopes.email, AppleIDAuthorizationScopes.fullName],
        nonce: hashed,
      );
      final oauth = OAuthProvider('apple.com').credential(
        idToken: apple.identityToken,
        rawNonce: rawNonce,
        accessToken: apple.authorizationCode,
      );
      final result = await _auth.signInWithCredential(oauth);
      // Apple only sends the name on the very first sign-in: keep it.
      final given = apple.givenName;
      if (given != null && (result.user?.displayName ?? '').isEmpty) {
        await result.user?.updateDisplayName('$given ${apple.familyName ?? ''}'.trim());
      }
    } on SignInWithAppleAuthorizationException catch (e) {
      if (e.code == AuthorizationErrorCode.canceled) throw const AuthCancelled();
      rethrow;
    }
  }

  static Future<void> signInWithEmail(String email, String password) =>
      _auth.signInWithEmailAndPassword(email: email.trim(), password: password);

  /// Creates the account; [fullName] becomes the Firebase display name, which the backend's
  /// /auth/session returns so onboarding starts with the name already filled in.
  static Future<void> registerWithEmail(String email, String password, {String? fullName}) async {
    final cred = await _auth.createUserWithEmailAndPassword(email: email.trim(), password: password);
    final name = (fullName ?? '').trim();
    if (name.isNotEmpty) {
      try {
        await cred.user?.updateDisplayName(name);
        await cred.user?.reload();
      } catch (_) {
        // the account exists either way; onboarding asks for the name again
      }
    }
  }

  static Future<void> sendPasswordReset(String email) => _auth.sendPasswordResetEmail(email: email.trim());

  static Future<void> signOut() async {
    try {
      await GoogleSignIn().signOut();
    } catch (_) {}
    await _auth.signOut();
  }

  static String _randomNonce([int length = 32]) {
    const chars = '0123456789ABCDEFGHIJKLMNOPQRSTUVXYZabcdefghijklmnopqrstuvwxyz-._';
    final rnd = Random.secure();
    return List.generate(length, (_) => chars[rnd.nextInt(chars.length)]).join();
  }
}

/// A sign-in error as text the student understands (in their language).
String authErrorText(Object e, S s) {
  // ignore: avoid_print
  print('auth error: $e'); // visible in the debug console: Google error 10 = missing SHA-1 in Firebase
  if (e is FirebaseAuthException) {
    switch (e.code) {
      case 'invalid-email':
        return s('auth.err.invalid_email');
      case 'user-not-found':
      case 'wrong-password':
      case 'invalid-credential':
      case 'invalid-login-credentials':
        return s('auth.err.wrong_credentials');
      case 'email-already-in-use':
        return s('auth.err.email_in_use');
      case 'weak-password':
        return s('auth.err.weak_password');
      case 'network-request-failed':
        return s('auth.err.network');
      case 'too-many-requests':
        return s('auth.err.too_many');
    }
  }
  if (e is PlatformException && (e.code == 'network_error')) return s('auth.err.network');
  return s('auth.err.generic');
}
