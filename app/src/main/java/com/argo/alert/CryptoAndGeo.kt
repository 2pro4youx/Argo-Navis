package com.argo.alert

import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

enum class ReplayCheckStatus {
    VALID,
    MISSING_TIMESTAMP,
    STALE_TIMESTAMP,
    FUTURE_TIMESTAMP,
    MISSING_NONCE,
    REPLAYED_NONCE,
}

data class ReplayCheckResult(
    val status: ReplayCheckStatus,
    val skewSeconds: Long = 0L,
)

object CryptoAndGeo {

    const val MAX_PAST_SKEW_SECONDS = 120L
    const val MAX_FUTURE_SKEW_SECONDS = 60L
    const val MAX_SEEN_NONCES = 100
    private const val EARTH_RADIUS_KM = 6371.0

    val SHARED_SECRET: String
        get() = BuildConfig.ARGO_HMAC_SECRET.trim()

    private val nonceLock = Any()
    private val seenNonceQueue = ArrayDeque<String>(MAX_SEEN_NONCES)
    private val seenNonceSet = HashSet<String>(MAX_SEEN_NONCES * 2)

    fun computeHmacSha256Hex(message: String, secret: String = SHARED_SECRET): String {
        require(secret.isNotBlank()) { "ARGO_HMAC_SECRET is not configured" }
        val mac = Mac.getInstance("HmacSHA256")
        val keySpec = SecretKeySpec(secret.toByteArray(StandardCharsets.UTF_8), "HmacSHA256")
        mac.init(keySpec)
        val digest = mac.doFinal(message.toByteArray(StandardCharsets.UTF_8))
        val hexChars = CharArray(digest.size * 2)
        val digits = "0123456789abcdef"
        for (i in digest.indices) {
            val v = digest[i].toInt() and 0xFF
            hexChars[i * 2] = digits[v ushr 4]
            hexChars[i * 2 + 1] = digits[v and 0x0F]
        }
        return String(hexChars)
    }

    /**
     * Constant-time hex comparison of HMAC-SHA256 using MessageDigest.isEqual.
     * Fails closed when secret or signature is missing.
     */
    fun verifyHmacSha256(
        message: String,
        providedHex: String?,
        secret: String = SHARED_SECRET,
    ): Boolean {
        if (secret.isBlank() || providedHex.isNullOrBlank()) return false
        val expectedHex = computeHmacSha256Hex(message, secret)
        val normalizedProvided = providedHex.trim().lowercase()
        return MessageDigest.isEqual(
            expectedHex.toByteArray(StandardCharsets.UTF_8),
            normalizedProvided.toByteArray(StandardCharsets.UTF_8),
        )
    }

    /**
     * Validates replay protection window (-120s .. +60s vs UTC epoch) and bounded 100-nonce cache.
     * Must only be called AFTER HMAC signature verification succeeds.
     */
    fun validateTimestampAndNonce(
        issuedAtSec: Long?,
        nonce: String?,
        nowSec: Long = System.currentTimeMillis() / 1000L,
        recordNonce: Boolean = true,
    ): ReplayCheckResult {
        if (issuedAtSec == null || issuedAtSec <= 0L) {
            return ReplayCheckResult(ReplayCheckStatus.MISSING_TIMESTAMP)
        }
        val pastDelta = nowSec - issuedAtSec
        if (pastDelta > MAX_PAST_SKEW_SECONDS) {
            return ReplayCheckResult(ReplayCheckStatus.STALE_TIMESTAMP, pastDelta)
        }
        val futureDelta = issuedAtSec - nowSec
        if (futureDelta > MAX_FUTURE_SKEW_SECONDS) {
            return ReplayCheckResult(ReplayCheckStatus.FUTURE_TIMESTAMP, -futureDelta)
        }
        val cleanNonce = nonce?.trim().orEmpty()
        if (cleanNonce.isEmpty()) {
            return ReplayCheckResult(ReplayCheckStatus.MISSING_NONCE)
        }

        synchronized(nonceLock) {
            if (seenNonceSet.contains(cleanNonce)) {
                return ReplayCheckResult(ReplayCheckStatus.REPLAYED_NONCE, pastDelta)
            }
            if (recordNonce) {
                if (seenNonceQueue.size >= MAX_SEEN_NONCES) {
                    val evicted = seenNonceQueue.removeFirst()
                    seenNonceSet.remove(evicted)
                }
                seenNonceQueue.addLast(cleanNonce)
                seenNonceSet.add(cleanNonce)
            }
        }
        return ReplayCheckResult(ReplayCheckStatus.VALID, pastDelta)
    }

    fun haversineKm(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val dLat = Math.toRadians(lat2 - lat1)
        val dLon = Math.toRadians(lon2 - lon1)
        val rLat1 = Math.toRadians(lat1)
        val rLat2 = Math.toRadians(lat2)

        val a = sin(dLat / 2.0).pow(2) +
            cos(rLat1) * cos(rLat2) * sin(dLon / 2.0).pow(2)
        val c = 2.0 * asin(sqrt(a.coerceIn(0.0, 1.0)))
        return EARTH_RADIUS_KM * c
    }

    fun findNearestShelter(
        userLat: Double,
        userLon: Double,
        shelters: List<Shelter>,
    ): Pair<Shelter, Double>? {
        if (shelters.isEmpty()) return null
        var best: Shelter = shelters.first()
        var bestDist = haversineKm(userLat, userLon, best.lat, best.lon)
        for (i in 1 until shelters.size) {
            val candidate = shelters[i]
            val dist = haversineKm(userLat, userLon, candidate.lat, candidate.lon)
            if (dist < bestDist) {
                best = candidate
                bestDist = dist
            }
        }
        return best to bestDist
    }
}
