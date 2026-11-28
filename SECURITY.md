<div align="center">

# 🛡️ ArgoNavis Security Policy
### *Fail-closed cryptographic verification, zero hardcoded secrets, and privacy-first emergency telemetry.*

[![Security](https://img.shields.io/badge/Auth-HMAC--SHA256_%2B_Replay_Guard-critical?style=for-the-badge&logo=lock&logoColor=white)](#-security-architecture-highlights)
[![Transport](https://img.shields.io/badge/Transport-TLS_Enforced_(Release)-0F172A?style=for-the-badge&logo=letsencrypt&logoColor=white)](#-security-architecture-highlights)
[![Report](https://img.shields.io/badge/Report_Privately-GitHub_Advisories-FF3B30?style=for-the-badge&logo=github&logoColor=white)](https://github.com/2pro4youx/Argo-Navis/security/advisories/new)

[Supported Versions](#-supported-versions) • [Security Architecture](#-security-architecture-highlights) • [Reporting a Vulnerability](#-reporting-a-vulnerability) • [Response SLA](#-response-timeline)

</div>

---

## 📦 Supported Versions

Security updates and hardened builds are actively maintained on the latest `main` branch and current release line:

| Component / Version | Supported | Notes |
| :--- | :---: | :--- |
| `main` (Android `v1.0` · Hardened Release) | :white_check_mark: | Includes HMAC-first + replay protection, Firebase Anonymous Auth, UID-scoped rules, TLS-only release config, and R8 minification |
| Legacy unhardened builds *(hardcoded demo secret / cleartext release)* | :x: | Deprecated — upgrade to the latest `main` build with `.env` / `BuildConfig` secret injection |
| Python Control Room (`Python File/ArgoNavisSimulation.py`) | :white_check_mark: | Supported on `main` with `dotenv` configuration |
| Web Simulator (`Web-Build/injector-prototype (2)`) | :white_check_mark: | Supported on `main` (browser-sandboxed simulation) |

---

## 🔐 Security Architecture Highlights

For context when auditing or testing **ArgoNavis**:

<table>
<tr>
<td width="50%" valign="top">

### 🔑 Cryptography & Secret Hygiene
- **HMAC-First & Replay Protection (`CryptoAndGeo.kt`, `AlertService.kt`):** Alerts and `CLEARED` tokens are verified in constant time (`MessageDigest.isEqual`) with a `-120s..+60s` UTC skew window and a 100-nonce cache *before* device-side telemetry or geofence evaluation.
- **Zero Hardcoded Secrets (`app/build.gradle.kts`, `Python File/.env`):** `ARGO_HMAC_SECRET`, `ARGO_FIREBASE_URL`, `FIREBASE_API_KEY`, and `ARGO_GATEWAY_HOST` are injected at build time; verification fails closed if unconfigured.

</td>
<td width="50%" valign="top">

### 🌐 Transport, Auth & Privacy
- **Transport & Firebase Isolation (`network_security_config.xml`, `database.rules.json`, `firestore.rules`):** Release builds enforce HTTPS/TLS (`cleartextTrafficPermitted="false"`) and host allowlisting (`EventClient.isAllowedServerUrl`), paired with Firebase Anonymous Auth and UID-scoped rules (`auth != null && auth.uid === $uid`).
- **Privacy & Kiosk Safeguards:** Uses app-scoped random device IDs (no `Settings.Secure.ANDROID_ID`) and enforces a 30-minute `LockTask` safety timeout (`LOCK_TASK_TIMEOUT`).

</td>
</tr>
</table>

---

## 🚨 Reporting a Vulnerability

> [!CAUTION]
> **Please do not report security vulnerabilities through public GitHub Issues or Discussions.**

If you discover a vulnerability in the Android application, Python gateway, Firebase rules, or web simulator:

1. **Where to report:**
   - **Preferred:** Open a private report via **[GitHub Security Advisories](https://github.com/2pro4youx/Argo-Navis/security/advisories/new)**.
   - **Email:** Send details to **`2pro4youx@gmail.com`** with `[SECURITY]` in the subject line.
2. **What to include:**
   - Affected component/file (e.g., `CryptoAndGeo.kt`, `EventClient.kt`, `database.rules.json`, `ArgoNavisSimulation.py`).
   - Clear reproduction steps or proof-of-concept.
   - Potential impact (e.g., signature bypass, replay, privilege/kiosk escape, or data exposure).

---

## ⏱️ Response Timeline

| Stage | Target SLA | Details |
| :--- | :--- | :--- |
| **Acknowledgment** | Within **48–72 hours** | Confirmation that your report has been received |
| **Triage & Updates** | Every **7 days** | Regular status updates during investigation and patching |
| **Resolution** | Patch on `main` | Confirmed issues are patched and credited in advisory/release notes (or kept anonymous on request). Declined reports (e.g., expected `BuildConfig.DEBUG` behavior) receive a clear explanation. |

---

<div align="center">
<b>ArgoNavis Security</b> — <i>Responsible disclosure keeps emergency infrastructure trustworthy.</i>
</div>
