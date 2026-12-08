plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.dagger.hilt.android")
    id("com.google.devtools.ksp")
}

android {
    namespace = "com.transitmind.app"
    compileSdk = 36
    defaultConfig {
        applicationId = "com.transitmind.app"; minSdk = 26; targetSdk = 35; versionCode = 1; versionName = "1.0"
        val apiBase = (project.findProperty("TRANSIT_API_URL") as String?) ?: "https://transitmind-api.onrender.com"
        val apiKey = (project.findProperty("TRANSIT_API_KEY") as String?) ?: ""
        buildConfigField("String", "API_BASE_URL", "\"$apiBase\"")
        buildConfigField("String", "API_KEY", "\"$apiKey\"")
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures { compose = true; buildConfig = true }
    buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("debug")
        }
    }
    flavorDimensions += "backend"
    productFlavors {
        create("fake") { dimension = "backend"; buildConfigField("Boolean", "FAKE_DATA", "true") }
        create("prod") { dimension = "backend"; buildConfigField("Boolean", "FAKE_DATA", "false") }
    }
}

dependencies {
    implementation(project(":core")); implementation(project(":feature-map")); implementation(project(":feature-stop")); implementation(project(":feature-journey")); implementation(project(":feature-alerts")); implementation(project(":feature-settings"))
    implementation(platform("androidx.compose:compose-bom:2025.10.00"))
    implementation("androidx.activity:activity-compose:1.11.0")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.navigation:navigation-compose:2.9.5")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.9.4")
    implementation("androidx.room:room-runtime:2.8.3")
    implementation("androidx.room:room-ktx:2.8.3")
    implementation("com.google.dagger:hilt-android:2.57.1")
    implementation(platform("com.google.firebase:firebase-bom:34.5.0"))
    implementation("com.google.firebase:firebase-messaging")
    implementation("androidx.core:core-ktx:1.17.0")
    ksp("com.google.dagger:hilt-compiler:2.57.1")
}
