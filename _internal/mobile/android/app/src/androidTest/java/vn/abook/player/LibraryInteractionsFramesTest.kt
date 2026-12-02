package vn.abook.player

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import android.view.FrameMetrics
import android.view.accessibility.AccessibilityNodeInfo
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File
import java.util.concurrent.CopyOnWriteArrayList
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Real native input/rendering probe. Seed the original 37-book audit fixture before running.
 * Frame durations are separate from accessibility polling latency; neither is presentation time.
 */
@RunWith(AndroidJUnit4::class)
class LibraryInteractionsFramesTest {
    @Test fun searchOpenAndBack() {
        val inst = InstrumentationRegistry.getInstrumentation()
        val automation = inst.uiAutomation
        val label = InstrumentationRegistry.getArguments().getString("label") ?: "probe"
        require(label.matches(Regex("[A-Za-z0-9_-]+")))
        fun nodes(root: AccessibilityNodeInfo?): List<AccessibilityNodeInfo> =
            if (root == null) emptyList() else listOf(root) + (0 until root.childCount).flatMap { nodes(root.getChild(it)) }
        fun current(): List<AccessibilityNodeInfo> { automation.clearCache(); return nodes(automation.rootInActiveWindow) }
        fun await(reason: String, condition: (List<AccessibilityNodeInfo>) -> Boolean) {
            val deadline = SystemClock.uptimeMillis() + 10000
            while (SystemClock.uptimeMillis() < deadline) {
                if (condition(current())) return
                SystemClock.sleep(30)
            }
            throw AssertionError("Native UI did not reach $reason")
        }
        fun click(node: AccessibilityNodeInfo) {
            var target: AccessibilityNodeInfo? = node
            while (target != null && !target.isClickable) target = target.parent
            assertTrue("Clickable ancestor required", target?.performAction(AccessibilityNodeInfo.ACTION_CLICK) == true)
        }
        val monitor = inst.addMonitor("vn.abook.player.ui.NativeActivity", null, false)
        inst.targetContext.startActivity(Intent().setClassName(inst.targetContext.packageName, "vn.abook.player.ui.NativeActivity")
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
        val activity = monitor.waitForActivityWithTimeout(10000) as Activity
        inst.removeMonitor(monitor)
        await("library") { list -> list.any { it.contentDescription?.toString() == "Tìm sách" } }
        inst.runOnMainSync {
            val books = ((activity.application as AbookApplication).library.state.value as vn.abook.player.ui.data.LibraryState.Ready).books
            assertEquals("Fixed audit fixture", 37, books.size)
        }
        val collector = HandlerThread("library-interaction-metrics").apply { start() }
        val frames = CopyOnWriteArrayList<JSONObject>()
        val listener = android.view.Window.OnFrameMetricsAvailableListener { _, metric, lost ->
            frames += JSONObject().put("totalNs", metric.getMetric(FrameMetrics.TOTAL_DURATION))
                .put("deadlineNs", metric.getMetric(FrameMetrics.DEADLINE)).put("lostCallbacks", lost)
        }
        inst.runOnMainSync { activity.window.addOnFrameMetricsAvailableListener(listener, Handler(collector.looper)) }
        val results = JSONArray()
        fun measure(name: String, action: () -> Unit, ready: (List<AccessibilityNodeInfo>) -> Boolean) {
            frames.clear()
            val start = System.nanoTime()
            action(); await(name, ready)
            val response = (System.nanoTime() - start) / 1e6
            // Include the real transition tail, outside the response latency measurement.
            SystemClock.sleep(600)
            assertTrue("$name must produce frame callbacks", frames.isNotEmpty())
            results.put(JSONObject().put("action", name).put("accessibilityResponseMs", response)
                .put("frames", JSONArray(frames.toList())))
        }
        try {
            repeat(3) {
                measure("search-open", { click(current().first { it.contentDescription?.toString() == "Tìm sách" }) }) { list -> list.any { it.isEditable } }
                measure("search-unicode-whitespace", {
                    val args = Bundle().apply { putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, "Audit\u00a0book\u200312") }
                    assertTrue(current().first { it.isEditable }.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args))
                }) { list -> list.any { it.text?.toString() == "Audit book 12" } && list.none { it.text?.toString() == "Audit book 11" } }
                automation.executeShellCommand("input keyevent KEYCODE_BACK").close()
                SystemClock.sleep(400)
                measure("book-open", { click(current().first { it.text?.toString() == "Audit book 12" }) }) { list -> list.any { it.text?.toString() == "Audit chapter 1" } }
                measure("book-back", { automation.executeShellCommand("input keyevent KEYCODE_BACK").close() }) { list -> list.any { it.isEditable } }
                measure("search-close", { automation.executeShellCommand("input keyevent KEYCODE_BACK").close() }) { list -> list.none { it.isEditable } && list.any { it.text?.toString()?.startsWith("Audit book ") == true && it.text?.toString() != "Audit book 12" } }
            }
        } finally {
            inst.runOnMainSync { activity.window.removeOnFrameMetricsAvailableListener(listener) }
            collector.quitSafely()
            File(inst.targetContext.getExternalFilesDir(null), "library-interactions-$label.json").writeText(
                JSONObject().put("diagnosticOnly", true).put("runStartedNs", System.nanoTime()).put("actions", results).toString(2))
        }
    }
}
