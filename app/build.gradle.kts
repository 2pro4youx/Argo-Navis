import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

fun loadArgoConfig(): Map<String, String> {
    val result = mutableMapOf<String, String>()

    fun loadProps(file: java.io.File) {
        if (!file.isFile) return
        val props = Properties()
        file.inputStream().use { props.load(it) }
        props.forEach { (k, v) ->
            val key = k.toString().trim()
            val value = v.toString().trim()
            if (key.isNotEmpty() && value.isNotEmpty()) result[key] = value
        }
    }

    val envFile = rootProject.file("Python File/.env")
    if (envFile.isFile) {
        envFile.readLines().forEach { raw ->
            val line = raw.trim()
            if (line.isNotEmpty() && !line.startsWith("#") && '=' in line) {
                val idx = line.indexOf('=')
                val k = line.substring(0, idx).trim()
                var v = line.substring(idx + 1).trim()
                if (v.length >= 2 &&
                    ((v.startsWith("\"") && v.endsWith("\"")) ||
                        (v.startsWith("'") && v.endsWith("'")))
                ) {
                    v = v.substring(1, v.length - 1)
                }
                if (k.isNotEmpty() && v.isNotEmpty()) result[k] = v
            }
        }
    }

    // Precedence: gradle.properties < local.properties
    loadProps(rootProject.file("gradle.properties"))
    loadProps(rootProject.file("local.properties"))
    return result
}

android {
    namespace = "com.argo.alert"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.argo.alert"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"

        val argoConfig = loadArgoConfig()
        fun esc(s: String) = s.replace("\\", "\\\\").replace("\"", "\\\"")
        buildConfigField("String", "ARGO_FIREBASE_URL", "\"${esc(argoConfig["ARGO_FIREBASE_URL"] ?: "")}\"")
        buildConfigField("String", "FIREBASE_API_KEY", "\"${esc(argoConfig["FIREBASE_API_KEY"] ?: "")}\"")
        buildConfigField("String", "ARGO_HMAC_SECRET", "\"${esc(argoConfig["ARGO_HMAC_SECRET"] ?: "")}\"")
        buildConfigField("String", "ARGO_GATEWAY_HOST", "\"${esc(argoConfig["ARGO_GATEWAY_HOST"] ?: "")}\"")
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("org.osmdroid:osmdroid-android:6.1.18")
    implementation("androidx.activity:activity-compose:1.9.2")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.6")
    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.junit)

    val composeBom = platform(libs.androidx.compose.bom)
    implementation(composeBom)
    androidTestImplementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.foundation:foundation")

    debugImplementation("androidx.compose.ui:ui-tooling")
    debugImplementation(libs.androidx.compose.ui.test.manifest)
}
