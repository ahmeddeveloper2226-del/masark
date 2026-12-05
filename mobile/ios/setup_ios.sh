#!/bin/bash
# One-time iPhone setup, run on a Mac from the mobile folder:   bash ios/setup_ios.sh
#
# Before running it: put the file GoogleService-Info.plist (Firebase console -> Project settings ->
# your iOS app com.masark.app -> download) into ios/Runner/.
# It then
#   1. copies Google Sign-In's ids from GoogleService-Info.plist into Info.plist
#      (GIDClientID = CLIENT_ID, the URL scheme = REVERSED_CLIENT_ID),
#   2. gets the Flutter packages and installs the iOS libraries (CocoaPods).
set -euo pipefail
cd "$(dirname "$0")/.."

GSI="ios/Runner/GoogleService-Info.plist"
INFO="ios/Runner/Info.plist"
PB=/usr/libexec/PlistBuddy

if [ ! -f "$GSI" ]; then
  echo "Missing $GSI"
  echo "Firebase console -> Project settings -> Add app -> iOS, bundle ID com.masark.app -> download it here."
  exit 1
fi

BUNDLE=$($PB -c "Print :BUNDLE_ID" "$GSI")
if [ "$BUNDLE" != "com.masark.app" ]; then
  echo "GoogleService-Info.plist is for '$BUNDLE', but the app is com.masark.app. Download the right one."
  exit 1
fi
CLIENT_ID=$($PB -c "Print :CLIENT_ID" "$GSI" 2>/dev/null || true)
REVERSED=$($PB -c "Print :REVERSED_CLIENT_ID" "$GSI" 2>/dev/null || true)
if [ -z "$CLIENT_ID" ] || [ -z "$REVERSED" ]; then
  echo "GoogleService-Info.plist has no CLIENT_ID: enable Google sign-in in Firebase (Authentication ->"
  echo "Sign-in method -> Google), then download GoogleService-Info.plist again."
  exit 1
fi

$PB -c "Set :GIDClientID $CLIENT_ID" "$INFO"
$PB -c "Set :CFBundleURLTypes:0:CFBundleURLSchemes:0 $REVERSED" "$INFO"
echo "Google Sign-In ids written to Info.plist"

flutter pub get
(cd ios && pod install --repo-update)
echo
echo "Done. Open ios/Runner.xcworkspace in Xcode, choose your Team under Signing & Capabilities, and run."
