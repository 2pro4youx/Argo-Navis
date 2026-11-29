[← Back to Main README](../../README.md)

<div align="center">

<table align="center">
<tr>
<td>
<pre>
 █████╗ ██████╗  ██████╗  ██████╗      █████╗ ██╗     ███████╗██████╗ ████████╗
██╔══██╗██╔══██╗██╔════╝ ██╔═══██╗    ██╔══██╗██║     ██╔════╝██╔══██╗╚══██╔══╝
███████║██████╔╝██║  ███╗██║   ██║    ███████║██║     █████╗  ██████╔╝   ██║   
██╔══██║██╔══██╗██║   ██║██║   ██║    ██╔══██║██║     ██╔══╝  ██╔══██╗   ██║   
██║  ██║██║  ██║╚██████╔╝╚██████╔╝    ██║  ██║███████╗███████╗██║  ██║   ██║   
╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝  ╚═════╝     ╚═╝  ╚═╝╚══════╝╚══════╝╚═╝  ╚═╝   ╚═╝   
</pre>
</td>
</tr>
</table>

### 🚨 **OEM-Grade Android Emergency Alert & Evacuation Layer (`com.argo.alert`)**
*Direct-boot takeover, constant-time HMAC-SHA256 verification, offline metric radar routing, and dead-man rescue escalation.*

---

[![Platform](https://img.shields.io/badge/Platform-Android_8.0%2B_(API_26--34)-3DDC84?style=for-the-badge&logo=android&logoColor=white)](https://developer.android.com/)
[![Kotlin](https://img.shields.io/badge/Kotlin-2.0.20-7F52FF?style=for-the-badge&logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![Jetpack Compose](https://img.shields.io/badge/UI-Jetpack_Compose-4285F4?style=for-the-badge&logo=jetpackcompose&logoColor=white)](https://developer.android.com/jetpack/compose)
[![Security](https://img.shields.io/badge/Crypto-HMAC--SHA256-FF3B30?style=for-the-badge&logo=lock&logoColor=white)](#-cryptographic-verification-pipeline)
[![Dependencies](https://img.shields.io/badge/3P_SDKs-Zero_(Pure_Android)-0F172A?style=for-the-badge)](#%EF%B8%8F-architecture--source-map)

[📌 Overview](#-overview) • [🚀 Release Update](#-release-update--ui-upgrades-firebase-auth--security-infrastructure) • [⚡ Core Capabilities](#-core-capabilities) • [🔐 Verification Pipeline](#-cryptographic-verification-pipeline) • [🔄 Evacuation State Machine](#-evacuation-state-machine) • [🏗️ Architecture](#%EF%B8%8F-architecture--source-map) • [🚀 Getting Started](#-getting-started) • [📡 Wire Contract](#-backend-wire-contract) • [🛡️ Security Infrastructure](#%EF%B8%8F-security-infrastructure)

</div>  

---

## 📌 Overview

**Argo Alert** (`com.argo.alert`) is a native **Kotlin + Jetpack Compose** emergency life-safety layer built with **zero third-party runtime dependencies**. Instead of relying on passive push notifications that get buried, silenced by Do Not Disturb, or blocked by Google Play Services outages, Argo Alert operates directly on core Android platform APIs (`Service`, `DevicePolicyManager`, `LocationManager`, `AudioTrack`, `javax.crypto`, and `HttpURLConnection`).

When a cryptographically signed, geofenced disaster alert arrives, the app:
1. 🔓 **Wakes the screen and overrides the lock screen & DND** in kiosk lock-task mode.
2. 🔊 **Drives a dual-tone `960 Hz / 720 Hz` hardware alarm siren** with accessibility vibration and flashing red visuals.
3. 🧭 **Projects the nearest relief shelters** onto a zero-network `cos(lat)` metric Canvas map with disaster-specific instructions.
4. ⏱️ **Runs a dead-man's check-in countdown** that automatically escalates GPS telemetry to rescue dispatch if the user stops responding.

---

## 🚀 Release Update — UI Upgrades, Firebase Auth & Security Infrastructure

### ✨ UI Changes, Upgrades & Firebase Update
- 🚨 **High-Contrast SOS Control:** Replaced the plain text `"Emergency call 112"` link in `AlertActivity.kt` with a bordered, high-visibility **`CALL 112 (SOS)`** action button across both Screen 1 (Takeover) and Screen 2 (Evacuation Guidance).
- ⚠️ **Security Diagnostic Banner:** Added an **Alert Verification Warning** (`securityDiagnostic`) status row in `MainActivity.kt` (`BootstrapScreen`) to surface HMAC, replay, or missing-secret diagnostics directly on-device.
- 🧭 **Offline Shelter Resolution:** Added `LocalShelterResolver.kt` to resolve nearby evacuation shelters locally even before or alongside gateway updates.
- 🔐 **Firebase Anonymous Auth & UID-Scoped Sync:** Upgraded `EventClient.kt` to authenticate via Firebase Anonymous Auth (`ensureFirebaseAuth()`) and route device telemetry and events under UID-scoped paths (`/devices/$uid`, `/events/$uid`), with automatic token refresh on `401`/`403` and `BuildConfig.DEBUG` gating for local HTTP presets (`USB 127.0.0.1` / `Emu 10.0.2.2`).
- ⏱️ **Jittered Exponential Backoff:** Replaced fixed 2-second polling in `AlertService.kt` with jittered exponential backoff (`2s` up to `30s`) on gateway failures, plus immediate reset on manual poll.

### 🧩 Android UI Fixture & Lifecycle Updates
- 📍 **GPS Container Overflow Fix:** Fixed the GPS/evacuation map container (`StreetEvacuationMap` in `AlertActivity.kt` and `StreetMap.kt`) that previously overflowed over surrounding UI elements by constraining the container to `weight(0.60f)` with `Modifier.clipToBounds()` and enforcing `clipChildren`, `clipToPadding`, and `clipToOutline` on `MapView`.
- 🗺️ **Split-Pane Panel Isolation:** Paired the clipped top container with a `weight(0.40f)` + `clipToBounds()` bottom protocol/check-in panel and solid background (`0xFF090B0E`) in `AlertActivity.kt` so map tiles never bleed over evacuation instructions or the check-in ring.
- 🧹 **Clean Takeover Teardown:** Added `AlertService.cancelAlarmNotification(this)` on `AlertActivity` launch, reactive `AlertStateHolder.state` collection + `onResume()` verification, and `finishAndRemoveTask()` so `ALL_CLEAR` cleanly dismisses the takeover activity and removes it from Recents.
- ⏳ **30-Minute Lock-Task Safety Cap:** Added `MAX_LOCK_TASK_DURATION_MS` (`30m`) in `AlertActivity.kt` to automatically release kiosk `LockTask` mode (`LOCK_TASK_TIMEOUT`) if an alert remains un-cleared.

### 🐛 Stability & Build Fixes
- 🔧 **Fixed Android Studio APK / Test Build Failure:** Resolved a `compose-bom` version conflict (`2026.02.01` vs `2024.09.03`) between `gradle/libs.versions.toml` and `app/build.gradle.kts` that caused `:app:assembleDebugAndroidTest` tasks to fail.
- 🔒 **Fixed Control Room Deadlock & Reset Race:** Replaced non-reentrant `threading.Lock()` with `threading.RLock()` and added epoch/reset guards in `ArgoNavisSimulation.py`.

### ⚡ Quick Start
1. Ensure your existing `Python File/.env` (see `Python File/.env.example`) or `local.properties` sets `ARGO_HMAC_SECRET`, `ARGO_FIREBASE_URL`, and `FIREBASE_API_KEY` (now strictly enforced with zero fallback keys), then build/install `app-debug.apk`.
2. Start the PC control room:
   ```bash
   python "Python File/ArgoNavisSimulation.py" server --port 8000
   ```
3. Open `http://localhost:8000` in your browser to monitor your device and dispatch alerts wirelessly.

---

## ⚡ Core Capabilities

<table>
<tr>
<td width="50%" valign="top">

### 🛑 Zero-Compromise Device Takeover
- 🔋 **Direct-Boot Aware**: Launches via `LOCKED_BOOT_COMPLETED` (`directBootAware="true"`) before the user unlocks their phone.
- 🔒 **Lock-Task Kiosk Mode**: Uses `AdminReceiver` (`DeviceAdminReceiver`) to whitelist `com.argo.alert` for `startLockTask()`, blocking accidental dismissal.
- 💡 **Lock Screen & Overlay Bypass**: Wakes display (`turnScreenOn`), renders over keyguard (`showWhenLocked`), and includes a `FullScreenIntent` notification fallback.
- ⚡ **5% Reserve Power Mode**: Detects `BatteryManager` levels `<= 5%` and emits `RESERVE_POWER_ACTIVE` while preserving alert delivery.

</td>
<td width="50%" valign="top">

### 🔊 Hardware Siren & Accessibility
- 🎵 **Synthesized `USAGE_ALARM` Siren**: `SirenController` generates an alternating **960 Hz / 720 Hz** tone (400 ms half-cycle) directly via `AudioTrack`.
- 📢 **Volume Override**: Automatically raises the system alarm stream to maximum on takeover, then steps down to quiet (`20%`) or paused mode during evacuation.
- 📳 **Tactile & Visual Alerts**: Paired repeating `VibrationEffect` patterns and high-contrast flashing red Screen 1 UI for deaf / hard-of-hearing accessibility.
- 📞 **One-Tap `112` Dialer**: Direct `Intent.ACTION_DIAL` emergency button (`tel:112`) accessible over the lock screen.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🧭 Offline Radar & Shelter Guidance
- 🛰️ **Pure `LocationManager` GPS**: Arbitrates `GPS_PROVIDER` and `NETWORK_PROVIDER` fixes without Google Play Services, rejecting invalid `(0.0, 0.0)` fixes.
- 📐 **Isotropic Metric Canvas Map**: Custom Jetpack Compose `Canvas` projection with `cos(lat)` scaling, scale bar, North indicator, and zero map-tile dependencies.
- 🏥 **Nearest Shelter Vector**: Uses spherical Haversine math to highlight the closest shelter and draw the evacuation bearing/walking path.

</td>
<td width="50%" valign="top">

### ⏱️ Dead-Man Check-In & Auto-SOS
- 🔄 **Animated Countdown Ring**: Large circular **CHECK-IN** control in Screen 2 with color-coded urgency (`Green → Amber < 10s → Red`).
- 🔔 **Low-Timer Chirp**: Re-engages quiet siren prompts when less than 10 seconds remain.
- 🆘 **Automatic Rescue Escalation**: If the countdown reaches `0s`, broadcasts `ESCALATED` with live GPS coordinates to the control room.
- ✅ **Signed Release**: Device only returns to standby upon receiving an HMAC-signed `ALL_CLEAR` token.

</td>
</tr>
</table>

---

## 🔐 Cryptographic Verification Pipeline

Every payload polled from `GET /api/device/poll` passes through **6 deterministic gates** inside `AlertService.kt` before any takeover occurs:

```mermaid
flowchart LR
    GW["📡 Alert Gateway<br/>10.0.2.2:8000"] -->|"1. Poll every 2s"| SRV["⚙️ AlertService.kt<br/>ALERT_RECEIVED"]
    SRV --> SIG{"2. HMAC-SHA256<br/>MessageDigest.isEqual"}
    SIG -->|"❌ Invalid"| FAIL["🛡️ Drop Payload<br/>SIGNATURE_FAIL"]
    SIG -->|"✅ Valid"| GEO{"3. Haversine Geofence<br/>dist ≤ radius_km?"}
    GEO -->|"❌ Outside / No GPS"| OUT["📍 Ignore Alert<br/>OUT_OF_REGION"]
    GEO -->|"✅ Inside Zone"| BAT{"4. Battery ≤ 5%?"}
    BAT -->|"Yes"| RES["🪫 Log RESERVE_POWER_ACTIVE"]
    BAT -->|"No"| WAKE
    RES --> WAKE["🚨 5. SIREN_ON<br/>Launch AlertActivity"]
```

---

## 🔄 Evacuation State Machine

```mermaid
stateDiagram-v2
    [*] --> Standby: Boot / AlertService Polling (2s)
    Standby --> Screen1_Takeover: Verified In-Region Alert (SIREN_ON)

    state Screen1_Takeover {
        [*] --> FlashingRedAlert: 960/720 Hz Full Siren
        FlashingRedAlert --> EmergencyCall: Tap "Emergency call 112"
        FlashingRedAlert --> SlideUnlocked: Slide to Evacuate
    }

    Screen1_Takeover --> Screen2_Evacuation: SLIDER_CONFIRMED + NEAREST_SHELTER

    state Screen2_Evacuation {
        [*] --> GuidanceActive: Quiet Siren + Metric Radar
        GuidanceActive --> CheckInReset: Tap CHECK-IN (Siren Paused)
        CheckInReset --> LowTimerWarning: Remaining < 10s (Quiet Chirp)
        LowTimerWarning --> CheckInReset: Tap CHECK-IN
        LowTimerWarning --> EscalatedSOS: Timer Hits 0s (ESCALATED)
        EscalatedSOS --> CheckInReset: Late Check-In
    }

    Screen1_Takeover --> Standby: Signed ALL_CLEAR
    Screen2_Evacuation --> Standby: Signed ALL_CLEAR
```

---

## 🏗️ Architecture & Source Map

```text
app/src/main/
├── 📄 AndroidManifest.xml                     # directBootAware, specialUse FGS, emergency permissions
├── 📁 res/
│   ├── 📁 values/
│   │   ├── strings.xml                        # App label ("Argo Alert") & notification channel names
│   │   └── themes.xml                         # Fullscreen dark emergency theme + cutout support
│   └── 📁 xml/
│       ├── device_admin_receiver.xml          # DeviceAdminReceiver lock-task policy metadata
│       └── network_security_config.xml        # Cleartext HTTP scoped strictly to 10.0.2.2
└── 📁 java/com/argo/alert/
    ├── 🛡️ AdminReceiver.kt                   # Device Owner LockTask whitelisting
    ├── 🚨 AlertActivity.kt                   # Compose Screen 1 takeover + Screen 2 map, protocols & check-in
    ├── 📦 AlertModels.kt                     # Domain models & org.json parsers for poll & alert payloads
    ├── ⚙️ AlertService.kt                    # START_STICKY FGS: 2s polling, WakeLock & 6-gate pipeline
    ├── 🔄 AlertStateHolder.kt                # Thread-safe StateFlow store syncing service & Compose UI
    ├── 🔌 BootReceiver.kt                    # LOCKED_BOOT_COMPLETED & BOOT_COMPLETED auto-start
    ├── 🔐 CryptoAndGeo.kt                    # Constant-time HMAC-SHA256, Haversine & nearest shelter
    ├── 📍 DeviceTelemetry.kt                 # LocationManager arbitration & BatteryManager level reader
    ├── 🌐 EventClient.kt                     # Zero-dep HttpURLConnection client (/poll & /event)
    ├── 📱 MainActivity.kt                    # Diagnostic setup screen (permissions, Device Owner, service)
    └── 🔊 SirenController.kt                 # AudioTrack 960/720 Hz USAGE_ALARM & Vibrator controller
```

---

## ⚙️ Tech Stack & Requirements

| Component | Specification |
| :--- | :--- |
| **Language & UI** | Kotlin `2.0.20` · Jetpack Compose BOM `2024.09.03` · Material 3 |
| **Build System** | Android Gradle Plugin `8.5.2` · JDK `17` |
| **SDK Targets** | `minSdk = 26` (Android 8.0 Oreo) · `targetSdk = 34` (Android 14) |
| **External Libraries** | **None** — 100% Android Framework & Java Standard Library |
| **Companion Gateway** | HTTP Server on port `8000` (`http://10.0.2.2:8000` on Android Emulator) |

---

## 🚀 Getting Started

### 1️⃣ Build & Install Debug APK
```bash
./gradlew assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

### 2️⃣ Provision Device Owner *(Optional — Enables Seamless Kiosk Lock-Task)*
Run on a fresh emulator or device with no signed-in accounts so `startLockTask()` pins `AlertActivity` without confirmation:
```bash
adb shell dpm set-device-owner com.argo.alert/.AdminReceiver
```

### 3️⃣ Grant Runtime Permissions & Inject Mock GPS
```bash
adb shell pm grant com.argo.alert android.permission.ACCESS_FINE_LOCATION
adb shell pm grant com.argo.alert android.permission.ACCESS_COARSE_LOCATION
adb shell pm grant com.argo.alert android.permission.POST_NOTIFICATIONS
adb shell appops set com.argo.alert SYSTEM_ALERT_WINDOW allow

# Inject a GPS coordinate into LocationManager (longitude latitude)
adb emu geo fix 139.7671 35.6812
```

### 4️⃣ Test Direct Boot & 5% Reserved Battery Mode
```bash
adb shell dumpsys battery set level 4
adb reboot
```

---

## 📡 Backend Wire Contract

### 🔹 Poll Endpoint *(Every 2 Seconds)*
```http
GET /api/device/poll?device=emu1&lat=<lat>&lon=<lon>&battery=<pct>&src=gps
```

<details>
<summary><b>📥 Active Alert JSON Response</b></summary>

```json
{
  "status": "ACTIVE",
  "payload": "{\"alert_id\":\"argo-eq-01\",\"type\":\"EARTHQUAKE\",\"severity\":\"EXTREME\",\"headline\":\"Evacuate unstable structures immediately.\",\"region\":{\"center\":{\"lat\":35.685,\"lon\":139.77},\"radius_km\":15},\"shelters\":[{\"name\":\"Marunouchi Plaza\",\"lat\":35.6838,\"lon\":139.7642}],\"protocol_steps\":[\"Drop, cover, and hold on.\",\"Use stairs only.\"],\"protocol_note\":\"Civil Protection Directive CP-14\",\"checkin_interval_s\":30}",
  "sig": "<hex HMAC-SHA256 of raw payload>"
}
```

</details>

<details>
<summary><b>🟢 Signed All-Clear JSON Response</b></summary>

```json
{
  "status": "CLEARED",
  "alert_id": "argo-eq-01",
  "clear_sig": "<hex HMAC-SHA256 of 'argo-eq-01|CLEARED'>"
}
```

</details>

### 🔹 Event Telemetry Endpoint
```http
POST /api/device/event
Content-Type: application/json
```
```json
{
  "device": "emu1",
  "event": "NEAREST_SHELTER",
  "detail": "shelter=Marunouchi Plaza distance_km=0.39",
  "lat": 35.6812,
  "lon": 139.7671
}
```

**Ordered Lifecycle Events:**
`ALERT_RECEIVED` → `SIGNATURE_OK` / `SIGNATURE_FAIL` → `IN_REGION` / `OUT_OF_REGION` → `RESERVE_POWER_ACTIVE` → `SIREN_ON` → `SLIDER_CONFIRMED` → `NEAREST_SHELTER` → `CHECKIN` / `ESCALATED` → `ALL_CLEAR`

---

## 🛡️ Security Infrastructure

The Android application and companion backend now enforce a hardened, fail-closed security architecture:

- 🔑 **Hardened `.env` Enforcement & Zero Fallback Secrets:** Building on our existing `.env` setup, all hardcoded demo secrets (`SHARED_SECRET`) and committed `firebase-applet-config.json` credentials have been eliminated. `app/build.gradle.kts` strictly injects `ARGO_HMAC_SECRET`, `ARGO_FIREBASE_URL`, `FIREBASE_API_KEY`, and `ARGO_GATEWAY_HOST` from `Python File/.env`, `gradle.properties`, or `local.properties` into `BuildConfig`, and `CryptoAndGeo.verifyHmacSha256()` fails closed if the secret is missing.
- ⏳ **HMAC-First Verification & Replay Protection:** Constant-time HMAC-SHA256 verification (`MessageDigest.isEqual`) runs before device-side signature/telemetry/geofence processing. `CryptoAndGeo.validateTimestampAndNonce()` enforces a `-120s..+60s` UTC skew window and a bounded 100-entry seen-nonce cache on both `ACTIVE` alerts and `CLEARED` tokens (`$alertId|CLEARED|$clearTs|$clearNonce`), emitting `STALE_ALERT` on stale or replayed payloads.
- 🔥 **Firebase Anonymous Auth & UID-Scoped Rules:** `EventClient.kt` authenticates with Firebase Anonymous Auth; `database.rules.json` and `firestore.rules` restrict `/devices/$uid` and `/events/$uid` reads/writes to `auth != null && auth.uid === $uid` while keeping alert nodes read-only to devices.
- 🌐 **TLS Enforcement & URL Allowlisting:** `app/src/main/res/xml/network_security_config.xml` sets `cleartextTrafficPermitted="false"` for release builds (`app/src/debug/res/xml/network_security_config.xml` scopes debug cleartext to `10.0.2.2` / `127.0.0.1`), and `EventClient.isAllowedServerUrl()` blocks non-allowlisted or non-HTTPS URLs in release.
- 🕵️ **Privacy & Release Hardening:** Replaced `Settings.Secure.ANDROID_ID` with app-scoped random device IDs (`ar-<model>-<hex>`), bounded/redacted event `detail` strings, gated debug logs behind `BuildConfig.DEBUG`, enabled R8 minification & resource shrinking (`isMinifyEnabled = true`, `isShrinkResources = true`), and added unit coverage in `SecurityHardeningTest.kt`.

---

<div align="center">
<b>Argo Alert (<code>com.argo.alert</code>)</b> — <i>Built with pure Kotlin &amp; Jetpack Compose for resilient life-safety response.</i>
</div>