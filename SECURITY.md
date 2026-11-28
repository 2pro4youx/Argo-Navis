# Security Policy
## Supported Versions
Security updates and hardened builds are actively maintained on the latest `main` branch and current release line:
| Component / Version | Supported | Notes |
| --- | :---: | --- |
| `main` (Android `v1.0` · Hardened Release) | :white_check_mark: | Includes HMAC-first + replay protection, Firebase Anonymous Auth, UID-scoped rules, TLS-only release config, and R8 minification |
| Legacy unhardened builds (hardcoded demo secret / cleartext release) | :x: | Deprecated — upgrade to the latest `main` build with `.env` / `BuildConfig` secret injection |
| Python Control Room (`Python File/ArgoNavisSimulation.py`) | :white_check_mark: | Supported on `main` with `dotenv` configuration |
| Web Simulator (`Web-Build/injector-prototype (2)`) | :white_check_mark: | Supported on `main` (browser sandboxed simulation) |
---
## Security Architecture Highlights
For context when auditing or testing **ArgoNavis**:
- **HMAC-First & Replay Protection (`CryptoAndGeo.kt`, `AlertService.kt`):** Alerts and `CLEARED` tokens are verified in constant time (`MessageDigest.isEqual`) with a `-120s..+60s` UTC skew window and a 100-nonce cache *before* device-side telemetry or geofence evaluation.
- **Zero Hardcoded Secrets (`app/build.gradle.kts`, `Python File/.env`):** `ARGO_HMAC_SECRET`, `ARGO_FIREBASE_URL`, `FIREBASE_API_KEY`, and `ARGO_GATEWAY_HOST` are injected at build time; verification fails closed if unconfigured.
- **Transport & Firebase Isolation (`network_security_config.xml`, `database.rules.json`, `firestore.rules`):** Release builds enforce HTTPS/TLS (`cleartextTrafficPermitted="false"`) and host allowlisting (`EventClient.isAllowedServerUrl`), paired with Firebase Anonymous Auth and UID-scoped rules (`auth != null && auth.uid === $uid`).
- **Privacy & Kiosk Safeguards:** Uses app-scoped random device IDs (no `Settings.Secure.ANDROID_ID`) and enforces a 30-minute `LockTask` safety timeout (`LOCK_TASK_TIMEOUT`).
---
## Reporting a Vulnerability
**Please do not report security vulnerabilities through public GitHub Issues or Discussions.**
If you discover a security vulnerability in the Android application, Python gateway, Firebase rules, or web simulator:
1. **Where to report:**
   - **Preferred:** Open a private report via [GitHub Security Advisories](https://github.com/2pro4youx/Argo-Navis/security/advisories/new).
   - **Email:** Send details to **`2pro4youx@gmail.com`** with `[SECURITY]` in the subject line.
2. **What to include:**
   - Affected component/file (e.g., `CryptoAndGeo.kt`, `EventClient.kt`, `database.rules.json`, `ArgoNavisSimulation.py`).
   - Clear reproduction steps or proof-of-concept.
   - Potential impact (e.g., signature bypass, replay, privilege/kiosk escape, or data exposure).
3. **Response timeline:**
   - **Acknowledgment:** Within **48–72 hours** of receiving your report.
   - **Triage & Updates:** Status updates at least every **7 days** while investigating and preparing a fix.
   - **Resolution:** Confirmed vulnerabilities will be patched on `main` and credited in the release/advisory notes (unless you prefer to remain anonymous). If a report is declined (for example, expected local-debug behavior behind `BuildConfig.DEBUG`), we will explain why.
