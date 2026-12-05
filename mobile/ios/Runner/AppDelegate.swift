import Flutter
import UIKit
import UserNotifications

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    // study reminders: let firebase_messaging receive taps and show banners while the app is open
    UNUserNotificationCenter.current().delegate = self as UNUserNotificationCenterDelegate
    application.registerForRemoteNotifications()
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    // the app's own native channels (notifications status / settings, PDF picker)
    if let registrar = engineBridge.pluginRegistry.registrar(forPlugin: "MasarkNativePlugin") {
      MasarkNativePlugin.register(with: registrar)
    }
  }
}
