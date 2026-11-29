package vn.abook.player.vieneu

import org.junit.Assert.assertTrue
import org.junit.Assert.assertNull
import org.junit.Test
import java.io.File

class G2pTestInputsTest {
    @Test fun unsetOptionalInputRemainsOptional() {
        assertNull(G2pTestInputs.configuredPath("ABOOK_G2P_CALIBRATION_FIXTURE", "rebuild", value = null))
    }

    @Test fun configuredMissingInputFailsWithRecoveryGuidance() {
        val folder = java.nio.file.Files.createTempDirectory("input-contract").toFile()
        try {
            for (value in listOf(File(folder, "missing.json").path, "")) {
                try {
                    G2pTestInputs.configuredPath("ABOOK_G2P_CALIBRATION_FIXTURE", "restore 442 original clips", value = value)
                    throw IllegalStateException("Missing input was accepted")
                } catch (error: AssertionError) {
                    assertTrue(error.message!!.contains("ABOOK_G2P_CALIBRATION_FIXTURE=$value"))
                    assertTrue(error.message!!.contains("restore 442 original clips"))
                }
            }
        } finally {
            folder.delete()
        }
    }
}
