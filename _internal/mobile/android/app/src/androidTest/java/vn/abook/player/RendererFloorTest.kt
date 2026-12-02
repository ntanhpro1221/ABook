package vn.abook.player

import android.animation.ValueAnimator
import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import android.view.FrameMetrics
import android.view.PixelCopy
import android.view.View
import android.view.animation.PathInterpolator
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import vn.abook.player.ui.theme.Bezier
import vn.abook.player.ui.theme.MotionMs

@RunWith(AndroidJUnit4::class)
class RendererFloorTest {
    @Test
    fun translatedWindowBitmap() {
        val inst = InstrumentationRegistry.getInstrumentation()
        val label = InstrumentationRegistry.getArguments().getString("label") ?: "renderer-floor"
        val monitor = inst.addMonitor("vn.abook.player.ui.NativeActivity", null, false)
        inst.targetContext.startActivity(Intent().setClassName(inst.targetContext.packageName, "vn.abook.player.ui.NativeActivity")
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
        val activity = monitor.waitForActivityWithTimeout(10000) as Activity?
        inst.removeMonitor(monitor)
        assertNotNull("Native activity must start", activity)
        activity!!
        SystemClock.sleep(2500)
        inst.waitForIdleSync()
        val bitmap = Bitmap.createBitmap(activity.window.decorView.width, activity.window.decorView.height, Bitmap.Config.ARGB_8888)
            .apply { density = Bitmap.DENSITY_NONE }
        val copied = CountDownLatch(1)
        var copyResult = -1
        inst.runOnMainSync {
            PixelCopy.request(activity.window, bitmap, { copyResult = it; copied.countDown() }, Handler(activity.mainLooper))
        }
        assertTrue("Window capture timed out", copied.await(5, TimeUnit.SECONDS))
        assertEquals(PixelCopy.SUCCESS, copyResult)
        File(inst.targetContext.getExternalFilesDir(null), "renderer-floor-$label.png").outputStream().use {
            bitmap.compress(Bitmap.CompressFormat.PNG, 100, it)
        }
        var shift = 0f
        val view = object : View(activity) {
            override fun onDraw(canvas: Canvas) {
                canvas.drawBitmap(bitmap, shift, 0f, null)
                canvas.drawBitmap(bitmap, shift + width, 0f, null)
            }
        }
        inst.runOnMainSync { activity.setContentView(view) }
        inst.waitForIdleSync()
        SystemClock.sleep(600)
        val thread = HandlerThread("renderer-floor-metrics").apply { start() }
        val collecting = AtomicBoolean(false)
        val frames = CopyOnWriteArrayList<JSONObject>()
        val listener = android.view.Window.OnFrameMetricsAvailableListener { _, metric, lost ->
            if (collecting.get()) frames.add(JSONObject()
                .put("intendedNs", metric.getMetric(FrameMetrics.INTENDED_VSYNC_TIMESTAMP))
                .put("totalNs", metric.getMetric(FrameMetrics.TOTAL_DURATION))
                .put("layoutNs", metric.getMetric(FrameMetrics.LAYOUT_MEASURE_DURATION))
                .put("drawNs", metric.getMetric(FrameMetrics.DRAW_DURATION))
                .put("syncNs", metric.getMetric(FrameMetrics.SYNC_DURATION))
                .put("commandNs", metric.getMetric(FrameMetrics.COMMAND_ISSUE_DURATION))
                .put("gpuNs", metric.getMetric(FrameMetrics.GPU_DURATION))
                .put("lostCallbacks", lost))
        }
        inst.runOnMainSync { activity.window.addOnFrameMetricsAvailableListener(listener, Handler(thread.looper)) }
        inst.uiAutomation.executeShellCommand("dumpsys gfxinfo ${inst.targetContext.packageName} reset").close()
        try {
            collecting.set(true)
            repeat(12) {
                inst.runOnMainSync {
                    ValueAnimator.ofFloat(0f, 1f).apply {
                        duration = MotionMs.MEDIUM.toLong()
                        interpolator = PathInterpolator(Bezier.STANDARD_X1, Bezier.STANDARD_Y1, Bezier.STANDARD_X2, Bezier.STANDARD_Y2)
                        addUpdateListener { shift = -(it.animatedValue as Float) * view.width; view.invalidate() }
                        start()
                    }
                }
                SystemClock.sleep(650)
            }
        } finally {
            collecting.set(false)
            inst.runOnMainSync { activity.window.removeOnFrameMetricsAvailableListener(listener); activity.finish() }
            thread.quitSafely()
            File(inst.targetContext.getExternalFilesDir(null), "renderer-floor-$label.json")
                .writeText(JSONObject().put("diagnosticOnly", true).put("frames", JSONArray(frames.toList())).toString(2))
            val descriptor = inst.uiAutomation.executeShellCommand("dumpsys gfxinfo ${inst.targetContext.packageName} framestats")
            File(inst.targetContext.getExternalFilesDir(null), "renderer-floor-$label-gfxinfo.txt")
                .writeText(android.os.ParcelFileDescriptor.AutoCloseInputStream(descriptor).bufferedReader().readText())
        }
    }
}
