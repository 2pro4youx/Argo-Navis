# Contributing to ArgoNavis 🚨
Thank you for your interest in contributing to **ArgoNavis** (`com.argo.alert`)!
ArgoNavis originally started as a **hackathon project** built under tight time constraints—so while the core emergency override, cryptographic verification, offline shelter routing, and control room are working end-to-end, there is still plenty of room to polish, refactor, and expand. We are **actively updating and improving the project on a daily basis**, and community contributions are very welcome!
---
## 🧭 Where You Can Help
- **Android Client (`app/src/main/java/com/argo/alert/`):** UI/UX refinements in Jetpack Compose (`AlertActivity.kt`, `MainActivity.kt`), `LocationManager` / `LocalShelterResolver.kt` reliability, battery & Direct Boot edge cases, and unit/instrumentation tests (`SecurityHardeningTest.kt`).
- **Python Control Room (`Python File/ArgoNavisSimulation.py`):** Gateway stability, Firebase RTDB sync, shelter/route caching, and dashboard improvements.
- **Web Simulator (`Web-Build/injector-prototype (2)/`):** Multi-device fleet simulation, map UX (`SatelliteEvacuationMap.tsx`, `SchematicMapCanvas.tsx`), and `argoEngine` test coverage.
- **Documentation & Testing:** Improving setup guides, adding test cases, and reporting bugs.
---
## 🛠️ Local Development Setup
### 1. Fork & Clone
```bash
git clone https://github.com/<your-username>/Argo-Navis.git
cd Argo-Navis
```
### 2. Environment Configuration (`.env` / `local.properties`)
Never commit secrets or `.env` files (enforced by `.gitignore`).
- Copy `Python File/.env.example` to `Python File/.env` and configure `ARGO_HMAC_SECRET`, `ARGO_FIREBASE_URL`, and `FIREBASE_API_KEY` (or set them in `local.properties` / `gradle.properties` for Android builds).
- Release Android builds fail closed if `ARGO_HMAC_SECRET` is missing.
### 3. Running Each Component
**Android App (`com.argo.alert`):**
```bash
./gradlew assembleDebug
./gradlew testDebugUnitTest
```
**Python Control Room:**
```bash
python "Python File/ArgoNavisSimulation.py" server --port 8000
```
Open `http://localhost:8000` in your browser.
**Web Simulator (`Web-Build/injector-prototype (2)`):**
```bash
