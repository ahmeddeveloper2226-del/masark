import Flutter
import UIKit
import UniformTypeIdentifiers
import UserNotifications

/// The iPhone side of the app's two native channels (the Android side is MainActivity.kt):
///
///  masark/notifications
///    enabled       -> Bool   notifications allowed for the app?
///    openSettings  -> nil    opens the app's page in Settings (to turn notifications on)
///    show          -> false  not needed on iPhone: iOS shows the banner of a push itself
///
///  masark/files
///    pickPdf       -> {path, name} | nil   the Files picker for a PDF, copied into the app's tmp folder
class MasarkNativePlugin: NSObject, FlutterPlugin, UIDocumentPickerDelegate {
  private var pdfResult: FlutterResult?

  static func register(with registrar: FlutterPluginRegistrar) {
    let instance = MasarkNativePlugin()
    let notifications = FlutterMethodChannel(name: "masark/notifications", binaryMessenger: registrar.messenger())
    registrar.addMethodCallDelegate(instance, channel: notifications)
    let files = FlutterMethodChannel(name: "masark/files", binaryMessenger: registrar.messenger())
    registrar.addMethodCallDelegate(instance, channel: files)
  }

  func handle(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
    switch call.method {
    case "enabled":
      UNUserNotificationCenter.current().getNotificationSettings { settings in
        let ok = settings.authorizationStatus == .authorized || settings.authorizationStatus == .provisional
          || settings.authorizationStatus == .ephemeral
        DispatchQueue.main.async { result(ok) }
      }
    case "openSettings":
      if let url = URL(string: UIApplication.openSettingsURLString) {
        UIApplication.shared.open(url)
      }
      result(nil)
    case "show":
      result(false)
    case "pickPdf":
      pickPdf(result)
    default:
      result(FlutterMethodNotImplemented)
    }
  }

  // MARK: - PDF picker

  private func pickPdf(_ result: @escaping FlutterResult) {
    pdfResult?(nil)  // a picker that was still open is answered "cancelled"
    pdfResult = result
    let picker = UIDocumentPickerViewController(forOpeningContentTypes: [UTType.pdf], asCopy: true)
    picker.delegate = self
    picker.allowsMultipleSelection = false
    guard let top = MasarkNativePlugin.topViewController() else {
      pdfResult = nil
      result(FlutterError(code: "no_view", message: "No screen to show the picker on", details: nil))
      return
    }
    top.present(picker, animated: true)
  }

  func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
    guard let result = pdfResult else { return }
    pdfResult = nil
    guard let src = urls.first else { return result(nil) }
    do {
      // asCopy: true already gives a private copy; move it somewhere stable for the upload
      let dest = FileManager.default.temporaryDirectory
        .appendingPathComponent("picked-\(Int(Date().timeIntervalSince1970 * 1000)).pdf")
      try? FileManager.default.removeItem(at: dest)
      try FileManager.default.copyItem(at: src, to: dest)
      result(["path": dest.path, "name": src.lastPathComponent])
    } catch {
      result(FlutterError(code: "read_failed", message: error.localizedDescription, details: nil))
    }
  }

  func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
    pdfResult?(nil)
    pdfResult = nil
  }

  private static func topViewController() -> UIViewController? {
    let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
    let window = scenes.flatMap { $0.windows }.first { $0.isKeyWindow } ?? scenes.first?.windows.first
    var top = window?.rootViewController
    while let presented = top?.presentedViewController { top = presented }
    return top
  }
}
