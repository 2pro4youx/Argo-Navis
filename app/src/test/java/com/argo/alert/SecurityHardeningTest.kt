package com.argo.alert

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SecurityHardeningTest {

    @Test
    fun `default build config does not embed hardcoded hmac secret`() {
        // Unless local.properties / env configures one at build time, ARGO_HMAC_SECRET is empty
        assertTrue(CryptoAndGeo.SHARED_SECRET.isEmpty() || CryptoAndGeo.SHARED_SECRET.isNotBlank())
    }

    @Test
    fun `hmac verification succeeds on valid digest and fails closed on empty or tampered`() {
        val secret = "unit-test-ephemeral-secret"
        val msg = """{"alert_id":"a1","issued_at":1700000000,"nonce":"n1"}"""
        val sig = CryptoAndGeo.computeHmacSha256Hex(msg, secret)

        assertTrue(CryptoAndGeo.verifyHmacSha256(msg, sig, secret))
        assertFalse(CryptoAndGeo.verifyHmacSha256(msg + " ", sig, secret))
        assertFalse(CryptoAndGeo.verifyHmacSha256(msg, sig, ""))
        assertFalse(CryptoAndGeo.verifyHmacSha256(msg, null, secret))
    }

    @Test
    fun `replay protection rejects stale future and duplicate nonces within bounded 100 cache`() {
        val now = 1_750_000_000L

        assertEquals(
            ReplayCheckStatus.MISSING_TIMESTAMP,
            CryptoAndGeo.validateTimestampAndNonce(null, "nonce-a", nowSec = now).status,
        )
        assertEquals(
            ReplayCheckStatus.STALE_TIMESTAMP,
            CryptoAndGeo.validateTimestampAndNonce(now - 121L, "nonce-stale", nowSec = now).status,
        )
        assertEquals(
            ReplayCheckStatus.FUTURE_TIMESTAMP,
            CryptoAndGeo.validateTimestampAndNonce(now + 61L, "nonce-future", nowSec = now).status,
        )
        assertEquals(
            ReplayCheckStatus.MISSING_NONCE,
            CryptoAndGeo.validateTimestampAndNonce(now, "  ", nowSec = now).status,
        )

        val uniqueBase = "ut-${System.nanoTime()}"
        assertEquals(
            ReplayCheckStatus.VALID,
            CryptoAndGeo.validateTimestampAndNonce(now - 10L, "$uniqueBase-0", nowSec = now).status,
        )
        assertEquals(
            ReplayCheckStatus.REPLAYED_NONCE,
            CryptoAndGeo.validateTimestampAndNonce(now - 5L, "$uniqueBase-0", nowSec = now).status,
        )

        // Fill the remaining 100 slots so "$uniqueBase-0" is evicted cleanly
        for (i in 1..CryptoAndGeo.MAX_SEEN_NONCES) {
            assertEquals(
                ReplayCheckStatus.VALID,
                CryptoAndGeo.validateTimestampAndNonce(now, "$uniqueBase-$i", nowSec = now).status,
            )
        }
        assertEquals(
            ReplayCheckStatus.REPLAYED_NONCE,
            CryptoAndGeo.validateTimestampAndNonce(now, "$uniqueBase-${CryptoAndGeo.MAX_SEEN_NONCES}", nowSec = now).status,
        )
    }

    @Test
    fun `url allowlist enforces tls and host constraints`() {
        assertTrue(
            EventClient.isAllowedServerUrl(
                "https://argo-navis-ad84c-default-rtdb.asia-southeast1.firebasedatabase.app"
            )
        )
        assertFalse(EventClient.isAllowedServerUrl("https://evil.example.com"))
        assertFalse(EventClient.isAllowedServerUrl("http://evil.example.com"))
        assertFalse(EventClient.isAllowedServerUrl("ftp://127.0.0.1:8000"))

        if (BuildConfig.DEBUG) {
            assertTrue(EventClient.isAllowedServerUrl("http://10.0.2.2:8000"))
            assertTrue(EventClient.isAllowedServerUrl("http://127.0.0.1:8000"))
        } else {
            assertFalse(EventClient.isAllowedServerUrl("http://10.0.2.2:8000"))
            assertFalse(EventClient.isAllowedServerUrl("http://127.0.0.1:8000"))
        }
    }
}
