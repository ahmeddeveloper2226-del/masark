import java.util.Base64
import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// Upload key for Google Play (android/key.properties + the .jks file; both git-ignored).
// See docs/PLAY_LAUNCH.md. Without it, release builds fall back to the debug key (fine for testing
// on your phone, but Google Play refuses debug-signed bundles).
val keyProps = Properties().apply {
    val f = rootProject.file("key.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}
val hasUploadKey = keyProps.getProperty("storeFile") != null

// Plain http is allowed only for development: when the app is built for an https backend
// (--dart-define=API_BASE_URL=https://...), only the app's own 3D/map server on 127.0.0.1 may use http.
val dartDefines = (project.findProperty("dart-defines") as String? ?: "")
    .split(",").filter { it.isNotBlank() }
    .map { String(Base64.getDecoder().decode(it)) }
val httpsBackend = dartDefines.any { it.startsWith("API_BASE_URL=https://") }

android {
    namespace = "com.masark.app"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        applicationId = "com.masark.app"
        minSdk = maxOf(flutter.minSdkVersion, 23)
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
        manifestPlaceholders["networkConfig"] =
            if (httpsBackend) "@xml/network_security_config" else "@xml/network_security_config_dev"
    }

    signingConfigs {
        if (hasUploadKey) {
            create("upload") {
                storeFile = file(keyProps.getProperty("storeFile"))
                storePassword = keyProps.getProperty("storePassword")
                keyAlias = keyProps.getProperty("keyAlias")
                keyPassword = keyProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            signingConfig = if (hasUploadKey) signingConfigs.getByName("upload") else signingConfigs.getByName("debug")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}

// Make it obvious when a store bundle would be signed with the debug key.
gradle.taskGraph.whenReady {
    if (!hasUploadKey && allTasks.any { it.name == "bundleRelease" }) {
        logger.warn("WARNING: android/key.properties not found: this .aab is signed with the DEBUG key " +
            "and Google Play will refuse it. See docs/PLAY_LAUNCH.md.")
    }
}
