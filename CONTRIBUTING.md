<div align="center">

# 🤝 Contributing to ArgoNavis
### *From hackathon sprint to daily-maintained humanitarian life-safety infrastructure.*

[![Showcase](https://img.shields.io/badge/Showcase-argonavis.web.app-FF3B30?style=for-the-badge&logo=googlechrome&logoColor=white)](https://argonavis.web.app)
[![Android](https://img.shields.io/badge/Android-Kotlin_%2B_Compose-3DDC84?style=for-the-badge&logo=android&logoColor=white)](app/src/main/java/com/argo/alert)
[![Python](https://img.shields.io/badge/Gateway-Python_Stdlib-3776AB?style=for-the-badge&logo=python&logoColor=white)](Python%20File/ArgoNavisSimulation.py)
[![Security](https://img.shields.io/badge/Security_Policy-SECURITY.md-critical?style=for-the-badge&logo=lock&logoColor=white)](SECURITY.md)

[Why Contribute](#-why-contribute) • [Where to Help](#-where-you-can-help) • [Local Setup](#%EF%B8%8F-local-development-setup) • [Pre-PR Checks](#-before-opening-a-pull-request) • [PR Guidelines](#-pull-request-guidelines) • [Bugs & Security](#-reporting-bugs--security-issues)

</div>

---

## 🚀 Why Contribute

**ArgoNavis** (`com.argo.alert`) started as a **hackathon project** built under tight time constraints. While the core emergency device takeover, HMAC-first verification, offline shelter routing, and multi-device control room are working end-to-end, we are **actively updating and improving the codebase on a daily basis**. Every bug fix, refactor, test, and UI improvement helps make this platform more resilient.

---

## 🧭 Where You Can Help

<table>
<tr>
<td width="50%" valign="top">

### 📱 Android Client (`app/src/main/java/com/argo/alert/`)
- Jetpack Compose UI/UX refinements in `AlertActivity.kt` and `MainActivity.kt`
- `LocationManager` & `LocalShelterResolver.kt` reliability
- Battery reserve (`<= 5%`) & Direct Boot edge cases
- Unit & instrumentation tests (`SecurityHardeningTest.kt`)

</td>
<td width="50%" valign="top">

### 🌐 Web Simulator & Python Gateway
- **Python Control Room (`Python File/ArgoNavisSimulation.py`):** Gateway stability, Firebase RTDB sync, shelter/route caching, and dashboard UX
- **Web Simulator (`Web-Build/injector-prototype (2)/`):** Multi-device fleet simulation, map UX (`SatelliteEvacuationMap.tsx`, `SchematicMapCanvas.tsx`), and `argoEngine.test.ts` coverage
- **Docs & QA:** Setup guides, test cases, and reproducible bug reports

</td>
</tr>
</table>

---

## 🛠️ Local Development Setup

### 1️⃣ Fork & Clone
```bash
git clone https://github.com/<your-username>/Argo-Navis.git
cd Argo-Navis
```

### 2️⃣ Environment Configuration (`.env` / `local.properties`)
> [!IMPORTANT]
> Never commit secrets, `.env`, or `local.properties` files (enforced by `.gitignore`). Release Android builds fail closed if `ARGO_HMAC_SECRET` is missing.

- Copy `Python File/.env.example` to `Python File/.env` and set `ARGO_HMAC_SECRET`, `ARGO_FIREBASE_URL`, and `FIREBASE_API_KEY` (or configure them in `local.properties` / `gradle.properties` for Android builds).

### 3️⃣ Run Each Component

| Component | Command | Notes |
| :--- | :--- | :--- |
| **Android App** | `./gradlew assembleDebug` | Builds `app-debug.apk` (`com.argo.alert`) |
| **Python Control Room** | `python "Python File/ArgoNavisSimulation.py" server --port 8000` | Dashboard available at `http://localhost:8000` |
| **Web Simulator** | `cd "Web-Build/injector-prototype (2)" && npm install && npm run dev` | Local Vite dev server with multi-device fleet simulator |

---

## ✅ Before Opening a Pull Request

Run the verification checks for whichever part of the stack you modified:

```bash
# Android unit tests (includes SecurityHardeningTest.kt)
./gradlew testDebugUnitTest

# Python syntax check
python -m py_compile "Python File/ArgoNavisSimulation.py"

# Web simulator typecheck, production build & engine tests
cd "Web-Build/injector-prototype (2)"
npm run lint
npm run build
npx tsx --test src/core/argoEngine.test.ts
```

---

## 📋 Pull Request Guidelines

1. **Keep PRs focused:** One fix, feature, or cleanup per PR makes daily reviews fast.
2. **Keep secrets & artifacts out of Git:** Never commit `.env`, `local.properties`, `node_modules/`, `dist/`, or hardcoded keys.
3. **Preserve security invariants:** Do not weaken HMAC-first verification, `-120s..+60s` / nonce replay protection, TLS-only release config, or UID-scoped Firebase rules.
4. **Show your work:** Include a concise summary, test results, and screenshots/screen recordings for UI changes.

---

## 🐛 Reporting Bugs & Security Issues

- **Bugs & Feature Ideas:** Open a [GitHub Issue](https://github.com/2pro4youx/Argo-Navis/issues) or start a thread in **GitHub Discussions** with reproduction steps, device/OS version, and event logs (`SIGNATURE_FAIL`, `STALE_ALERT`, `OUT_OF_REGION`, `ESCALATED`).
- **Security Vulnerabilities:** **Do not** report them in public Issues or Discussions—follow [SECURITY.md](SECURITY.md) to report privately.

---

<div align="center">
<b>Thanks for helping turn a hackathon sprint into an everyday-maintained life-safety platform.</b> 🌍
</div>
