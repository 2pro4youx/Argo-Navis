package com.argo.alert

import android.content.Context
import android.os.Build
import android.util.Log
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import java.util.Locale
import java.util.UUID
import java.util.concurrent.Executors

object EventClient {

    private const val TAG = "ArgoEventClient"
    private const val DEBUG_DEFAULT_URL = "http://10.0.2.2:8000"
    val DEFAULT_FIREBASE_URL: String = BuildConfig.ARGO_FIREBASE_URL.trim().trimEnd('/')
    val DEFAULT_BASE_URL: String = if (BuildConfig.DEBUG) DEBUG_DEFAULT_URL else DEFAULT_FIREBASE_URL
    const val DEFAULT_FIREBASE_CHANNEL = "argo-default"

    private const val PREFS_NAME = "argo_alert_config"
    private const val KEY_SERVER_URL = "server_url"
    private const val KEY_TRANSPORT_MODE = "transport_mode"
    private const val KEY_FIREBASE_CHANNEL = "firebase_channel"
    private const val KEY_DEVICE_ID = "device_id"
    private const val KEY_FB_UID = "fb_uid"
    private const val KEY_FB_ID_TOKEN = "fb_id_token"
    private const val KEY_FB_REFRESH_TOKEN = "fb_refresh_token"
    private const val KEY_FB_TOKEN_EXPIRY_MS = "fb_token_expiry_ms"

    private data class FirebaseAuthSession(
        val uid: String,
        val idToken: String,
        val expiresAtMs: Long,
    )

    private val DEBUG_LOCAL_HOSTS = setOf("10.0.2.2", "127.0.0.1")

    private val ALLOWED_RELEASE_HOSTS: Set<String> = buildSet {
        add("argo-navis-ad84c-default-rtdb.asia-southeast1.firebasedatabase.app")
        parseHost(BuildConfig.ARGO_FIREBASE_URL)?.let { add(it) }
        parseHost(BuildConfig.ARGO_GATEWAY_HOST)?.let { add(it) }
    }

    @Volatile
    private var appContext: Context? = null

    @Volatile
    private var baseUrl: String = DEFAULT_BASE_URL

    @Volatile
    private var transportMode: TransportMode = TransportMode.DUAL

    @Volatile
    private var firebaseChannel: String = DEFAULT_FIREBASE_CHANNEL

    @Volatile
    private var deviceId: String = ""

    private val authLock = Any()

    @Volatile
    private var cachedAuthSession: FirebaseAuthSession? = null

    private fun parseHost(raw: String): String? {
        val trimmed = raw.trim()
        if (trimmed.isEmpty()) return null
        val candidate = if (trimmed.contains("://")) trimmed else "https://$trimmed"
        return runCatching { URL(candidate).host.lowercase(Locale.US).takeIf { it.isNotBlank() } }.getOrNull()
    }

    private fun isFirebaseRtdb(url: String): Boolean {
        val lower = url.lowercase(Locale.US)
        return lower.contains("firebaseio.com") || lower.contains("firebasedatabase.app")
    }

    fun isAllowedServerUrl(rawUrl: String): Boolean {
        val parsed = runCatching { URL(rawUrl.trim()) }.getOrNull() ?: return false
        val scheme = parsed.protocol.lowercase(Locale.US)
        val host = parsed.host.lowercase(Locale.US)
        if (host.isBlank()) return false

        return if (BuildConfig.DEBUG) {
            when (scheme) {
                "https" -> host in ALLOWED_RELEASE_HOSTS || host in DEBUG_LOCAL_HOSTS
                "http" -> host in DEBUG_LOCAL_HOSTS
                else -> false
            }
        } else {
            scheme == "https" && host in ALLOWED_RELEASE_HOSTS
        }
    }

    private fun sanitizeId(raw: String): String {
        val cleaned = raw.trim()
            .lowercase(Locale.US)
            .replace(Regex("[^a-z0-9_-]+"), "-")
            .trim('-', '_')
        return cleaned.take(64)
    }

    private val eventExecutor = Executors.newSingleThreadExecutor { runnable ->
        Thread(runnable, "argo-event-post").apply { isDaemon = true }
    }

    fun init(context: Context) {
        appContext = context.applicationContext
        runCatching {
            val storageCtx = context.createDeviceProtectedStorageContext()
            val prefs = storageCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

            val savedUrl = prefs.getString(KEY_SERVER_URL, null)?.trim()?.trimEnd('/')
            val resolvedUrl = if (!savedUrl.isNullOrBlank() && isAllowedServerUrl(savedUrl)) {
                savedUrl
            } else {
                DEFAULT_BASE_URL
            }
            if (resolvedUrl.isNotBlank()) {
                baseUrl = resolvedUrl
                AlertStateHolder.updateServerUrl(baseUrl)
            }

            val savedMode = TransportMode.fromKey(prefs.getString(KEY_TRANSPORT_MODE, null))
            transportMode = savedMode
            AlertStateHolder.updateTransportMode(savedMode)

            val savedChannel = prefs.getString(KEY_FIREBASE_CHANNEL, DEFAULT_FIREBASE_CHANNEL)
            if (!savedChannel.isNullOrBlank()) {
                firebaseChannel = sanitizeId(savedChannel).ifEmpty { DEFAULT_FIREBASE_CHANNEL }
                AlertStateHolder.updateFirebaseChannel(firebaseChannel)
            }

            // Per-install random UUID stored in device-protected storage for Direct Boot compatibility
            val savedDeviceId = prefs.getString(KEY_DEVICE_ID, null)
            val resolvedDeviceId = if (!savedDeviceId.isNullOrBlank()) {
                sanitizeId(savedDeviceId).ifEmpty {
                    UUID.randomUUID().toString().also {
                        prefs.edit().putString(KEY_DEVICE_ID, it).apply()
                    }
                }
            } else {
                UUID.randomUUID().toString().also {
                    prefs.edit().putString(KEY_DEVICE_ID, it).apply()
                }
            }
            deviceId = resolvedDeviceId
            AlertStateHolder.updateDeviceId(resolvedDeviceId)
        }
    }

    fun setBaseUrl(context: Context, url: String): Boolean {
        var normalized = url.trim().trimEnd('/')
        if (normalized.isEmpty()) return false
        if (!normalized.startsWith("http://", ignoreCase = true) &&
            !normalized.startsWith("https://", ignoreCase = true)
        ) {
            val hostGuess = parseHost(normalized)
            normalized = if (BuildConfig.DEBUG && hostGuess != null && hostGuess in DEBUG_LOCAL_HOSTS) {
                "http://$normalized"
            } else {
                "https://$normalized"
            }
        }
        if (!isAllowedServerUrl(normalized)) {
            if (BuildConfig.DEBUG) Log.w(TAG, "Rejected server URL outside allowlist/TLS policy")
            return false
        }

        baseUrl = normalized
        AlertStateHolder.updateServerUrl(normalized)
        runCatching {
            val storageCtx = context.createDeviceProtectedStorageContext()
            storageCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_SERVER_URL, normalized)
                .apply()
        }
        return true
    }

    fun getBaseUrl(): String = baseUrl

    fun setTransportMode(context: Context, mode: TransportMode) {
        transportMode = mode
        AlertStateHolder.updateTransportMode(mode)
        runCatching {
            val storageCtx = context.createDeviceProtectedStorageContext()
            storageCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_TRANSPORT_MODE, mode.storageKey)
                .apply()
        }
    }

    fun setFirebaseChannel(context: Context, channel: String): String {
        val normalized = sanitizeId(channel).ifEmpty { DEFAULT_FIREBASE_CHANNEL }
        firebaseChannel = normalized
        AlertStateHolder.updateFirebaseChannel(normalized)
        runCatching {
            val storageCtx = context.createDeviceProtectedStorageContext()
            storageCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_FIREBASE_CHANNEL, normalized)
                .apply()
        }
        return normalized
    }

    fun setDeviceId(context: Context, rawId: String): String {
        val normalized = sanitizeId(rawId).ifEmpty { UUID.randomUUID().toString() }
        deviceId = normalized
        AlertStateHolder.updateDeviceId(normalized)
        runCatching {
            val storageCtx = context.createDeviceProtectedStorageContext()
            storageCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_DEVICE_ID, normalized)
                .apply()
        }
        return normalized
    }

    fun getDeviceId(): String = deviceId

    private fun firebaseRootUrl(): String = when {
        isFirebaseRtdb(baseUrl) && isAllowedServerUrl(baseUrl) -> baseUrl
        isFirebaseRtdb(DEFAULT_FIREBASE_URL) && isAllowedServerUrl(DEFAULT_FIREBASE_URL) -> DEFAULT_FIREBASE_URL
        else -> ""
    }

    private fun firebasePathPrefix(): String =
        if (firebaseChannel == DEFAULT_FIREBASE_CHANNEL) "" else "channels/$firebaseChannel/"

    private fun firebaseAuthenticatedUrl(
        fbRoot: String,
        relativePath: String,
        idToken: String,
    ): String {
        val cleanRoot = fbRoot.trimEnd('/')
        val cleanPath = relativePath.trimStart('/')
        return "$cleanRoot/$cleanPath?auth=${URLEncoder.encode(idToken, "UTF-8")}"
    }

    private fun invalidateAuthSession() {
        synchronized(authLock) {
            cachedAuthSession = null
            appContext?.let { ctx ->
                runCatching {
                    ctx.createDeviceProtectedStorageContext()
                        .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                        .edit()
                        .remove(KEY_FB_ID_TOKEN)
                        .putLong(KEY_FB_TOKEN_EXPIRY_MS, 0L)
                        .apply()
                }
            }
        }
    }

    private fun ensureFirebaseAuth(): FirebaseAuthSession? {
        val apiKey = BuildConfig.FIREBASE_API_KEY.trim()
        if (apiKey.isEmpty()) {
            AlertStateHolder.updateFirebaseStatus("Auth unconfigured (missing FIREBASE_API_KEY)")
            return null
        }

        val now = System.currentTimeMillis()
        cachedAuthSession?.let { cached ->
            if (cached.expiresAtMs - 60_000L > now) {
                return cached
            }
        }

        synchronized(authLock) {
            val recheckNow = System.currentTimeMillis()
            cachedAuthSession?.let { cached ->
                if (cached.expiresAtMs - 60_000L > recheckNow) {
                    return cached
                }
            }

            val prefs = appContext?.let { ctx ->
                runCatching {
                    ctx.createDeviceProtectedStorageContext()
                        .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                }.getOrNull()
            }

            if (prefs != null) {
                val storedUid = prefs.getString(KEY_FB_UID, null).orEmpty()
                val storedIdToken = prefs.getString(KEY_FB_ID_TOKEN, null).orEmpty()
                val storedExpiry = prefs.getLong(KEY_FB_TOKEN_EXPIRY_MS, 0L)
                if (storedUid.isNotBlank() && storedIdToken.isNotBlank() && storedExpiry - 60_000L > recheckNow) {
                    return FirebaseAuthSession(storedUid, storedIdToken, storedExpiry).also {
                        cachedAuthSession = it
                    }
                }
                val refreshToken = prefs.getString(KEY_FB_REFRESH_TOKEN, null).orEmpty()
                if (refreshToken.isNotBlank()) {
                    refreshFirebaseToken(apiKey, refreshToken, prefs)?.let { session ->
                        cachedAuthSession = session
                        return session
                    }
                }
            }

            val signedUp = signInAnonymously(apiKey, prefs)
            if (signedUp != null) {
                cachedAuthSession = signedUp
            }
            return signedUp
        }
    }

    private fun signInAnonymously(
        apiKey: String,
        prefs: android.content.SharedPreferences?,
    ): FirebaseAuthSession? {
        var conn: HttpURLConnection? = null
        return try {
            val url = URL("https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=${URLEncoder.encode(apiKey, "UTF-8")}")
            conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                doOutput = true
                connectTimeout = 5_000
                readTimeout = 5_000
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            OutputStreamWriter(conn.outputStream, StandardCharsets.UTF_8).use { writer ->
                writer.write("""{"returnSecureToken":true}""")
                writer.flush()
            }
            if (conn.responseCode !in 200..299) {
                if (BuildConfig.DEBUG) Log.w(TAG, "Anonymous sign-in returned HTTP ${conn.responseCode}")
                return null
            }
            val raw = BufferedReader(InputStreamReader(conn.inputStream, StandardCharsets.UTF_8)).use { it.readText() }
            val json = JSONObject(raw)
            val uid = json.optString("localId", "").trim()
            val idToken = json.optString("idToken", "").trim()
            val refreshToken = json.optString("refreshToken", "").trim()
            val expiresInSec = json.optString("expiresIn", "3600").toLongOrNull() ?: 3600L
            if (uid.isEmpty() || idToken.isEmpty()) return null

            val expiryMs = System.currentTimeMillis() + expiresInSec * 1000L
            prefs?.edit()
                ?.putString(KEY_FB_UID, uid)
                ?.putString(KEY_FB_ID_TOKEN, idToken)
                ?.putString(KEY_FB_REFRESH_TOKEN, refreshToken)
                ?.putLong(KEY_FB_TOKEN_EXPIRY_MS, expiryMs)
                ?.apply()
            FirebaseAuthSession(uid, idToken, expiryMs)
        } catch (e: Exception) {
            if (BuildConfig.DEBUG) Log.w(TAG, "Anonymous auth failed: ${e.javaClass.simpleName}")
            null
        } finally {
            conn?.disconnect()
        }
    }

    private fun refreshFirebaseToken(
        apiKey: String,
        refreshToken: String,
        prefs: android.content.SharedPreferences,
    ): FirebaseAuthSession? {
        var conn: HttpURLConnection? = null
        return try {
            val url = URL("https://securetoken.googleapis.com/v1/token?key=${URLEncoder.encode(apiKey, "UTF-8")}")
            conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                doOutput = true
                connectTimeout = 5_000
                readTimeout = 5_000
                setRequestProperty("Content-Type", "application/x-www-form-urlencoded; charset=utf-8")
            }
            val body = "grant_type=refresh_token&refresh_token=${URLEncoder.encode(refreshToken, "UTF-8")}"
            OutputStreamWriter(conn.outputStream, StandardCharsets.UTF_8).use { writer ->
                writer.write(body)
                writer.flush()
            }
            if (conn.responseCode !in 200..299) return null
            val raw = BufferedReader(InputStreamReader(conn.inputStream, StandardCharsets.UTF_8)).use { it.readText() }
            val json = JSONObject(raw)
            val uid = json.optString("user_id", "").trim()
            val idToken = json.optString("id_token", "").trim()
            val newRefresh = json.optString("refresh_token", refreshToken).trim()
            val expiresInSec = json.optString("expires_in", "3600").toLongOrNull() ?: 3600L
            if (uid.isEmpty() || idToken.isEmpty()) return null

            val expiryMs = System.currentTimeMillis() + expiresInSec * 1000L
            prefs.edit()
                .putString(KEY_FB_UID, uid)
                .putString(KEY_FB_ID_TOKEN, idToken)
                .putString(KEY_FB_REFRESH_TOKEN, newRefresh)
                .putLong(KEY_FB_TOKEN_EXPIRY_MS, expiryMs)
                .apply()
            FirebaseAuthSession(uid, idToken, expiryMs)
        } catch (_: Exception) {
            null
        } finally {
            conn?.disconnect()
        }
    }

    fun pollAll(lat: Double, lon: Double, batteryPct: Int, source: String = "gps"): List<PollResponse> {
        val results = mutableListOf<PollResponse>()
        val useFirebase = transportMode == TransportMode.FIREBASE || transportMode == TransportMode.DUAL
        val useDirectHttp = (transportMode == TransportMode.HTTP_IP ||
            (transportMode == TransportMode.DUAL && !isFirebaseRtdb(baseUrl))) &&
            isAllowedServerUrl(baseUrl)

        if (useFirebase) {
            pollFirebase(lat, lon, batteryPct, source)?.let { results.add(it) }
        } else {
            AlertStateHolder.updateFirebaseStatus("Disabled (${transportMode.label})")
        }

        if (useDirectHttp) {
            pollHttp(lat, lon, batteryPct, source)?.let { results.add(it) }
        } else if (transportMode == TransportMode.FIREBASE) {
            AlertStateHolder.updatePollStatus("Firebase only")
        } else if (transportMode == TransportMode.HTTP_IP && !isAllowedServerUrl(baseUrl)) {
            AlertStateHolder.updatePollStatus("Blocked (non-allowlisted/cleartext URL)")
        }

        return results
    }

    fun poll(lat: Double, lon: Double, batteryPct: Int, source: String = "gps"): PollResponse? =
        pollAll(lat, lon, batteryPct, source).firstOrNull()

    private fun pollHttp(lat: Double, lon: Double, batteryPct: Int, source: String): PollResponse? {
        if (!isAllowedServerUrl(baseUrl)) {
            AlertStateHolder.updatePollStatus("Blocked URL policy")
            return null
        }
        val activeId = deviceId.ifBlank { return null }
        val url = URL("$baseUrl/api/device/poll")
        var conn: HttpURLConnection? = null
        return try {
            val bodyJson = JSONObject().apply {
                put("device", activeId)
                put("lat", lat)
                put("lon", lon)
                put("battery", batteryPct.coerceIn(0, 100))
                put("src", source.take(24))
            }.toString()

            conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                doOutput = true
                connectTimeout = 2_000
                readTimeout = 2_000
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
                setRequestProperty("Accept", "application/json")
            }
            OutputStreamWriter(conn.outputStream, StandardCharsets.UTF_8).use { writer ->
                writer.write(bodyJson)
                writer.flush()
            }
            val code = conn.responseCode
            if (code in 200..299) {
                val body = BufferedReader(
                    InputStreamReader(conn.inputStream, StandardCharsets.UTF_8)
                ).use { it.readText() }
                AlertStateHolder.updatePollStatus("Connected (HTTP $code)")
                if (body.isBlank()) null else AlertJsonParser.parsePollResponse(body)
            } else {
                if (BuildConfig.DEBUG) Log.w(TAG, "Poll returned HTTP $code")
                AlertStateHolder.updatePollStatus("HTTP error $code")
                null
            }
        } catch (e: Exception) {
            if (BuildConfig.DEBUG) Log.w(TAG, "Direct gateway poll failed: ${e.javaClass.simpleName}")
            AlertStateHolder.updatePollStatus("Offline (${e.javaClass.simpleName})")
            null
        } finally {
            conn?.disconnect()
        }
    }

    private fun pollFirebase(lat: Double, lon: Double, batteryPct: Int, source: String): PollResponse? {
        val fbRoot = firebaseRootUrl()
        if (fbRoot.isBlank()) {
            AlertStateHolder.updateFirebaseStatus("Not configured (set ARGO_FIREBASE_URL)")
            return null
        }
        val auth = ensureFirebaseAuth() ?: run {
            AlertStateHolder.updateFirebaseStatus("Auth failed (enable Anonymous Auth)")
            return null
        }
        val activeId = deviceId.ifBlank { return null }
        val prefix = firebasePathPrefix()

        // 1. Update this device's telemetry under its authenticated UID path
        runCatching {
            val telemetry = JSONObject().apply {
                put("id", activeId)
                put("model", (Build.MODEL ?: "Android").take(64))
                put("lat", lat)
                put("lon", lon)
                put("battery", batteryPct.coerceIn(0, 100))
                put("src", source.take(24))
                put("last_seen", System.currentTimeMillis() / 1000.0)
            }.toString()
            val putConn = (
                URL(firebaseAuthenticatedUrl(fbRoot, "${prefix}devices/${auth.uid}.json", auth.idToken))
                    .openConnection() as HttpURLConnection
                ).apply {
                requestMethod = "PUT"
                doOutput = true
                connectTimeout = 3_000
                readTimeout = 3_000
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            OutputStreamWriter(putConn.outputStream, StandardCharsets.UTF_8).use {
                it.write(telemetry)
                it.flush()
            }
            val putCode = putConn.responseCode
            putConn.disconnect()
            if (putCode == 401 || putCode == 403) {
                invalidateAuthSession()
            }
        }

        // 2. Read current signed alert (authenticated read-only)
        var conn: HttpURLConnection? = null
        return try {
            conn = (
                URL(firebaseAuthenticatedUrl(fbRoot, "${prefix}alert.json", auth.idToken))
                    .openConnection() as HttpURLConnection
                ).apply {
                requestMethod = "GET"
                connectTimeout = 3_000
                readTimeout = 3_000
                setRequestProperty("Accept", "application/json")
            }
            val code = conn.responseCode
            if (code in 200..299) {
                val body = BufferedReader(
                    InputStreamReader(conn.inputStream, StandardCharsets.UTF_8)
                ).use { it.readText() }.trim()
                AlertStateHolder.updateFirebaseStatus("Connected (Auth UID)")
                if (transportMode == TransportMode.DUAL && isFirebaseRtdb(baseUrl)) {
                    AlertStateHolder.updatePollStatus("Connected (Firebase TLS)")
                }
                if (body.isBlank() || body == "null") {
                    PollResponse(
                        status = "NONE",
                        payloadRaw = null,
                        signature = null,
                        alertId = null,
                        clearSig = null,
                    )
                } else {
                    AlertJsonParser.parsePollResponse(body)
                }
            } else {
                if (code == 401 || code == 403) {
                    invalidateAuthSession()
                }
                if (BuildConfig.DEBUG) Log.w(TAG, "Firebase poll returned HTTP $code")
                AlertStateHolder.updateFirebaseStatus("HTTP $code")
                null
            }
        } catch (e: Exception) {
            if (BuildConfig.DEBUG) Log.w(TAG, "Firebase poll failed: ${e.javaClass.simpleName}")
            AlertStateHolder.updateFirebaseStatus("Offline (${e.javaClass.simpleName})")
            null
        } finally {
            conn?.disconnect()
        }
    }

    fun postEventSync(
        event: String,
        detail: String,
        lat: Double,
        lon: Double,
        intervalS: Int? = null,
    ) {
        val activeId = deviceId.ifBlank { return }
        val useFirebase = transportMode == TransportMode.FIREBASE || transportMode == TransportMode.DUAL
        val useDirectHttp = (transportMode == TransportMode.HTTP_IP ||
            (transportMode == TransportMode.DUAL && !isFirebaseRtdb(baseUrl))) &&
            isAllowedServerUrl(baseUrl)

        if (useFirebase) {
            val fbRoot = firebaseRootUrl()
            val auth = if (fbRoot.isNotBlank()) ensureFirebaseAuth() else null
            if (fbRoot.isNotBlank() && auth != null) {
                val prefix = firebasePathPrefix()
                postJson(
                    targetUrl = firebaseAuthenticatedUrl(fbRoot, "${prefix}events/${auth.uid}.json", auth.idToken),
                    activeId = activeId,
                    event = event,
                    detail = detail.take(256),
                    lat = lat,
                    lon = lon,
                    intervalS = intervalS,
                    includeTimestamp = true,
                    timeoutMs = 3_000,
                    invalidateOn401 = true,
                )
            }
        }

        if (useDirectHttp) {
            postJson(
                targetUrl = "$baseUrl/api/device/event",
                activeId = activeId,
                event = event,
                detail = detail.take(256),
                lat = lat,
                lon = lon,
                intervalS = intervalS,
                includeTimestamp = false,
                timeoutMs = 2_000,
                invalidateOn401 = false,
            )
        }
    }

    private fun postJson(
        targetUrl: String,
        activeId: String,
        event: String,
        detail: String,
        lat: Double,
        lon: Double,
        intervalS: Int?,
        includeTimestamp: Boolean,
        timeoutMs: Int,
        invalidateOn401: Boolean,
    ) {
        var conn: HttpURLConnection? = null
        try {
            val payload = JSONObject().apply {
                put("device", activeId)
                put("event", event)
                put("detail", detail)
                put("lat", lat)
                put("lon", lon)
                if (intervalS != null) {
                    put("interval_s", intervalS)
                }
                if (includeTimestamp) {
                    put("ts", System.currentTimeMillis() / 1000.0)
                }
            }.toString()

            conn = (URL(targetUrl).openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                doOutput = true
                connectTimeout = timeoutMs
                readTimeout = timeoutMs
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            OutputStreamWriter(conn.outputStream, StandardCharsets.UTF_8).use { writer ->
                writer.write(payload)
                writer.flush()
            }
            val code = conn.responseCode
            if (invalidateOn401 && (code == 401 || code == 403)) {
                invalidateAuthSession()
            }
            if (code !in 200..299 && BuildConfig.DEBUG) {
                Log.w(TAG, "Event $event returned HTTP $code")
            }
        } catch (e: Exception) {
            if (BuildConfig.DEBUG) Log.w(TAG, "Failed posting event $event: ${e.javaClass.simpleName}")
        } finally {
            conn?.disconnect()
        }
    }

    fun postEventAsync(
        event: String,
        detail: String,
        lat: Double,
        lon: Double,
        intervalS: Int? = null,
    ) {
        eventExecutor.execute {
            postEventSync(event, detail, lat, lon, intervalS)
        }
    }
}
