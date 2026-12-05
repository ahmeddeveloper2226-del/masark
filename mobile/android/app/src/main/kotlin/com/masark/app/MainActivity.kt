package com.masark.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.OpenableColumns
import android.provider.Settings
import java.io.File
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

/**
 * Notifications, natively (no extra plugin):
 *  - creates the high-importance "masark_reminders" channel the backend sends to
 *    (without it Android files every push under a silent "Miscellaneous" channel);
 *  - shows a real system notification for pushes that arrive while the app is open
 *    (FCM never does that by itself);
 *  - tells Flutter whether notifications are allowed, and opens the settings page.
 */
class MainActivity : FlutterActivity() {
    companion object {
        const val CHANNEL_ID = "masark_reminders"
        private const val PICK_PDF = 4711
    }

    private var pdfResult: MethodChannel.Result? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ensureChannel(this)
        useHighestRefreshRate()
    }

    /**
     * Many phones (Xiaomi, Samsung...) run apps at 60 Hz unless the app asks for more. Ask for the
     * fastest mode the screen has at its current resolution (e.g. 90 / 120 Hz): scrolling and
     * animations then get 1.5-2x as many frames. Android still lowers it in battery saver.
     */
    private fun useHighestRefreshRate() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.M) return
        @Suppress("DEPRECATION")
        val display = (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) display else windowManager.defaultDisplay) ?: return
        val current = display.mode
        val best = display.supportedModes
            .filter { it.physicalWidth == current.physicalWidth && it.physicalHeight == current.physicalHeight }
            .maxByOrNull { it.refreshRate } ?: return
        window.attributes = window.attributes.apply {
            preferredDisplayModeId = best.modeId
            preferredRefreshRate = best.refreshRate
        }
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        // "Add a PDF" in the community: the system document picker, the file copied into the app's cache
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "masark/files").setMethodCallHandler { call, result ->
            if (call.method != "pickPdf") return@setMethodCallHandler result.notImplemented()
            pdfResult?.success(null)
            pdfResult = result
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("application/pdf")
            try {
                @Suppress("DEPRECATION")
                startActivityForResult(intent, PICK_PDF)
            } catch (e: Exception) {
                pdfResult = null
                result.error("no_picker", e.message, null)
            }
        }
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "masark/notifications").setMethodCallHandler { call, result ->
            when (call.method) {
                "enabled" -> result.success(notificationsEnabled())
                "openSettings" -> {
                    openSettings()
                    result.success(null)
                }
                "show" -> {
                    show(call.argument<String>("title") ?: "", call.argument<String>("body") ?: "")
                    result.success(null)
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun ensureChannel(ctx: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (nm.getNotificationChannel(CHANNEL_ID) != null) return
        val name = if (resources.configuration.locales[0].language == "ar") "تذكيرات المذاكرة" else "Study reminders"
        val channel = NotificationChannel(CHANNEL_ID, name, NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Daily reminders and today's plan"
            enableVibration(true)
        }
        nm.createNotificationChannel(channel)
    }

    private fun notificationsEnabled(): Boolean {
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N && !nm.areNotificationsEnabled()) return false
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = nm.getNotificationChannel(CHANNEL_ID)
            if (ch != null && ch.importance == NotificationManager.IMPORTANCE_NONE) return false
        }
        return true
    }

    private fun openSettings() {
        val intent = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName)
        } else {
            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName"))
        }
        startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    @Suppress("DEPRECATION")
    private fun show(title: String, body: String) {
        ensureChannel(this)
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        // tapping it brings the (already open) app to the front
        val open = Intent(this, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        val pi = PendingIntent.getActivity(
            this, 0, open,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            android.app.Notification.Builder(this, CHANNEL_ID)
        } else {
            android.app.Notification.Builder(this).setPriority(android.app.Notification.PRIORITY_HIGH)
                .setDefaults(android.app.Notification.DEFAULT_ALL)
        }
        val n = builder
            .setSmallIcon(R.drawable.ic_stat_masark)
            .setColor(getColor(R.color.masark_notification))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(android.app.Notification.BigTextStyle().bigText(body))
            .setAutoCancel(true)
            .setContentIntent(pi)
            .build()
        nm.notify((System.currentTimeMillis() % Int.MAX_VALUE).toInt(), n)
    }

    @Deprecated("Deprecated in Java")
    @Suppress("DEPRECATION")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PICK_PDF) return
        val result = pdfResult ?: return
        pdfResult = null
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null) return result.success(null)
        Thread {
            try {
                var name = "document.pdf"
                contentResolver.query(uri, null, null, null, null)?.use { c ->
                    val i = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (i >= 0 && c.moveToFirst()) name = c.getString(i) ?: name
                }
                val dir = File(cacheDir, "picked").apply { mkdirs() }
                val out = File(dir, "${System.currentTimeMillis()}.pdf")
                contentResolver.openInputStream(uri)?.use { input -> out.outputStream().use { input.copyTo(it) } }
                runOnUiThread { result.success(mapOf("path" to out.absolutePath, "name" to name)) }
            } catch (e: Exception) {
                runOnUiThread { result.error("read_failed", e.message, null) }
            }
        }.start()
    }
}
