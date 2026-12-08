plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

android {
    namespace = "tz.dalali.dalali"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "tz.dalali.dalali"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    buildTypes {
        // Gate sign links {scheme}://{host}/s/<code> open the app (Phase 6 App Links).
        // Debug: the emulator's alias for the dev API, unverified (quickstart uses `adb am start`).
        debug {
            manifestPlaceholders["signScheme"] = "http"
            manifestPlaceholders["signHost"] = "10.0.2.2"
        }
        release {
            // TODO: Add your own signing config for the release build.
            // Signing with the debug keys for now, so `flutter run --release` works.
            signingConfig = signingConfigs.getByName("debug")
            manifestPlaceholders["signScheme"] = "https"
            manifestPlaceholders["signHost"] =
                (project.findProperty("dalaliSignHost") as String?) ?: "dalali.co.tz"
        }
        getByName("profile") {
            manifestPlaceholders["signScheme"] = "https"
            manifestPlaceholders["signHost"] =
                (project.findProperty("dalaliSignHost") as String?) ?: "dalali.co.tz"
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
