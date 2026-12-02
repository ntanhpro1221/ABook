package vn.abook.player.ui

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import vn.abook.player.ui.components.SheetDrag

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class SheetDragTest {
    @Test fun feedbackOccursOnlyWhenTheFingerCrossesTheDismissThreshold() = runBlocking {
        var pulses = 0
        val drag = SheetDrag(this, { pulses++ }) { error("No release was requested") }
        drag.height = 400f
        drag.by(100f)
        assertEquals(0, pulses)
        drag.by(1f)
        assertEquals(1, pulses)
        drag.by(50f)
        assertEquals(1, pulses)
        drag.by(-100f)
        assertEquals(1, pulses)
        drag.by(60f)
        assertEquals(2, pulses)
        drag.reset()
        assertEquals(2, pulses)
        drag.by(101f)
        assertEquals(3, pulses)
    }
}
