package vn.abook.player

import org.junit.Assert.*
import org.junit.Test

class CastCapabilitiesTest {
    @Test fun defaultsNeverClaimVariableSpeedOrVolume() {
        val dto = CastCapabilities().json()
        assertEquals(1, dto.getJSONArray("rates").length())
        assertEquals(1.0, dto.getJSONArray("rates").getDouble(0), 0.0)
        assertFalse(dto.getBoolean("volume"))
        assertTrue(dto.getBoolean("sleep"))
        assertTrue(CastCapabilities(volume = true).json().getBoolean("volume"))
    }
}
