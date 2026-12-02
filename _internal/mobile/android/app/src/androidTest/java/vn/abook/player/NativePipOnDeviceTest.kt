package vn.abook.player

import android.app.Activity
import android.content.Intent
import android.os.SystemClock
import android.view.accessibility.AccessibilityNodeInfo
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Exercise the production mini button and the OS PiP callback on the dedicated emulator. */
@RunWith(AndroidJUnit4::class)
class NativePipOnDeviceTest {
    @Test fun miniButtonEntersAndRestoresTheNativeActivity() {
        val inst = InstrumentationRegistry.getInstrumentation()
        val automation = inst.uiAutomation
        fun nodes(root: AccessibilityNodeInfo?): List<AccessibilityNodeInfo> =
            if (root == null) emptyList() else listOf(root) + (0 until root.childCount).flatMap { nodes(root.getChild(it)) }
        fun awaitNode(value: String): AccessibilityNodeInfo {
            val deadline = SystemClock.uptimeMillis() + 10000
            while (SystemClock.uptimeMillis() < deadline) {
                automation.clearCache()
                nodes(automation.rootInActiveWindow).firstOrNull {
                    it.text?.toString() == value || it.contentDescription?.toString() == value
                }?.let { return it }
                SystemClock.sleep(40)
            }
            throw AssertionError("Native UI does not expose $value")
        }
        fun click(node: AccessibilityNodeInfo, long: Boolean = false) {
            var target: AccessibilityNodeInfo? = node
            while (target != null && if (long) !target.isLongClickable else !target.isClickable) target = target.parent
            assertTrue(target?.performAction(if (long) AccessibilityNodeInfo.ACTION_LONG_CLICK else AccessibilityNodeInfo.ACTION_CLICK) == true)
        }
        val monitor = inst.addMonitor("vn.abook.player.ui.NativeActivity", null, false)
        fun intent() = Intent().setClassName(inst.targetContext.packageName, "vn.abook.player.ui.NativeActivity")
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        inst.targetContext.startActivity(intent())
        val activity = monitor.waitForActivityWithTimeout(10000) as Activity
        inst.removeMonitor(monitor)
        assertTrue("Emulator must support real PiP", vn.abook.player.ui.pip.PipSupport.available(activity))
        click(awaitNode("Audit book 1"), long = true)
        // Nhãn lấy từ bảng chữ của app (S), không chép tay: bản chép "Mở màn hình đang nghe" theo tên khoá đã sai so với chữ thật "Mở trình phát".
        click(awaitNode(S.s_mo_man_hinh_dang_nghe_2426b4ad))
        val playingBook = Playback.bookId
        assertTrue("A real playback identity is required", playingBook.isNotEmpty())
        click(awaitNode(S.s_them_tuy_chon_a0b4bb6e))
        click(awaitNode(S.s_cua_so_mini_65edeb9b))
        val deadline = SystemClock.uptimeMillis() + 10000
        while (!activity.isInPictureInPictureMode && SystemClock.uptimeMillis() < deadline) SystemClock.sleep(40)
        assertTrue("Production button must enter OS PiP", activity.isInPictureInPictureMode)
        SystemClock.sleep(700)
        File(inst.targetContext.getExternalFilesDir(null), "native-pip.png").outputStream().use {
            assertTrue(automation.takeScreenshot().compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it))
        }
        val descriptor = automation.executeShellCommand("dumpsys activity activities")
        File(inst.targetContext.getExternalFilesDir(null), "native-pip-activities.txt").writeText(
            android.os.ParcelFileDescriptor.AutoCloseInputStream(descriptor).bufferedReader().readText())
        inst.targetContext.startActivity(intent())
        val restoreDeadline = SystemClock.uptimeMillis() + 10000
        while (activity.isInPictureInPictureMode && SystemClock.uptimeMillis() < restoreDeadline) SystemClock.sleep(40)
        assertFalse("Restoring app must leave OS PiP", activity.isInPictureInPictureMode)
        assertEquals("Restoring PiP retains the playback book identity", playingBook, Playback.bookId)
    }
}
