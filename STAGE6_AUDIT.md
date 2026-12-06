# TransitMind Stage 6 Audit

Stage 6 implements the planned **forecast at my stop, journey search, crowd sorting, wait-for-next recommendation, and alerts/FCM foundation** on top of Stage 5.

## Implemented
- Journey search now returns journey options with:
  - ETA to the selected origin/boarding stop
  - predicted crowd at boarding
  - up-to-5-stop crowd predictions when synthetic history is available
  - FASTEST / BALANCED / MAX_COMFORT sorting
  - explicit wait-for-next comparison when a later bus is materially less crowded
- Android journey UI:
  - origin/destination stop IDs
  - preference chips
  - loading/error state
  - ETA + boarding crowd side by side
  - route forecast strip
  - recommendation banner
- Alert backend:
  - alert subscriptions with crowd threshold
  - device/FCM token registration endpoint
  - alert event stream over existing SSE channel
  - alert history endpoint
  - alert evaluation after ETM occupancy updates
- Android alerts:
  - persistent local preferences
  - threshold selection
  - backend subscription save
  - recent alert display
  - Firebase Cloud Messaging receive service
  - FCM token registration in prod flavor
- Fake flavor contains deterministic alert data and does not require Firebase configuration.

## Verification
- Backend regression suite: **14 passed**.
- Backend syntax compilation: passed.
- Android APK build was not executed because this environment does not contain an Android SDK/Gradle installation.

## Stage 6 boundaries / known limitations
1. FCM delivery from the backend is provider-adapter ready but not server-sent from this demo backend; the Android client registers and receives FCM messages when a Firebase project is configured.
2. Alert subscriptions are currently held in backend memory; a production deployment should persist them in PostgreSQL.
3. The journey API uses the Stage 4 historical baseline. LightGBM and confidence-band calibration remain Stage 7.
4. The Android map still uses the Stage 5 demo location and public MapLibre demo style; production map provider integration remains a hardening task.
5. Android SSE is still a foundation and should be connected to ViewModels/live UI updates in the hardening pass.
