#!/usr/bin/env python3
"""
argo_sim.py - the "outside world" for the Argo Navis emergency-layer demo.
Python standard library only. Nothing to install.

  python argo_sim.py server            # alert gateway + rescue control room (open http://localhost:8000)
  python argo_sim.py device            # reference device: same logic the Android app must implement
  python argo_sim.py shelters --lat 23.1 --lon 77.4   # test/warm the real-shelter + walking-route lookup

SERVER  = stands in for the government / telecom alert source AND the rescue control room.
DEVICE  = a terminal "phone" that verifies signatures, checks the region, runs the check-in
          timer and escalates. Use it to test the server without Android, and as the fallback
          demo if the emulator misbehaves. The Android app talks to the same HTTP endpoints.
"""
import argparse
from collections import deque
import hashlib
import hmac
import json
import math
import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path
import time
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv(env_path: Path):
    """Load KEY=VALUE pairs from a local .env file into os.environ (stdlib only)."""
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                val = val[1:-1]
            if key and key not in os.environ:
                os.environ[key] = val
    except OSError as e:
        print(f"[env] warning reading .env: {e.__class__.__name__}", flush=True)


_load_dotenv(BASE_DIR / ".env")

_RAW_HMAC_SECRET = os.environ.get("ARGO_HMAC_SECRET", "").strip()
SECRET = _RAW_HMAC_SECRET.encode("utf-8") if _RAW_HMAC_SECRET else b""
FIREBASE_URL = (
    os.environ.get("ARGO_FIREBASE_URL")
    or os.environ.get("FIREBASE_DATABASE_URL")
    or os.environ.get("FIREBASE_URL")
    or ""
).strip().rstrip("/")
FIREBASE_API_KEY = os.environ.get("FIREBASE_API_KEY", "").strip()
FIREBASE_AUTH = (
    os.environ.get("ARGO_FIREBASE_AUTH")
    or os.environ.get("FIREBASE_DATABASE_SECRET")
    or ""
).strip()
SERVICE_ACCOUNT_PATH = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()

MAX_BODY_BYTES = 4096
RATE_LIMIT_MAX = 60
RATE_LIMIT_WINDOW_S = 60.0
MAX_PAST_SKEW_S = 120
MAX_FUTURE_SKEW_S = 60
MAX_SEEN_NONCES = 100

DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
SRC_RE = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
ALLOWED_EVENTS = {
    "ALERT_RECEIVED",
    "SIGNATURE_OK",
    "SIGNATURE_FAIL",
    "STALE_ALERT",
    "OUT_OF_REGION",
    "IN_REGION",
    "RESERVE_POWER_ACTIVE",
    "SIREN_ON",
    "SLIDER_CONFIRMED",
    "NEAREST_SHELTER",
    "CHECKIN",
    "ESCALATED",
    "ALL_CLEAR",
    "LOCK_TASK_TIMEOUT",
}

_SEEN_FB_EVENTS = set()
_ENRICHED_LOCS = set()
_FB_EPOCH = 0
_FB_RESETTING = False
_RATE_BUCKETS = {}
_OAUTH_TOKEN_CACHE = {"token": "", "expires_at": 0.0}
_DEPRECATED_POLL_WARNED = False
OVERPASS_URLS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
SHELTER_CACHE = BASE_DIR / "data" / "shelters_cache.json"
ROUTE_CACHE = BASE_DIR / "data" / "routes_cache.json"
# Free walking routes from the FOSSGIS OSRM demo server (OpenStreetMap data). Fair use: ~1 request/second.
ROUTING_URL = "https://routing.openstreetmap.de/routed-foot/route/v1/foot/{lo1},{la1};{lo2},{la2}?overview=full&geometries=geojson"
WALK_KMH = 5.0
# OpenStreetMap amenity -> label. These are REAL buildings near the user, used as candidate shelters.
# They are not officially designated relief camps; production would use the state SDMA shelter list.
SHELTER_TAGS = {"community_centre": "Community Hall", "townhall": "Town Hall", "school": "School",
                "college": "College", "university": "University", "place_of_worship": "Place of Worship",
                "hospital": "Hospital"}
RESERVE_PCT = 5                      # battery share reserved for the emergency layer (simulated)

CITIES = {"Bhopal": (23.2599, 77.4126), "Chennai": (13.0827, 80.2707),
          "Visakhapatnam": (17.6868, 83.2185), "Guwahati": (26.1445, 91.7362)}
SHELTER_OFFSETS = [(0.012, 0.009, "Govt. Higher Secondary School Relief Camp (demo)", 400),
                   (-0.015, 0.006, "Community Hall Shelter (demo)", 250),
                   (0.004, -0.018, "District Stadium Shelter (demo)", 1200)]
PROTOCOL_NOTE = "SAMPLE TEXT for the demo. Replace with the official NDMA / state SDMA guidelines."
PROTOCOLS = {
    "CYCLONE": ["Move to the nearest cyclone shelter now; do not wait for landfall.",
                "Carry ID, medicines, drinking water, a torch and a charged power bank.",
                "Switch off gas and electricity before you leave.",
                "Stay inside the shelter until the official all-clear."],
    "FLOOD": ["Move to higher ground or the nearest relief camp immediately.",
              "Do not walk or drive through flowing water.",
              "Switch off electricity at the mains if it is safe to do so.",
              "Stay at the shelter until the all-clear."],
    "TSUNAMI": ["Move immediately to high ground or as far inland as you can.",
                "Do not go to the shore to look; waves can arrive in several surges.",
                "Go on foot if roads are jammed.",
                "Stay away from the coast until officials say it is safe."],
    "EARTHQUAKE": ["Drop, cover and hold on until the shaking stops.",
                   "Then move to open ground, away from buildings and power lines.",
                   "Expect aftershocks; do not re-enter damaged buildings.",
                   "Go to the nearest shelter if your home is unsafe."],
    "WILDFIRE": ["Leave now along the designated route, away from the fire.",
                 "Close windows and doors behind you; wear a mask or wet cloth.",
                 "Do not return until authorities allow it.",
                 "Go to the nearest shelter and register your arrival."],
}

LOCK = threading.RLock()
STATE = {"alert": None, "devices": {}, "events": []}


def _require_secret():
    if not SECRET:
        raise SystemExit(
            "ERROR: ARGO_HMAC_SECRET environment variable is required. "
            "Export ARGO_HMAC_SECRET or set it in Python File/.env."
        )


# ------------------------------------------------------------ signing ----
def sign(payload: str) -> str:
    _require_secret()
    return hmac.new(SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def verify(alert: dict) -> bool:
    if not SECRET:
        return False
    return hmac.compare_digest(sign(alert["payload"]), alert.get("sig", ""))


def verify_clear(alert: dict) -> bool:
    if not SECRET:
        return False
    try:
        aid = json.loads(alert["payload"])["alert_id"]
    except Exception:
        return False
    clear_ts = alert.get("clear_ts")
    clear_nonce = alert.get("clear_nonce")
    if not clear_ts or not clear_nonce:
        return False
    return hmac.compare_digest(sign(f"{aid}|CLEARED|{clear_ts}|{clear_nonce}"), str(alert.get("clear_sig", "")))


def _demo_shelters(lat, lon):
    return [{"name": n, "lat": round(lat + dy, 5), "lon": round(lon + dx, 5), "kind": "Demo shelter",
             "distance_km": round(haversine_km(lat, lon, lat + dy, lon + dx), 2)}
            for dy, dx, n, c in SHELTER_OFFSETS]


def fetch_overpass(lat, lon, radius_m):
    """Real buildings around a point from OpenStreetMap (no signup, no key)."""
    amen = "|".join(SHELTER_TAGS)
    q = (f'[out:json][timeout:25];(nwr["amenity"~"^({amen})$"]["name"](around:{radius_m},{lat},{lon}););'
         "out center 80;")
    last = None
    for url in OVERPASS_URLS:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                         headers={"User-Agent": "ArgoNavis-Hackathon/1.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read())["elements"]
        except Exception as e:
            last = e
    raise RuntimeError(f"Overpass unreachable: {last}")


def pick_shelters(elements, lat, lon, n=5, max_per_kind=2):
    cands = []
    for el in elements:
        tags = el.get("tags") or {}
        kind = SHELTER_TAGS.get(tags.get("amenity"))
        c = el.get("center") or el
        la, lo = c.get("lat"), c.get("lon")
        if kind and tags.get("name") and la is not None and lo is not None:
            cands.append((haversine_km(lat, lon, la, lo), tags["name"].strip(), kind, la, lo))
    cands.sort()
    out, counts, seen = [], {}, set()
    for d, name, kind, la, lo in cands:
        if name.lower() in seen or counts.get(kind, 0) >= max_per_kind:
            continue
        seen.add(name.lower())
        counts[kind] = counts.get(kind, 0) + 1
        out.append({"name": f"{name[:34]} ({kind})", "lat": round(la, 5), "lon": round(lo, 5),
                    "kind": kind, "distance_km": round(d, 2)})
        if len(out) == n:
            break
    return out


def _with_distances(items, lat, lon):
    out = []
    for sh in items:
        s = dict(sh)
        s["distance_km"] = round(haversine_km(lat, lon, float(s["lat"]), float(s["lon"])), 2)
        out.append(s)
    out.sort(key=lambda x: x["distance_km"])
    return out


def _nearest_cached_shelters(cache, lat, lon, max_km=5.0):
    best_key, best_d = None, max_km
    for k in cache:
        try:
            k_lat, k_lon = (float(p) for p in k.split(",", 1))
            d = haversine_km(lat, lon, k_lat, k_lon)
            if d <= best_d:
                best_key, best_d = k, d
        except Exception:
            continue
    return _with_distances(cache[best_key], lat, lon) if best_key else None


def find_shelters(lat, lon, n=5):
    """Nearest real buildings. Cached on disk; falls back to nearby cache or demo shelters if offline."""
    key = f"{lat:.3f},{lon:.3f}"
    try:
        cache = json.loads(SHELTER_CACHE.read_text())
    except Exception:
        cache = {}
    if key in cache:
        return _with_distances(cache[key], lat, lon), "OpenStreetMap (cached)"
    try:
        found = []
        for radius in (2500, 6000, 15000):
            found = pick_shelters(fetch_overpass(lat, lon, radius), lat, lon, n)
            if len(found) >= 3:
                break
        if not found:
            raise RuntimeError("no named buildings found nearby")
        cache[key] = found
        SHELTER_CACHE.parent.mkdir(parents=True, exist_ok=True)
        SHELTER_CACHE.write_text(json.dumps(cache, indent=1))
        return found, "OpenStreetMap"
    except Exception as e:
        nearby = _nearest_cached_shelters(cache, lat, lon, max_km=5.0)
        if nearby:
            return nearby, "OpenStreetMap (nearby cache)"
        print(f"[shelters] lookup failed ({e}); using demo shelters", flush=True)
        return _demo_shelters(lat, lon), "DEMO shelters (offline fallback)"


def _thin(pts, n):
    if len(pts) <= n:
        return pts
    step = (len(pts) - 1) / (n - 1)
    return [pts[round(i * step)] for i in range(n)]


def fetch_route(la1, lo1, la2, lo2):
    req = urllib.request.Request(ROUTING_URL.format(la1=la1, lo1=lo1, la2=la2, lo2=lo2),
                                 headers={"User-Agent": "ArgoNavis-Hackathon/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        rt = json.loads(r.read())["routes"][0]
    pts = [[round(la, 5), round(lo, 5)] for lo, la in rt["geometry"]["coordinates"]]
    km = rt["distance"] / 1000
    return {"route": _thin(pts, 70), "route_km": round(km, 2), "route_min": round(km / WALK_KMH * 60)}


def attach_routes(center, shelters, max_n=3):
    """Add a walking route to the nearest shelters. Cached; silently skipped if offline."""
    try:
        cache = json.loads(ROUTE_CACHE.read_text())
    except Exception:
        cache = {}
    out, dirty, last_call, online = [], False, 0.0, True
    for i, sh in enumerate(shelters):
        sh = dict(sh)
        if i < max_n:
            key = f"{center[0]:.4f},{center[1]:.4f}>{sh['lat']:.5f},{sh['lon']:.5f}"
            info = cache.get(key)
            if info is None and online:
                wait = 1.1 - (time.time() - last_call)
                if wait > 0:
                    time.sleep(wait)
                try:
                    info = fetch_route(center[0], center[1], sh["lat"], sh["lon"])
                    cache[key], dirty = info, True
                except Exception as e:
                    print(f"[routes] unavailable ({e}); the app will draw straight lines", flush=True)
                    online, info = False, None
                last_call = time.time()
            sh.update(info or {})
        out.append(sh)
    if dirty:
        ROUTE_CACHE.parent.mkdir(parents=True, exist_ok=True)
        ROUTE_CACHE.write_text(json.dumps(cache))
    return out


def _merge_shelters(*shelter_lists):
    merged = []
    index_by_key = {}
    for slist in shelter_lists:
        for raw in slist:
            sh = dict(raw)
            coord_key = (round(float(sh["lat"]), 4), round(float(sh["lon"]), 4))
            name_key = sh.get("name", "").strip().lower()
            existing_idx = index_by_key.get(coord_key)
            if existing_idx is None and name_key:
                existing_idx = index_by_key.get(name_key)
            if existing_idx is None:
                idx = len(merged)
                merged.append(sh)
                index_by_key[coord_key] = idx
                if name_key:
                    index_by_key[name_key] = idx
            else:
                if len(sh.get("route") or []) > len(merged[existing_idx].get("route") or []):
                    merged[existing_idx] = sh
    return merged


def _collect_region_shelters(center, radius_km, devices):
    """Collect shelters and walking routes for both in-region live devices and alert center."""
    in_region = [
        d for d in devices
        if d.get("lat") is not None and d.get("lon") is not None and d.get("src") != "none"
        and haversine_km(center[0], center[1], float(d["lat"]), float(d["lon"])) <= radius_km
    ]
    in_region.sort(key=lambda d: d.get("last_seen") or 0, reverse=True)

    origins = []
    for d in in_region:
        pt = (float(d["lat"]), float(d["lon"]))
        if all(haversine_km(pt[0], pt[1], o[0], o[1]) > 1.5 for o in origins):
            origins.append(pt)
        if len(origins) >= 4:
            break

    if all(haversine_km(center[0], center[1], o[0], o[1]) > 1.5 for o in origins):
        origins.append((float(center[0]), float(center[1])))

    all_lists = []
    sources = []
    for orig in origins:
        found, src = find_shelters(orig[0], orig[1], n=5)
        found = attach_routes(orig, found, max_n=3)
        all_lists.append(found)
        if src not in sources:
            sources.append(src)

    merged = _merge_shelters(*all_lists) if all_lists else _demo_shelters(*center)
    return merged, " + ".join(sources) if sources else "demo"


def _maybe_enrich_alert_for_device(dev_lat, dev_lon, src=None):
    """If an in-region device has no shelter within 5 km in the active alert, enrich & re-sign."""
    if dev_lat is None or dev_lon is None or src == "none":
        return
    try:
        dlat, dlon = float(dev_lat), float(dev_lon)
    except (TypeError, ValueError):
        return
    with LOCK:
        alert = STATE["alert"]
        if not alert or alert.get("status") != "ACTIVE" or not verify(alert):
            return
        try:
            body = json.loads(alert["payload"])
        except Exception:
            return
        r = body.get("region") or {}
        rc = r.get("center") or [0, 0]
        if haversine_km(dlat, dlon, rc[0], rc[1]) > float(r.get("radius_km", 0)):
            return
        existing = body.get("shelters") or []
        if any(haversine_km(dlat, dlon, s["lat"], s["lon"]) <= 5.0 for s in existing):
            return
        aid = body.get("alert_id", "")
        enrich_key = f"{aid}|{dlat:.2f},{dlon:.2f}"
        if enrich_key in _ENRICHED_LOCS:
            return
        _ENRICHED_LOCS.add(enrich_key)

    def _run():
        found, src_label = find_shelters(dlat, dlon, n=5)
        found = attach_routes((dlat, dlon), found, max_n=3)
        alert_snapshot = None
        with LOCK:
            cur = STATE["alert"]
            if not cur or cur.get("status") != "ACTIVE" or not verify(cur):
                return
            try:
                cur_body = json.loads(cur["payload"])
            except Exception:
                return
            if cur_body.get("alert_id") != aid:
                return
            cur_body["issued_at"] = int(time.time())
            cur_body["nonce"] = uuid.uuid4().hex[:16]
            cur_body["shelters"] = _merge_shelters(found, cur_body.get("shelters") or [])
            prev_src = cur_body.get("shelter_source", "")
            if src_label and src_label not in prev_src:
                cur_body["shelter_source"] = f"{prev_src} + {src_label}".strip(" +")
            payload = json.dumps(cur_body, sort_keys=True, separators=(",", ":"))
            cur["payload"] = payload
            cur["sig"] = sign(payload)
            log_event("GATEWAY", "SHELTERS_ENRICHED",
                      f"+{len(found)} local shelters ({src_label})")
            alert_snapshot = dict(cur)
        if alert_snapshot:
            _fb_push_alert_async(alert_snapshot)

    threading.Thread(target=_run, daemon=True).start()


def make_alert(place, atype, severity, radius_km, interval_s, forged=False,
               center=None, shelters=None, shelter_source="demo"):
    lat, lon = center or CITIES.get(place, CITIES["Bhopal"])
    now = int(time.time())
    body = {
        "alert_id": uuid.uuid4().hex[:8], "nonce": uuid.uuid4().hex[:16],
        "type": atype, "severity": severity,
        "headline": f"{severity} {atype} ALERT: {place}",
        "issued_at": now, "valid_until": now + 3 * 3600,
        "region": {"shape": "circle", "center": [round(lat, 6), round(lon, 6)], "radius_km": radius_km},
        "shelters": shelters if shelters is not None else _demo_shelters(lat, lon),
        "shelter_source": shelter_source,
        "protocol": {"steps": PROTOCOLS.get(atype, PROTOCOLS["FLOOD"]), "note": PROTOCOL_NOTE},
        "checkin_interval_s": interval_s,
    }
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"))
    alert = {"payload": payload, "sig": sign(payload), "alg": "HMAC-SHA256", "status": "ACTIVE"}
    if forged:  # tamper AFTER signing so the signature no longer matches
        alert["payload"] = payload[:-1] + ',"tampered":true}'
    return alert


# ------------------------------------------------------------- state -----
def log_event(device, kind, detail="", lat=None, lon=None):
    STATE["events"].append({"ts": time.time(), "device": device, "kind": kind,
                            "detail": detail, "lat": lat, "lon": lon})
    del STATE["events"][:-300]


STATUS_FOR = {"SIREN_ON": "ALERTED", "SLIDER_CONFIRMED": "EVACUATING",
              "CHECKIN": "CHECKED_IN", "ESCALATED": "ESCALATED", "ALL_CLEAR": "IDLE"}


def _clean_device_id(raw):
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    return s if DEVICE_ID_RE.match(s) else None


def _clean_coord(val, low, high):
    if val is None:
        return None
    if isinstance(val, bool):
        raise ValueError("boolean not allowed for coordinate")
    f = float(val)
    if not math.isfinite(f) or f < low or f > high:
        raise ValueError(f"coordinate out of range [{low}, {high}]")
    return f


def _clean_battery(val):
    if val is None:
        return None
    if isinstance(val, bool):
        raise ValueError("boolean not allowed for battery")
    b = int(val)
    if b < 0 or b > 100:
        raise ValueError("battery must be in 0..100")
    return b


def _clean_src(raw):
    if raw is None:
        return "unknown"
    if not isinstance(raw, str):
        raise ValueError("src must be string")
    s = raw.strip()
    if not s or not SRC_RE.match(s):
        raise ValueError("invalid src")
    return s


def _check_rate_limit(device_id):
    now = time.time()
    with LOCK:
        if len(_RATE_BUCKETS) > 1000 and device_id not in _RATE_BUCKETS:
            oldest = min(_RATE_BUCKETS, key=lambda k: _RATE_BUCKETS[k][-1] if _RATE_BUCKETS[k] else 0)
            _RATE_BUCKETS.pop(oldest, None)
        bucket = _RATE_BUCKETS.setdefault(device_id, deque())
        cutoff = now - RATE_LIMIT_WINDOW_S
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_MAX:
            return False
        bucket.append(now)
        return True


def touch_device(dev, lat=None, lon=None, battery=None, src=None):
    d = STATE["devices"].setdefault(dev, {"id": dev, "status": "IDLE", "lat": None, "lon": None,
                                          "battery": None, "last_seen": 0, "deadline": None, "src": "-"})
    if src is not None:
        d["src"] = src
    if d["last_seen"] == 0:
        log_event(dev, "DEVICE_ONLINE")
    d["last_seen"] = time.time()
    if lat is not None and lon is not None:
        d["lat"], d["lon"] = lat, lon
    if battery is not None:
        d["battery"] = battery
    return d


def apply_event(data, strict=False):
    dev = _clean_device_id(data.get("device"))
    if not dev:
        if strict:
            raise ValueError("invalid device ID")
        return False
    kind = data.get("event")
    if not isinstance(kind, str) or kind not in ALLOWED_EVENTS:
        if strict:
            raise ValueError("event type not in allowlist")
        return False
    lat = _clean_coord(data.get("lat"), -90.0, 90.0)
    lon = _clean_coord(data.get("lon"), -180.0, 180.0)
    raw_detail = data.get("detail", "")
    detail = str(raw_detail if raw_detail is not None else "").replace("\n", " ").replace("\r", " ")[:256]
    iv_raw = data.get("interval_s")
    iv = None
    if iv_raw is not None:
        if isinstance(iv_raw, bool):
            raise ValueError("invalid interval_s")
        iv = int(iv_raw)
        if iv < 1 or iv > 86400:
            raise ValueError("interval_s out of bounds")

    d = touch_device(dev, lat, lon)
    log_event(dev, kind, detail, lat, lon)
    if kind in STATUS_FOR:
        d["status"] = STATUS_FOR[kind]
    if kind in ("SLIDER_CONFIRMED", "CHECKIN") and iv:
        d["deadline"] = time.time() + iv
    if kind in ("ESCALATED", "ALL_CLEAR"):
        d["deadline"] = None
    return True


def _b64url(data: bytes) -> str:
    import base64
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _get_service_account_token():
    if not SERVICE_ACCOUNT_PATH:
        return ""
    now = time.time()
    if _OAUTH_TOKEN_CACHE["token"] and _OAUTH_TOKEN_CACHE["expires_at"] - 60 > now:
        return _OAUTH_TOKEN_CACHE["token"]
    try:
        sa = json.loads(Path(SERVICE_ACCOUNT_PATH).read_text(encoding="utf-8"))
        header = _b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode())
        claims = _b64url(json.dumps({
            "iss": sa["client_email"],
            "scope": "https://www.googleapis.com/auth/firebase.database https://www.googleapis.com/auth/userinfo.email",
            "aud": "https://oauth2.googleapis.com/token",
            "iat": int(now),
            "exp": int(now) + 3600,
        }, separators=(",", ":")).encode())
        signing_input = f"{header}.{claims}".encode("ascii")
        with tempfile.NamedTemporaryFile("w", delete=False) as kf:
            kf.write(sa["private_key"])
            key_path = kf.name
        try:
            proc = subprocess.run(
                ["openssl", "dgst", "-sha256", "-sign", key_path],
                input=signing_input,
                capture_output=True,
                check=True,
            )
        finally:
            try:
                os.unlink(key_path)
            except OSError:
                pass
        jwt_assertion = f"{header}.{claims}.{_b64url(proc.stdout)}"
        form = urllib.parse.urlencode({
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": jwt_assertion,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=form,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            tok = json.loads(r.read().decode("utf-8"))
        _OAUTH_TOKEN_CACHE["token"] = tok["access_token"]
        _OAUTH_TOKEN_CACHE["expires_at"] = now + float(tok.get("expires_in", 3600))
        return _OAUTH_TOKEN_CACHE["token"]
    except Exception as e:
        print(f"[firebase] service-account auth error: {e.__class__.__name__}", flush=True)
        return ""


def _fb_request(path, method="GET", body=None):
    if not FIREBASE_URL:
        return None
    target = f"{FIREBASE_URL}/{path.lstrip('/')}"
    oauth_tok = _get_service_account_token()
    if oauth_tok:
        sep = "&" if "?" in target else "?"
        target = f"{target}{sep}access_token={urllib.parse.quote(oauth_tok, safe='')}"
    elif FIREBASE_AUTH:
        sep = "&" if "?" in target else "?"
        target = f"{target}{sep}auth={urllib.parse.quote(FIREBASE_AUTH, safe='')}"
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        target,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=4) as r:
        raw = r.read().decode("utf-8").strip()
        return None if not raw or raw == "null" else json.loads(raw)


def _fb_push_alert_async(alert_snapshot):
    if not FIREBASE_URL:
        return

    def _run():
        try:
            if alert_snapshot is None:
                _fb_request("alert.json", method="DELETE")
            else:
                _fb_request("alert.json", method="PUT", body=alert_snapshot)
        except Exception as e:
            print(f"[firebase] alert sync failed: {e.__class__.__name__}", flush=True)

    threading.Thread(target=_run, daemon=True).start()


def _fb_reset_async():
    global _FB_RESETTING
    if not FIREBASE_URL:
        return
    _FB_RESETTING = True

    def _run():
        global _FB_RESETTING
        try:
            for p in ("alert.json", "devices.json", "events.json"):
                try:
                    _fb_request(p, method="DELETE")
                except Exception as e:
                    print(f"[firebase] reset delete {p} failed: {e.__class__.__name__}", flush=True)
        finally:
            _FB_RESETTING = False

    threading.Thread(target=_run, daemon=True).start()


def _fb_sync_loop():
    while FIREBASE_URL:
        try:
            if _FB_RESETTING:
                time.sleep(0.5)
                continue
            with LOCK:
                epoch = _FB_EPOCH
            devs = _fb_request("devices.json")
            evts = _fb_request("events.json")
            newly_updated = []
            with LOCK:
                if _FB_RESETTING or epoch != _FB_EPOCH:
                    time.sleep(0.5)
                    continue
                if isinstance(devs, dict):
                    for dev_key, info in devs.items():
                        if not isinstance(info, dict):
                            continue
                        try:
                            dev_id = _clean_device_id(info.get("id") or dev_key)
                            if not dev_id:
                                continue
                            lat_v = _clean_coord(info.get("lat"), -90.0, 90.0)
                            lon_v = _clean_coord(info.get("lon"), -180.0, 180.0)
                            bat_v = _clean_battery(info.get("battery"))
                            src_v = _clean_src(info.get("src"))
                        except (TypeError, ValueError):
                            continue
                        d = touch_device(dev_id, lat_v, lon_v, bat_v, src_v)
                        if isinstance(info.get("last_seen"), (int, float)):
                            d["last_seen"] = info["last_seen"]
                        if lat_v is not None and lon_v is not None:
                            newly_updated.append((lat_v, lon_v, src_v))
                if isinstance(evts, dict):
                    for bucket_key, bucket_val in sorted(evts.items()):
                        if not isinstance(bucket_val, dict):
                            continue
                        # Handle UID-scoped /events/<uid>/<eventId> as well as legacy flat /events/<eventId>
                        if "event" in bucket_val and "device" in bucket_val:
                            entries = [(bucket_key, bucket_val)]
                        else:
                            entries = [(f"{bucket_key}/{ek}", ev) for ek, ev in sorted(bucket_val.items())]
                        for seen_key, ev in entries:
                            if seen_key in _SEEN_FB_EVENTS or not isinstance(ev, dict):
                                continue
                            _SEEN_FB_EVENTS.add(seen_key)
                            try:
                                apply_event(ev, strict=True)
                            except (TypeError, ValueError):
                                continue
            for lat_v, lon_v, src_v in newly_updated:
                _maybe_enrich_alert_for_device(lat_v, lon_v, src_v)
        except Exception as e:
            print(f"[firebase] poll error: {e.__class__.__name__}", flush=True)
        time.sleep(1.5)


def public_state():
    alert = STATE["alert"]
    out = dict(alert) if alert else None
    if out:
        out["body"] = json.loads(alert["payload"].replace(',"tampered":true', "")) if alert else None
        out["forged"] = not verify(alert)
    return {"now": time.time(), "alert": out, "devices": list(STATE["devices"].values()),
            "events": STATE["events"][-60:]}


# -------------------------------------------------------------- HTTP -----
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200, ctype="application/json"):
        body = obj.encode() if isinstance(obj, str) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _handle_device_poll(self, raw_device, raw_lat, raw_lon, raw_battery, raw_src):
        dev = _clean_device_id(raw_device)
        if not dev:
            return self._send({"error": "invalid device ID"}, 400)
        if not _check_rate_limit(dev):
            return self._send({"error": "rate limit exceeded"}, 429)
        try:
            lat_v = _clean_coord(raw_lat, -90.0, 90.0)
            lon_v = _clean_coord(raw_lon, -180.0, 180.0)
            bat_v = _clean_battery(raw_battery)
            src_v = _clean_src(raw_src)
        except (TypeError, ValueError) as e:
            return self._send({"error": str(e)}, 400)
        with LOCK:
            touch_device(dev, lat_v, lon_v, bat_v, src_v)
            resp = {"alert": STATE["alert"], "server_time": time.time()}
        _maybe_enrich_alert_for_device(lat_v, lon_v, src_v)
        return self._send(resp)

    def do_GET(self):
        global _DEPRECATED_POLL_WARNED
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/":
            return self._send(HTML, ctype="text/html; charset=utf-8")
        # DEPRECATED: keep GET /api/shelters working if needed; prefer POST /api/shelters
        if u.path == "/api/shelters":
            try:
                lat = _clean_coord(q["lat"][0], -90.0, 90.0)
                lon = _clean_coord(q["lon"][0], -180.0, 180.0)
            except (KeyError, IndexError, TypeError, ValueError):
                return self._send({"error": "valid lat and lon required"}, 400)
            found, src = find_shelters(lat, lon, n=5)
            found = attach_routes((lat, lon), found, max_n=3)
            return self._send({"shelters": found, "source": src})
        if u.path == "/api/state":
            with LOCK:
                return self._send(public_state())
        # DEPRECATED: query string sends coordinates in URL; prefer POST /api/device/poll
        if u.path == "/api/device/poll":
            if not _DEPRECATED_POLL_WARNED:
                _DEPRECATED_POLL_WARNED = True
                print("[deprecated] GET /api/device/poll called; migrate clients to POST /api/device/poll", flush=True)
            return self._handle_device_poll(
                q.get("device", [None])[0],
                q["lat"][0] if "lat" in q else None,
                q["lon"][0] if "lon" in q else None,
                q["battery"][0] if "battery" in q else None,
                q.get("src", ["unknown"])[0],
            )
        self._send({"error": "not found"}, 404)

    def _create_alert(self, data):
        try:
            atype = str(data.get("type", "FLOOD")).strip().upper()
            if atype not in PROTOCOLS:
                raise ValueError("invalid alert type")
            severity = str(data.get("severity", "WARNING")).strip().upper()
            if severity not in {"ADVISORY", "WATCH", "WARNING", "EXTREME"}:
                raise ValueError("invalid alert severity")
            if isinstance(data.get("radius_km", 15), bool):
                raise ValueError("invalid radius_km")
            radius_km = float(data.get("radius_km", 15))
            if not math.isfinite(radius_km) or radius_km <= 0 or radius_km > 2000:
                raise ValueError("radius_km must be between 0 and 2000")
            if isinstance(data.get("checkin_interval_s", 600), bool):
                raise ValueError("invalid checkin_interval_s")
            interval_s = int(data.get("checkin_interval_s", 600))
            if interval_s < 5 or interval_s > 86400:
                raise ValueError("checkin_interval_s must be between 5 and 86400")
            if data.get("lat") not in (None, "") and data.get("lon") not in (None, ""):
                center = (_clean_coord(data["lat"], -90.0, 90.0), _clean_coord(data["lon"], -180.0, 180.0))
                place = "your typed location"
            elif data.get("city", "LIVE") == "LIVE":
                with LOCK:
                    live = [d for d in STATE["devices"].values() if d["lat"] is not None and d.get("src") != "none"]
                if not live:
                    return self._send({"error": "No device has a GPS fix yet. Open the app with location on and "
                                                "'Allow all the time', or type a lat/lon."}, 400)
                d = max(live, key=lambda x: x["last_seen"])
                center, place = (d["lat"], d["lon"]), "your area"
            else:
                city = str(data.get("city", "")).strip()[:48]
                if city not in CITIES:
                    raise ValueError("unknown city")
                center, place = CITIES[city], f"{city} region"
        except (TypeError, ValueError) as e:
            return self._send({"error": f"bad alert input: {e}"}, 400)

        with LOCK:
            devices_snapshot = [dict(d) for d in STATE["devices"].values()]
        if FIREBASE_URL:
            try:
                fb_devs = _fb_request("devices.json")
                if isinstance(fb_devs, dict):
                    seen_ids = {d.get("id") for d in devices_snapshot}
                    for dev_id, info in fb_devs.items():
                        if isinstance(info, dict):
                            resolved_id = info.get("id", dev_id)
                            if resolved_id not in seen_ids:
                                devices_snapshot.append({
                                    "id": resolved_id,
                                    "lat": info.get("lat"),
                                    "lon": info.get("lon"),
                                    "src": info.get("src", "-"),
                                    "last_seen": info.get("last_seen", 0),
                                })
            except Exception:
                pass

        shelters, source = _collect_region_shelters(center, radius_km, devices_snapshot)  # network calls outside LOCK
        with LOCK:
            _ENRICHED_LOCS.clear()
            STATE["alert"] = make_alert(place, atype, severity,
                                        radius_km, interval_s,
                                        bool(data.get("forged")), center, shelters, source)
            log_event("GATEWAY", "ALERT_SENT" + (" (FORGED)" if data.get("forged") else ""),
                      f"shelters: {source}")
            alert_snapshot = dict(STATE["alert"]) if STATE["alert"] else None
        _fb_push_alert_async(alert_snapshot)
        self._send({"ok": True, "center": center, "shelters": len(shelters), "shelter_source": source})

    def do_POST(self):
        global _FB_EPOCH
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._send({"error": "invalid Content-Length"}, 400)
        if n < 0 or n > MAX_BODY_BYTES:
            return self._send({"error": "request body too large"}, 413)
        raw_body = self.rfile.read(n) if n > 0 else b"{}"
        if len(raw_body) > MAX_BODY_BYTES:
            return self._send({"error": "request body too large"}, 413)
        try:
            data = json.loads(raw_body or b"{}")
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
        except Exception:
            return self._send({"error": "invalid JSON body"}, 400)

        if self.path == "/api/device/poll":
            return self._handle_device_poll(
                data.get("device"),
                data.get("lat"),
                data.get("lon"),
                data.get("battery"),
                data.get("src", "unknown"),
            )
        if self.path == "/api/shelters":
            try:
                lat = _clean_coord(data.get("lat"), -90.0, 90.0)
                lon = _clean_coord(data.get("lon"), -180.0, 180.0)
                if lat is None or lon is None:
                    raise ValueError("lat and lon required")
            except (TypeError, ValueError) as e:
                return self._send({"error": str(e)}, 400)
            found, src = find_shelters(lat, lon, n=5)
            found = attach_routes((lat, lon), found, max_n=3)
            return self._send({"shelters": found, "source": src})
        if self.path == "/api/alert":
            return self._create_alert(data)
        alert_snapshot = None
        push_alert = False
        do_reset = False
        with LOCK:
            if self.path == "/api/clear":
                if STATE["alert"]:
                    aid = json.loads(STATE["alert"]["payload"].replace(',"tampered":true', ""))["alert_id"]
                    clear_ts = int(time.time())
                    clear_nonce = uuid.uuid4().hex[:16]
                    STATE["alert"]["status"] = "CLEARED"
                    STATE["alert"]["alert_id"] = aid
                    STATE["alert"]["clear_ts"] = clear_ts
                    STATE["alert"]["clear_nonce"] = clear_nonce
                    STATE["alert"]["clear_sig"] = sign(f"{aid}|CLEARED|{clear_ts}|{clear_nonce}")
                    log_event("GATEWAY", "ALL_CLEAR_SENT", aid)
                alert_snapshot = dict(STATE["alert"]) if STATE["alert"] else None
                push_alert = True
            elif self.path == "/api/device/event":
                dev = _clean_device_id(data.get("device"))
                if not dev:
                    return self._send({"error": "invalid device ID"}, 400)
                if not _check_rate_limit(dev):
                    return self._send({"error": "rate limit exceeded"}, 429)
                try:
                    apply_event(data, strict=True)
                except (TypeError, ValueError) as e:
                    return self._send({"error": str(e)}, 400)
            elif self.path == "/api/reset":
                STATE.update({"alert": None, "devices": {}, "events": []})
                _SEEN_FB_EVENTS.clear()
                _ENRICHED_LOCS.clear()
                _RATE_BUCKETS.clear()
                _FB_EPOCH += 1
                do_reset = True
            else:
                return self._send({"error": "not found"}, 404)
        if push_alert:
            _fb_push_alert_async(alert_snapshot)
        if do_reset:
            _fb_reset_async()
        self._send({"ok": True})


def run_server(host, port):
    _require_secret()
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"Argo gateway + control room listening on http://{host}:{port}")
    if FIREBASE_URL:
        print(f"Firebase RTDB sync enabled: {FIREBASE_URL}")
        threading.Thread(target=_fb_sync_loop, daemon=True).start()
    else:
        print("Firebase RTDB disabled (set ARGO_FIREBASE_URL in Python File/.env to enable).")
    srv.serve_forever()


# ------------------------------------------------------ reference device -
def haversine_km(a_lat, a_lon, b_lat, b_lon):
    p = math.pi / 180
    h = (math.sin((b_lat - a_lat) * p / 2) ** 2
         + math.cos(a_lat * p) * math.cos(b_lat * p) * math.sin((b_lon - a_lon) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def _http(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def run_device(a):
    _require_secret()
    base, dev = a.server.rstrip("/"), a.device
    say = lambda m: print(f"[{time.strftime('%H:%M:%S')}] {dev}: {m}", flush=True)

    def post(event, detail="", **extra):
        _http(f"{base}/api/device/event", {"device": dev, "event": event, "detail": detail,
                                           "lat": a.lat, "lon": a.lon, **extra})

    say(f"online, battery {a.battery}%")
    handled, seen_nonces = set(), deque(maxlen=MAX_SEEN_NONCES)
    state, t0, deadline, next_press, done = "IDLE", 0, 0, 0, 0
    body, shelter, esc_polls = None, None, 0
    while True:
        alert = _http(
            f"{base}/api/device/poll",
            {"device": dev, "lat": a.lat, "lon": a.lon, "battery": a.battery, "src": "sim"},
        )["alert"]
        now = time.time()

        if alert and body and alert.get("status") == "CLEARED" and state != "IDLE":
            clear_ts = alert.get("clear_ts")
            clear_nonce = alert.get("clear_nonce")
            if verify_clear(alert) and clear_ts and (now - clear_ts) <= MAX_PAST_SKEW_S and (clear_ts - now) <= MAX_FUTURE_SKEW_S and f"clear:{clear_nonce}" not in seen_nonces:
                seen_nonces.append(f"clear:{clear_nonce}")
                say("verified ALL-CLEAR: siren off, screen released")
                post("ALL_CLEAR")
                state = "IDLE"
            else:
                say("all-clear signature or timestamp INVALID, ignored")
        elif alert and alert["status"] == "ACTIVE":
            aid = hashlib.sha1(alert["payload"].encode()).hexdigest()
            if aid not in handled:
                handled.add(aid)
                post("ALERT_RECEIVED", "raw alert received from gateway")
                if not verify(alert):
                    say("SIGNATURE INVALID -> alert rejected (possible spoof)")
                    post("SIGNATURE_FAIL", "HMAC mismatch, alert discarded")
                    continue
                body = json.loads(alert["payload"])
                issued_at = body.get("issued_at")
                nonce = body.get("nonce")
                if not issued_at or not nonce or (now - issued_at) > MAX_PAST_SKEW_S or (issued_at - now) > MAX_FUTURE_SKEW_S or nonce in seen_nonces:
                    say("STALE OR REPLAYED ALERT -> rejected")
                    post("STALE_ALERT", "timestamp skew or duplicate nonce")
                    body = None
                    continue
                seen_nonces.append(nonce)
                post("SIGNATURE_OK", "HMAC-SHA256 + replay check verified")
                r = body["region"]
                dist = haversine_km(a.lat, a.lon, *r["center"])
                if dist > r["radius_km"]:
                    say(f"outside region ({dist:.1f} km > {r['radius_km']} km) -> ignored")
                    post("OUT_OF_REGION", f"{dist:.1f} km from centre")
                    body = None
                    continue
                post("IN_REGION", f"{dist:.1f} km from centre, radius {r['radius_km']} km")
                if a.battery <= RESERVE_PCT:
                    post("RESERVE_POWER_ACTIVE", f"battery {a.battery}%, running on reserved {RESERVE_PCT}%")
                    say(f"battery {a.battery}%: running on the reserved {RESERVE_PCT}%")
                say(f"RED SCREEN: {body['headline']}  | SIREN ON | slider waiting")
                post("SIREN_ON", body["headline"])
                state, t0 = "ALERTING", now
                done = 0
        if state == "ALERTING" and now - t0 >= a.slide_after:
            shelter = min(body["shelters"], key=lambda s: haversine_km(a.lat, a.lon, s["lat"], s["lon"]))
            km = haversine_km(a.lat, a.lon, shelter["lat"], shelter["lon"])
            iv = body["checkin_interval_s"]
            say(f"slider confirmed -> map to '{shelter['name']}' ({km:.1f} km); check-in every {iv}s")
            post("SLIDER_CONFIRMED", "evacuation screen opened", interval_s=iv)
            post("NEAREST_SHELTER", f"{shelter['name']} {km:.1f} km")
            state, deadline, next_press = "EVAC", now + iv, now + iv * 0.6
        elif state == "EVAC":
            iv = body["checkin_interval_s"]
            if done < a.checkins and now >= next_press:
                done += 1
                say(f"user pressed CHECK-IN ({done}/{a.checkins})")
                post("CHECKIN", f"press {done}", interval_s=iv)
                deadline, next_press = now + iv, now + iv * 0.6
            elif now >= deadline:
                say(f"MISSED CHECK-IN -> live location ({a.lat}, {a.lon}) sent to rescue control room")
                post("ESCALATED", "no check-in in time; live location sent")
                state = "ESCALATED"
        elif state == "ESCALATED":
            esc_polls += 1
            if a.exit_on_escalation and esc_polls >= 3:
                return
        time.sleep(1)


# --------------------------------------------------------- dashboard -----
HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Argo Navis - Control Room</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#0c1116;--panel:#151c24;--line:#2a3540;--txt:#f2ede4;--mut:#9aa7b2;--amb:#ffb000;--red:#ff3b3b;--grn:#3ddc97;--cy:#38bdf8}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.4 system-ui,Segoe UI,Arial,sans-serif}
header{padding:14px 20px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center}
h1{font:700 18px Georgia,serif;margin:0;letter-spacing:.5px}h1 span{color:var(--amb)}
.grid{display:grid;grid-template-columns:330px 1fr;gap:14px;padding:14px;align-items:start}
@media(max-width:900px){.grid{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:14px;margin-bottom:14px}
.card h2{font-size:11px;letter-spacing:2px;color:var(--amb);margin:0 0 10px;text-transform:uppercase}
label{display:block;color:var(--mut);font-size:12px;margin:8px 0 3px}
select,input{width:100%;padding:7px;background:#0c1116;color:var(--txt);border:1px solid var(--line);border-radius:4px}
button{width:100%;margin-top:8px;padding:9px;border:0;border-radius:4px;font-weight:700;cursor:pointer;color:#0c1116;background:var(--amb)}
button.red{background:var(--red);color:#fff}button.gry{background:#2a3540;color:var(--txt)}
svg{width:100%;background:#0a0f14;border:1px solid var(--line);border-radius:4px}
table{width:100%;border-collapse:collapse;font-size:12px}td,th{padding:4px 6px;border-bottom:1px solid var(--line);text-align:left}
th{color:var(--mut);font-weight:500}.pill{padding:1px 7px;border-radius:9px;font-size:11px;font-weight:700;color:#0c1116}
#log{max-height:280px;overflow:auto;font:12px ui-monospace,Consolas,monospace}
#log div{padding:2px 0;border-bottom:1px solid #1d2630}.t{color:var(--mut)}
pre{white-space:pre-wrap;word-break:break-all;font:11px ui-monospace,Consolas,monospace;color:var(--mut);margin:6px 0 0;max-height:170px;overflow:auto}
.big{font-size:15px;font-weight:700}.ok{color:var(--grn)}.bad{color:var(--red)}
@keyframes p{50%{opacity:.35}}.pulse{animation:p 1s infinite}
</style></head><body>
<header><h1>ARGO <span>NAVIS</span> &nbsp;/&nbsp; Alert Gateway + Rescue Control Room</h1><div id="clock" class="t"></div></header>
<div class="grid">
<div>
 <div class="card"><h2>Alert gateway (govt / telecom side)</h2>
  <label>Alert centre</label><select id="city"><option value="LIVE">My device (live GPS)</option><option>Bhopal</option><option>Chennai</option><option>Visakhapatnam</option><option>Guwahati</option></select>
  <label>Or type exact lat, lon (overrides the choice above)</label><div style="display:flex;gap:6px"><input id="lat" placeholder="lat"><input id="lon" placeholder="lon"></div>
  <label>Disaster type</label><select id="type"><option>FLOOD</option><option>CYCLONE</option><option>TSUNAMI</option><option>EARTHQUAKE</option><option>WILDFIRE</option></select>
  <label>Severity</label><select id="sev"><option>WARNING</option><option>EXTREME</option><option>ADVISORY</option></select>
  <label>Alert radius (km)</label><input id="rad" type="number" value="15">
  <label>Check-in interval (seconds; 600 = 10 min, use 30 for the demo)</label><input id="int" type="number" value="30">
  <button onclick="send(false)">Send signed alert</button>
  <button class="red" onclick="send(true)">Send FORGED alert (bad signature)</button>
  <button class="gry" onclick="api('/api/clear',{})">Send all-clear</button>
  <button class="gry" onclick="api('/api/reset',{})">Reset demo</button>
 </div>
 <div class="card"><h2>Active alert (what the phone receives)</h2><div id="alertinfo" class="t">No active alert</div><pre id="payload"></pre></div>
</div>
<div>
 <div class="card"><div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px"><h2 id="maptitle" style="margin:0">Live map</h2><span id="maplegend" class="t" style="font-size:11px"><span style="display:inline-block;width:10px;height:10px;border-radius:50%;border:2px solid #38bdf8;background:rgba(56,189,248,.22);vertical-align:middle;margin-right:4px"></span>Disaster-affected radius</span></div><div id="lmap" style="height:440px;border-radius:4px;display:none"></div><svg id="map" viewBox="0 0 560 420"></svg></div>
 <div class="card"><h2>Devices</h2><table><thead><tr><th>Device</th><th>Status</th><th>Battery</th><th>GPS source</th><th>Location</th><th>Next check-in</th></tr></thead><tbody id="devs"></tbody></table></div>
 <div class="card"><h2>What the firmware layer did (event log)</h2><div id="log"></div></div>
</div></div>
<script src="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const $=id=>document.getElementById(id);
const COL={IDLE:'#6b7785',ALERTED:'#ffb000',EVACUATING:'#38bdf8',CHECKED_IN:'#3ddc97',ESCALATED:'#ff3b3b'};
const KC=k=>k.includes('FAIL')||k.includes('ESCALATED')||k.includes('FORGED')?'#ff3b3b':k.includes('OK')||k.includes('CHECKIN')||k.includes('CLEAR')?'#3ddc97':k.includes('SIREN')||k.includes('IN_REGION')||k.includes('SLIDER')?'#ffb000':'#9aa7b2';
const esc=s=>String(s??'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
async function api(p,b){const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});let j={};try{j=await r.json()}catch(e){}if(!r.ok&&j.error)alert(j.error);tick();return j}
function send(forged){const body={city:$('city').value,type:$('type').value,severity:$('sev').value,radius_km:+$('rad').value,checkin_interval_s:+$('int').value,forged};if($('lat').value&&$('lon').value){body.lat=+$('lat').value;body.lon=+$('lon').value}api('/api/alert',body)}
let LM=null,LG=null,lastFit='';
function initLeaflet(){
 if(LM)return true;if(typeof L==='undefined')return false;
 try{$('lmap').style.display='block';LM=L.map('lmap').setView([23.26,77.41],14);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap contributors'}).addTo(LM);
  LG=L.layerGroup().addTo(LM);LM.invalidateSize();return true}catch(e){LM=null;return false}}
const hav=(a,b,c,d)=>{const p=Math.PI/180,h=Math.sin((c-a)*p/2)**2+Math.cos(a*p)*Math.cos(c*p)*Math.sin((d-b)*p/2)**2;return 12742*Math.asin(Math.sqrt(Math.min(1,h)))};
function renderLeaflet(s,B){
 LG.clearLayers();const pts=[],focusPts=[];
 const activeDevs=s.devices.filter(d=>d.lat!=null&&d.lon!=null&&(!B||hav(d.lat,d.lon,B.region.center[0],B.region.center[1])<=B.region.radius_km));
 const nearestByIdx=new Map();
 if(B&&B.shelters.length){
  if(activeDevs.length){
   activeDevs.forEach(d=>{let bestI=-1,bestD=1e9;B.shelters.forEach((h,i)=>{const dist=hav(d.lat,d.lon,h.lat,h.lon);if(dist<bestD){bestD=dist;bestI=i}});if(bestI>=0)nearestByIdx.set(bestI,{dev:d,dist:bestD})});
  }else{nearestByIdx.set(0,{dev:null,dist:null})}
 }
 if(B){const affectedCircle=L.circle(B.region.center,{radius:B.region.radius_km*1000,color:'#2563eb',weight:2.5,dashArray:'6 4',fillColor:'#38bdf8',fillOpacity:.15}).bindTooltip(esc(B.type)+' affected radius ('+B.region.radius_km+' km)',{sticky:true}).addTo(LG);pts.push(B.region.center);
  B.shelters.forEach((h,i)=>{
   const match=nearestByIdx.get(i),isPrimary=Boolean(match);
   const dev=match&&match.dev;
   const routeValid=h.route&&h.route.length>1&&(!dev||hav(dev.lat,dev.lon,h.route[0][0],h.route[0][1])<=1.5);
   if(routeValid)L.polyline(h.route,{color:isPrimary?'#1e90ff':'#6b7785',weight:isPrimary?5:2,opacity:isPrimary?.9:.45}).addTo(LG);
   else if(isPrimary&&dev)L.polyline([[dev.lat,dev.lon],[h.lat,h.lon]],{color:'#1e90ff',weight:4,dashArray:'8 6',opacity:.85}).addTo(LG);
   const distLabel=(match&&match.dist!=null)?match.dist.toFixed(2)+' km from '+esc(match.dev.id):(h.distance_km??'?')+' km';
   const info=routeValid&&h.route_km?` - ${h.route_km} km, ~${h.route_min} min walk`:` - ${distLabel}`;
   L.circleMarker([h.lat,h.lon],{radius:isPrimary?9:7,color:'#fff',weight:2,fillColor:'#3ddc97',fillOpacity:1}).bindTooltip(esc(h.name)+info,{permanent:isPrimary,direction:'right'}).addTo(LG);
   pts.push([h.lat,h.lon]);
   if(isPrimary){focusPts.push([h.lat,h.lon]);if(routeValid)h.route.forEach(p=>focusPts.push(p))}})}
 s.devices.forEach(d=>{if(d.lat==null)return;
  L.circleMarker([d.lat,d.lon],{radius:10,color:'#fff',weight:2,fillColor:COL[d.status]||'#6b7785',fillOpacity:1}).bindTooltip(esc(d.id)+' '+d.status+(d.status=='ESCALATED'?' - RESCUE NEEDED':''),{permanent:true,direction:'top'}).addTo(LG);
  pts.push([d.lat,d.lon]);focusPts.push([d.lat,d.lon])});
 const fitTarget=focusPts.length?focusPts:pts;
 const key=(B?B.alert_id:'-')+':'+(B?B.shelters.length:0)+':'+activeDevs.map(d=>d.id+'@'+d.lat.toFixed(2)+','+d.lon.toFixed(2)).join('|');
 if(fitTarget.length&&key!==lastFit){LM.fitBounds(fitTarget,{padding:[40,40],maxZoom:17});lastFit=key}}
function render(s){
 $('clock').textContent=new Date(s.now*1000).toLocaleTimeString();
 const A=s.alert,B=A&&A.body;
 const dv=s.devices.find(d=>d.lat!=null&&(!B||hav(d.lat,d.lon,B.region.center[0],B.region.center[1])<=B.region.radius_km))||s.devices.find(d=>d.lat!=null);
 if(A){const bad=A.forged;
  const shList=B.shelters.map(h=>{const dkm=dv?hav(dv.lat,dv.lon,h.lat,h.lon).toFixed(2):(h.distance_km??'?');return {h,dkm:+dkm,txt:esc(h.name)+' - '+dkm+' km'}}).sort((a,b)=>a.dkm-b.dkm).map(x=>x.txt).join('<br>');
  $('alertinfo').innerHTML=`<div class="big">${esc(B.headline)}</div><div>Status: <b>${A.status}</b> &nbsp; Signature: <b class="${bad?'bad':'ok'}">${bad?'INVALID (forged)':'valid'}</b></div><div class="t">Check-in every ${B.checkin_interval_s}s &middot; radius ${B.region.radius_km} km</div><div class="t" style="margin-top:6px">Shelters (${esc(B.shelter_source||'')}${dv?' &middot; from '+esc(dv.id):''}):<br>${shList}</div>`;
  $('payload').textContent='sig: '+A.sig+'\n'+JSON.stringify(B,null,1)}
 else{$('alertinfo').textContent='No active alert';$('payload').textContent=''}
 const c=B?B.region.center:(dv?[dv.lat,dv.lon]:[23.2599,77.4126]);
 const km=(la,lo)=>Math.hypot((lo-c[1])*111.32*Math.cos(c[0]*Math.PI/180),(la-c[0])*110.57);
 let maxD=B?0:5;if(B)B.shelters.forEach(h=>{maxD=Math.max(maxD,km(h.lat,h.lon))});s.devices.forEach(d=>{if(d.lat!=null)maxD=Math.max(maxD,km(d.lat,d.lon))});
 const R=Math.max(1,maxD*1.3),sc=170/R,cx=280,cy=210;
 const P=(la,lo)=>[cx+(lo-c[1])*111.32*Math.cos(c[0]*Math.PI/180)*sc,cy-(la-c[0])*110.57*sc];
 let m='';for(let i=1;i<10;i++){m+=`<line x1="${i*56}" y1="0" x2="${i*56}" y2="420" stroke="#141c24"/><line x1="0" y1="${i*42}" x2="560" y2="${i*42}" stroke="#141c24"/>`}
 if(B)m+=`<circle cx="${cx}" cy="${cy}" r="${B.region.radius_km*sc}" fill="rgba(56,189,248,.16)" stroke="#38bdf8" stroke-width="2" stroke-dasharray="6 4"/><text x="${cx}" y="${Math.max(14,cy-B.region.radius_km*sc-6)}" text-anchor="middle" fill="#38bdf8" font-size="10" font-weight="700">${esc(B.type)} affected (${B.region.radius_km} km)</text>`;
 if(B&&B.shelters.length){s.devices.forEach(d=>{if(d.lat==null)return;if(hav(d.lat,d.lon,B.region.center[0],B.region.center[1])>B.region.radius_km)return;let best=null,bestD=1e9;B.shelters.forEach(h=>{const x=hav(d.lat,d.lon,h.lat,h.lon);if(x<bestD){bestD=x;best=h}});if(best){const[x1,y1]=P(d.lat,d.lon),[x2,y2]=P(best.lat,best.lon);m+=`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#38bdf8" stroke-width="2" stroke-dasharray="5 4"/>`}})}
 if(B)B.shelters.forEach(h=>{const[x,y]=P(h.lat,h.lon);m+=`<rect x="${x-6}" y="${y-6}" width="12" height="12" fill="#3ddc97"/><text x="${x+10}" y="${y+4}" fill="#9aa7b2" font-size="10">${esc(h.name.replace(' (demo)',''))}</text>`});
 s.devices.forEach(d=>{if(d.lat==null)return;const[x,y]=P(d.lat,d.lon),col=COL[d.status]||'#6b7785';
  m+=`<circle cx="${x}" cy="${y}" r="9" fill="${col}" class="${d.status=='ESCALATED'?'pulse':''}"/><text x="${x+13}" y="${y-8}" fill="#f2ede4" font-size="11" font-weight="700">${esc(d.id)} ${d.status=='ESCALATED'?'(RESCUE NEEDED)':''}</text>`});
 $('map').innerHTML=m;
 if(initLeaflet()){$('lmap').style.display='block';$('map').style.display='none';$('maptitle').textContent='Live map (OpenStreetMap)';renderLeaflet(s,B)}
 else{$('maptitle').textContent='Live map (schematic, offline)'}
 $('devs').innerHTML=s.devices.map(d=>{const left=d.deadline?Math.max(0,Math.round(d.deadline-s.now))+'s':'-';
  return `<tr><td style="font-family:ui-monospace,Consolas,monospace;font-size:11px;word-break:break-all">${esc(d.id)}</td><td><span class="pill" style="background:${COL[d.status]}">${d.status}</span></td><td>${d.battery??'-'}%</td><td>${esc(d.src||'-')}</td><td>${d.lat!=null?d.lat.toFixed(4)+', '+d.lon.toFixed(4):'-'}</td><td>${left}</td></tr>`}).join('')||'<tr><td colspan="6" class="t">No devices online</td></tr>';
 $('log').innerHTML=s.events.slice().reverse().map(e=>`<div><span class="t">${new Date(e.ts*1000).toLocaleTimeString()}</span> <b style="color:${KC(e.kind)}">${esc(e.kind)}</b> <span class="t">${esc(e.device)} ${esc(e.detail)}</span></div>`).join('')}
async function tick(){try{render(await (await fetch('/api/state')).json())}catch(e){}}
setInterval(tick,1000);tick();
</script></body></html>"""


def main():
    global FIREBASE_URL
    ap = argparse.ArgumentParser(description="Argo Navis demo gateway, control room and reference device")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("server")
    s.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1; pass 0.0.0.0 to expose on LAN)")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--firebase", default=FIREBASE_URL, help="Firebase RTDB URL (empty string to disable)")
    d = sub.add_parser("device")
    d.add_argument("--server", default="http://127.0.0.1:8000")
    d.add_argument("--device", default=f"sim-{uuid.uuid4().hex[:8]}")
    d.add_argument("--lat", type=float, default=23.2599)
    d.add_argument("--lon", type=float, default=77.4126)
    d.add_argument("--battery", type=int, default=40)
    d.add_argument("--slide-after", type=float, default=3, help="seconds before the user slides")
    d.add_argument("--checkins", type=int, default=2, help="check-ins pressed before the user stops responding")
    d.add_argument("--exit-on-escalation", action="store_true")
    h = sub.add_parser("shelters", help="look up real nearby buildings for a lat/lon and cache them")
    h.add_argument("--lat", type=float, required=True)
    h.add_argument("--lon", type=float, required=True)
    a = ap.parse_args()
    if a.cmd == "server":
        FIREBASE_URL = (a.firebase or "").strip().rstrip("/")
        run_server(a.host, a.port)
    elif a.cmd == "device":
        run_device(a)
    else:
        found, src = find_shelters(a.lat, a.lon)
        found = attach_routes((a.lat, a.lon), found)
        print(f"Source: {src}")
        for x in found:
            r = f"  walk {x['route_km']} km (~{x['route_min']} min), {len(x['route'])} route points" if "route" in x else "  (no route)"
            print(f"  {x['distance_km']:>5} km  {x['name']}  ({x['lat']}, {x['lon']}){r}")


if __name__ == "__main__":
    main()
