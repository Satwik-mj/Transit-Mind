# TransitMind Android commuter app

This is the Kotlin + Jetpack Compose Android client for the current TransitMind backend.

## Screens

- **Map:** displays the Kolkata demo stops and live R1 bus markers.
- **Stops:** shows the Maidan stop's arrivals and typical crowd profile.
- **Journey:** searches a route from origin stop ID to destination stop ID and compares fastest, balanced and least-crowded choices.
- **Alerts:** configures crowd-threshold subscriptions and reads generated alert events.
- **Settings:** application settings screen.

Selecting a bus opens the bus detail view with current stop, occupancy, capacity, crowd label, ETA to the next stop, confidence, freshness and up to five upcoming-stop predictions.

## Build and run

Open this directory in Android Studio. Ensure SDK platform 35 and a compatible JDK/Gradle toolchain are installed. The source has not been APK-built in the preparation environment because it did not have Android SDK tooling.

- `fakeDebug`: offline sample data for a UI walkthrough.
- `prodDebug`: connects to the local FastAPI backend at `http://10.0.2.2:8000` from the standard Android emulator.

Build commands:

```bash
./gradlew :app:assembleFakeDebug
./gradlew :app:assembleProdDebug
```

On Windows, use `gradlew.bat` instead. For a physical phone, change the base URL in `app/src/main/java/com/transitmind/app/MainActivity.kt` to the host computer's LAN IP.

The manifest permits cleartext traffic for the local course demo. Use HTTPS and disable cleartext before a public deployment. Firebase push notifications are optional; the app should open without Firebase configuration, but actual push delivery needs a Firebase project and backend delivery adapter.

For complete instructions, see the root [`README.md`](../README.md).
