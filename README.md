<div align="center">

<pre>
   █████╗ ██████╗  ██████╗  ██████╗ ███╗   ██╗ █████╗ ██╗   ██╗██╗███████╗
  ██╔══██╗██╔══██╗██╔════╝ ██╔═══██╗████╗  ██║██╔══██╗██║   ██║██║██╔════╝
  ███████║██████╔╝██║  ███╗██║   ██║██╔██╗ ██║███████║██║   ██║██║███████╗
  ██╔══██║██╔══██╗██║   ██║██║   ██║██║╚██╗██║██╔══██║╚██╗ ██╔╝██║╚════██║
  ██║  ██║██║  ██║╚██████╔╝╚██████╔╝██║ ╚████║██║  ██║ ╚████╔╝ ██║███████║
  ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝  ╚═════╝ ╚═╝  ╚═══╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
</pre>

### **Mission-Critical Emergency Life-Safety & Evacuation System**
*Autonomous device takeover, tamper-proof early warning, real-time shelter navigation, and automatic rescue escalation.*

---

[![Website](https://img.shields.io/badge/Showcase-Interactive_Website-FF3B30?style=for-the-badge&logo=googlechrome&logoColor=white)](https://argonavis.web.app)
[![Showcase README](https://img.shields.io/badge/Showcase-README-FF3B30?style=for-the-badge&logo=markdown&logoColor=white)](Web-Build/injector-prototype%20(2)/README.md)
[![Android](https://img.shields.io/badge/Platform-Android_8.0+_(API_26+)-3DDC84?style=for-the-badge&logo=android&logoColor=white)]([https://developer.android.com/](https://github.com/2pro4youx/Argo-Navis/releases/tag/debug-unstable-v1))
[![Kotlin](https://img.shields.io/badge/Kotlin-2.0+-7F52FF?style=for-the-badge&logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![Jetpack Compose](https://img.shields.io/badge/UI-Jetpack_Compose-4285F4?style=for-the-badge&logo=jetpackcompose&logoColor=white)](https://developer.android.com/jetpack/compose)
[![Security](https://img.shields.io/badge/Auth-HMAC--SHA256_Signed-critical?style=for-the-badge&logo=lock&logoColor=white)](#-cryptographic-tamper-proofing)
[![Architecture](https://img.shields.io/badge/Architecture-OEM_Emergency_Layer-orange?style=for-the-badge&logo=androidauto&logoColor=white)](#-system-architecture)
[![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE)

[🌐 Showcase Website](https://argonavis.web.app) • [📖 Showcase README](Web-Build/injector-prototype%20(2)/README.md) • [Overview](#-overview) • [Release Update](#-release-update--security-hardening-firebase-auth--ui-fixes) • [Security Updates](#-security-updates) • [Core Capabilities](#-core-capabilities) • [Cryptographic Tamper-Proofing](#-cryptographic-tamper-proofing) • [System Architecture](#-system-architecture) • [Evacuation Flow](#-evacuation-flow--state-machine) • [Getting Started](#-getting-started) • [Control Room Gateway](#-control-room-gateway--simulator) • [Vision](#-the-vision-for-argonavis)

---

</div>

> The debug branch and pre alpha branch have entered end of development. All updates will be made to this branch now.

## 📌 Overview

**ArgoNavis** is a life-safety Android emergency override platform engineered to cut through noise, panic, and confusion during natural catastrophes. Traditional disaster push alerts are passive text notifications easily lost among app notifications, muted by Do Not Disturb, or ignored during critical minutes.

**ArgoNavis functions as an OEM-grade emergency layer:**
When a signed, localized disaster alert is verified, **ArgoNavis commandeers the device**:
1. **Bypasses lockscreens, DND, and ongoing tasks** using full-screen intent and lock-task kiosk enforcement.
2. **Fires a synthesized alternating dual-tone emergency siren** on the hardware alarm stream alongside tactile vibration patterns.
3. **Presents instant, disaster-specific evacuation protocols** (Cyclones, Floods, Tsunamis, Earthquakes, Wildfires).
4. **Calculates the fastest trajectory to nearest relief shelters** rendered on an offline, low-latency schematic radar vector map.
5. **Maintains a dead-man's check-in loop**: if the user becomes unresponsive or trapped, it automatically transmits their exact GPS coordinates, battery reserve, and status to local emergency services and rescue command teams.

---
## 🚀 Release Update — Security Hardening, Firebase Auth & UI Fixes

### ✨ What's New
- 🔐 **HMAC-First & Replay-Protected Verification:** Moved constant-time HMAC-SHA256 verification and replay protection (`-120s..+60s` UTC window + 100-nonce cache) ahead of device-side signature/telemetry processing so unverified payloads are dropped before any device state or location data is exposed.
- 🔑 **Locked-Down `.env` & Zero Hardcoded Secrets:** Building on our existing `.env` configuration, all legacy hardcoded fallback secrets and embedded Firebase config files have been purged—`ARGO_HMAC_SECRET`, `ARGO_FIREBASE_URL`, `FIREBASE_API_KEY`, and `ARGO_GATEWAY_HOST` are now strictly sourced from `Python File/.env`, `gradle.properties`, or `local.properties` into `BuildConfig` (enforced via `.gitignore` and `dotenv`) and fail closed if unconfigured.
- 🛡️ **Firebase Anonymous Auth & Scoped Rules:** Added automatic Firebase Anonymous Authentication in `EventClient.kt` paired with UID-scoped `database.rules.json` and `firestore.rules`.
- 🆔 **Privacy-Preserving Device IDs:** Replaced `Settings.Secure.ANDROID_ID` with persistent, app-scoped random device identifiers (`ar-<model>-<hex>`).
- 🗺️ **Offline Shelter Resolver & UI Upgrades:** Added `LocalShelterResolver.kt`, a high-contrast **`CALL 112 (SOS)`** button, an **Alert Verification Warning** diagnostic banner in `MainActivity.kt`, and a 30-minute `LockTask` safety timeout (`LOCK_TASK_TIMEOUT`).
- ⏱️ **Exponential Backoff Polling:** Added jittered exponential backoff (`2s` up to `30s`) in `AlertService.kt` when the gateway is unreachable.

### 🐛 Bug Fixes
- 🗺️ **Fixed Map/Panel Overlap in Evacuation UI:** Applied `clipToBounds()` and `weight(0.60f)` / `weight(0.40f)` split constraints in `AlertActivity.kt` and clipping flags on `MapView` in `StreetMap.kt`.
- 🧹 **Fixed Clean All-Clear Dismissal:** Added `AlertStateHolder` reactive teardown, `onResume` state checks, notification cancellation, and `finishAndRemoveTask()` on `ALL_CLEAR`.
- 🔧 **Fixed Build & Control Room Stability:** Resolved `compose-bom` version conflicts (`2024.09.03`), `threading.RLock()` deadlocks, and reset race conditions in `ArgoNavisSimulation.py`.

### ⚡ Quick Start
1. Ensure your existing `Python File/.env` (see `Python File/.env.example`) or `local.properties` defines `ARGO_HMAC_SECRET` and Firebase credentials (now strictly required—no fallback secrets remain), then build/install `app-debug.apk`.
2. Start the PC control room:
   ```bash
   python "Python File/ArgoNavisSimulation.py" server --port 8000
   ```
3. Open `http://localhost:8000` in your browser to monitor your device and dispatch alerts wirelessly.

---

## 🛡️ Security Updates

ArgoNavis now enforces a defense-in-depth security model across the Android client, Python gateway, and Firebase backend:

- **Fail-Closed HMAC-SHA256 & Replay Protection:** `CryptoAndGeo.kt` requires a non-empty `BuildConfig.ARGO_HMAC_SECRET` and performs constant-time `MessageDigest.isEqual` verification before parsing or acting on payloads. Both `ACTIVE` alerts and `CLEARED` tokens (`$alertId|CLEARED|$clearTs|$clearNonce`) are checked against a `-120s..+60s` UTC timestamp window and a bounded 100-entry nonce cache (`STALE_ALERT` on replay/skew).
- **TLS Enforcement & Host Allowlisting:** Release builds disable cleartext HTTP (`cleartextTrafficPermitted="false"` in `network_security_config.xml`) and restrict `EventClient.isAllowedServerUrl()` to allowlisted HTTPS hosts (`10.0.2.2` / `127.0.0.1` HTTP presets are gated behind `BuildConfig.DEBUG`).
- **UID-Scoped Firebase Rules & Anonymous Auth:** Devices authenticate anonymously with Firebase Auth; `database.rules.json` and `firestore.rules` enforce `auth != null && auth.uid === $uid` on telemetry/events while keeping alert nodes read-only to devices.
- **Privacy & Kiosk Safeguards:** Removed `ANDROID_ID` tracking in favor of app-scoped random IDs, redacted/bounded event `detail` payloads, enabled R8 minification/resource shrinking for release builds, and added a 30-minute `LockTask` safety cap.
- **Automated Security Tests:** Added `SecurityHardeningTest.kt` to verify fail-closed HMAC checks, replay window/nonce eviction, and URL allowlisting.

---

## ⚡ Core Capabilities

<table>
<tr>
<td width="50%">

### 🛑 Zero-Compromise Device Takeover
* **Hardware & Lock Screen Override**: Automatically wakes display (`turnScreenOn`), draws over keyguard (`showWhenLocked`), and dismisses the lock screen.
* **Kiosk Lock-Task Enforcement**: Disables back navigation, notification pulldowns, recents, and home gestures so the user cannot accidentally close the evacuation screen during a crisis.
* **Direct Boot Aware**: Runs even before the user inputs their post-reboot PIN/pattern.
* **DND Bypass & Hardware Siren**: Synthesizes a piercing 960 Hz / 720 Hz alert siren directly on `AudioAttributes.USAGE_ALARM` with volume override.

</td>
<td width="50%">

### 🧭 Offline Vector Radar & Shelters
* **Real-Time Proximity Computation**: Implements spherical Haversine trigonometry to determine distance and bearing to all gazetted emergency relief shelters.
* **Schematic Radar Canvas**: Custom Jetpack Compose Canvas projection mapping user and shelter positions with zero external tile/network dependencies.
* **High-Visibility Route Vector**: Direct bearing line to the safest relief shelter updated live as the evacuee moves.
* **One-Tap 112 SOS**: Integrated direct dialer launcher to national emergency services.

</td>
</tr>
<tr>
<td width="50%">

### 📋 Authoritative Disaster Protocols
* **Contextual Evacuation Guides**: Tailored, step-by-step NDMA/SDMA-aligned guidelines dynamically loaded based on event taxonomy:
  * 🌊 **Flood**: High ground relocation, avoiding moving water, electrical mains cutoff.
  * 🌀 **Cyclone**: Immediate shelter landfall evacuation, emergency go-bag checklist.
  * 🌊 **Tsunami**: Rapid inland movement, multiple wave surge warnings.
  * 🌋 **Earthquake**: Drop, cover, hold on, open ground protocols, aftershock safety.
  * 🌲 **Wildfire**: Designated route traversal, smoke filtration, register arrival.

</td>
<td width="50%">

### ⏱️ Dead-Man Check-In & Auto-SOS
* **Active Countdown Watchdog**: Configurable interval check-in button with a visual animated sweep ring.
* **Low-Timer Warning**: Soft siren chirps when under 10 seconds to prompt the evacuee to confirm safety.
* **Automatic Emergency Escalation**: If a check-in expires, ArgoNavis triggers an emergency beacon transmitting real-time GPS telemetry, battery levels, and SOS status to the central rescue control room.
* **Low-Power Reserve Mode**: Operates reliably even under critical battery levels (< 5% battery reserve).

</td>
</tr>
</table>

---

## 🔐 Cryptographic Tamper-Proofing

To prevent state-sponsored spoofing, malicious hoaxes, data leakage, and privacy exposure, ArgoNavis verifies the **HMAC-SHA256** signature and **replay window** *before* any device-level signature confirmation, telemetry emission, or geofence evaluation:

```mermaid
flowchart LR
    GW["📡 Alert Gateway\n(Govt / NDMA / Telecom)"] -->|"JSON Payload + HMAC-SHA256\n+ Timestamp & Nonce"| Srv["📲 ArgoAlert Foreground Service"]
    Srv --> Ver{"1. Verify HMAC-SHA256\n(Constant-Time, Fail-Closed)"}
    Ver -->|"❌ Invalid / Missing Secret"| Drop["⚠️ Drop Immediately\nLog SIGNATURE_FAIL\nNo Device Data Leaked"]
    Ver -->|"✅ Valid HMAC"| Rep{"2. Replay Check\n(-120s..+60s & 100-Nonce Cache)"}
    Rep -->|"❌ Stale / Replayed"| Stale["🛑 Discard Payload\nLog STALE_ALERT"]
    Rep -->|"✅ Fresh Payload"| DevSig["🔐 3. Device Auth & SIGNATURE_OK\n(UID-Scoped Session)"]
    DevSig --> Geo{"4. Haversine Geofence\nDistance <= Radius?"}
    Geo -->|"❌ Out of Region"| Ign["ℹ️ Ignore Event\nLog OUT_OF_REGION"]
    Geo -->|"✅ Inside Impact Zone"| Wake["🚨 5. Trigger Emergency Takeover\nStart Siren & Lock-Task"]
```

* **HMAC Before Device Signature (Privacy-First):** Unauthenticated or tampered payloads are rejected at Gate 1 before device-level `SIGNATURE_OK` / geofence evaluation or telemetry exposure, preventing data leakage and probing.
* **Constant-Time Verification & Replay Window:** Prevents timing attacks (`MessageDigest.isEqual`) and replay attacks (`-120s..+60s` UTC skew + bounded 100-nonce cache).
* **Cryptographic All-Clear:** The takeover cannot be dismissed by unauthorized entities; it requires a signed, timestamped, and nonce-protected `$alertId|CLEARED|$clearTs|$clearNonce` token to gracefully release the device.

---

## 🔄 Evacuation Flow & State Machine

```mermaid
stateDiagram-v2
    [*] --> Idle: Boot Completed / Service Active
    Idle --> Alerting: Verified Alert Received (In-Region)
    
    state Alerting {
        [*] --> PulsingRedScreen: USAGE_ALARM Siren On
        PulsingRedScreen --> SlideToEvacuate: User Slides Bar
    }

    Alerting --> Evacuating: Slider Confirmed
    
    state Evacuating {
        [*] --> GuidanceActive: Siren Down to Quiet Mode
        GuidanceActive --> CheckInCycle: Timer Running
        CheckInCycle --> CheckInCycle: User Taps "CHECK-IN" (Resets Timer)
        CheckInCycle --> LowTimerWarning: Remaining < 10s (Chirp Resumed)
        LowTimerWarning --> CheckInCycle: User Taps "CHECK-IN"
        LowTimerWarning --> Escalated: Timer Hits 0s (Missed Check-In)
    }

    state Escalated {
        [*] --> TransmitSOS: Live GPS Broadcasted
        TransmitSOS --> RescueDispatched: Rescue Control Room Alerted
        RescueDispatched --> GuidanceActive: User Checks In Late
    }

    Alerting --> Idle: Verified ALL-CLEAR Token Received
    Evacuating --> Idle: Verified ALL-CLEAR Token Received
    Escalated --> Idle: Verified ALL-CLEAR Token Received
```

---

## 🏗️ System Architecture

```
app/src/main/java/com/argo/alert/
├── AdminReceiver.kt       # DeviceAdminReceiver: LockTask whitelist & kiosk owner
├── AlertActivity.kt       # Compose UI: Emergency Takeover, Map Canvas, Protocol & Check-in
├── AlertModels.kt         # Domain models: AlertPayload, Shelter, GeoPoint, JSON Parser
├── AlertService.kt        # Foreground service: 2s HTTP polling, WakeLock, notification channels
├── AlertStateHolder.kt    # Thread-safe StateFlow store for UI and service synchronization
├── BootReceiver.kt        # Direct-Boot & LOCKED_BOOT_COMPLETED receiver
├── CryptoAndGeo.kt        # HMAC-SHA256 signature verification & Haversine distance calculations
├── DeviceTelemetry.kt     # GPS LocationManager & BatteryManager integration
├── EventClient.kt         # HTTP gateway client: telemetry, heartbeat, event reporting
├── MainActivity.kt        # Diagnostic launcher: setup, permission verification & mock tooling
└── SirenController.kt     # Low-level AudioTrack dual-tone synthesis & VibratorManager
```

---

## 🚀 Getting Started

### Prerequisites
* **Android Studio**: Koala / Iguana or later
* **Android SDK**: Min SDK 26 (Android 8.0 Oreo), Target SDK 34 (Android 14)
* **JDK**: Version 17
* **Python**: Python 3.8+ (for running the demo Alert Gateway & Control Room)

### 1. Clone & Build
```bash
# Clone the repository
git clone https://github.com/2pro4youx/ArgoNavis.git
cd ArgoNavis

# Build debug APK via Gradle Wrapper
./gradlew assembleDebug
```

### 2. Device Administration & Permissions Setup
To enable true emergency kiosk hijacking (`LockTaskMode`), the app can be provisioned as a Device Owner on dedicated devices or granted Device Administrator rights:

```bash
# Install to connected device / emulator
adb install -r app/build/outputs/apk/debug/app-debug.apk

# (Optional) Grant Device Owner permissions for seamless Lock-Task Kiosk
adb shell dpm set-device-owner com.argo.alert/.AdminReceiver

# Grant required runtime permissions
adb shell pm grant com.argo.alert android.permission.ACCESS_FINE_LOCATION
adb shell pm grant com.argo.alert android.permission.ACCESS_COARSE_LOCATION
adb shell pm grant com.argo.alert android.permission.POST_NOTIFICATIONS
adb shell appops set com.argo.alert SYSTEM_ALERT_WINDOW allow
```

---

## 🖥️ Control Room Gateway & Simulator

The project includes `argo_sim.py`, an all-in-one command center and telemetry server using Python's standard library.

```bash
# Start the Alert Gateway and Rescue Control Room
python argo_sim.py server --port 8000
```
Open **`http://localhost:8000`** in any browser to access the live dashboard.

---

## 🔮 The Vision for ArgoNavis

The long-term vision of **ArgoNavis** is to transcend standard user-installed applications and become a permanent, universally adopted **Bootloader-Level Emergency Life-Safety Layer** pre-integrated into every smartphone worldwide:

1. **Native Bootloader-Level Integration & Zero Setup**:
   * **Pre-installed Out of the Box**: Shipped at the silicon, firmware, and OEM bootloader level (AOSP / Linux microkernel integration) before the device ever reaches the consumer.
   * **Zero User Setup Required**: Citizens never need to download an application, register an account, configure push channels, or grant complex runtime permissions. From the very first boot, the phone is permanently primed to protect human life.
   * **Continuous Guardian Baseline**: As long as the phone is operating, ArgoNavis vigilantly listens to authenticated emergency broadcasts and triggers life-safety interventions the moment danger threatens the owner's coordinates.

2. **Autonomous Power Reallocation & The 5–10% Battery Reservation**:
   * **Deep Power Management Architecture**: By redefining the Power Management IC (PMIC) and low-level shutdown firmware, modern smartphones will reserve a protected **5% to 10% slice of maximum battery capacity** exclusively for ArgoNavis.
   * **Active Protection When the Phone is "Switched Off"**: When standard Android or iOS declares 0% battery and enters a normal shutdown state, the device does not cut power completely. Instead, it enters an ultra-low-quiescent-current **Emergency Standby Sub-State**.
   * **Minimal Energy Flow to GPS & Trigger Subsystems**: Minimal power continues to trickle to the GNSS/GPS baseband receiver, low-power broadcast radio (Cell Broadcast / FM / Satellite alert listener), and the emergency audio amplifier.
   * **Life-Saving Alarms on "Dead" Phones**: If a catastrophic earthquake, cyclone, flash flood, or tsunami occurs while the phone is ostensibly "powered off" or dead, the ArgoNavis hardware interrupt wakes the critical alarm circuit, sounds the evacuation siren, powers on high-contrast guidance, and broadcasts rescue coordinates—ensuring that citizens are alerted and rescued even when they thought their phone had no battery remaining.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE) — engineered for humanitarian life-safety, public resilience, and emergency response research.

<div align="center">
<b>ArgoNavis</b> — <i>Guiding humanity through the storm.</i>
</div>
