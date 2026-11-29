package vn.abook.player.ui

import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.util.TypedValue
import android.view.ContextThemeWrapper
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Robolectric
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.annotation.LooperMode
import org.robolectric.shadows.ShadowChoreographer
import vn.abook.player.R
import vn.abook.player.ui.snapshot.captureRoboImage
import vn.abook.player.ui.theme.BrandPalette
import java.time.Duration

/** Render actual launch resources in both modes, including the transparent glyph edge. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], application = android.app.Application::class)
@LooperMode(LooperMode.Mode.PAUSED)
class SplashBackgroundTest {
    private fun context(night: Boolean): ContextThemeWrapper {
        val app = ApplicationProvider.getApplicationContext<android.app.Application>()
        val config = Configuration(app.resources.configuration)
        config.uiMode = (config.uiMode and Configuration.UI_MODE_NIGHT_MASK.inv()) or
            (if (night) Configuration.UI_MODE_NIGHT_YES else Configuration.UI_MODE_NIGHT_NO)
        return ContextThemeWrapper(app.createConfigurationContext(config), R.style.AppTheme_NoActionBarLaunch)
    }

    private fun themeColor(context: ContextThemeWrapper, attr: Int): Int {
        val value = TypedValue()
        assertTrue(context.theme.resolveAttribute(attr, value, true))
        return if (value.resourceId != 0) context.getColor(value.resourceId) else value.data
    }

    @Test fun everyLaunchSurfaceUsesTheIconBackgroundInBothModes() {
        for (night in listOf(false, true)) {
            val ctx = context(night)
            val expected = ctx.getColor(R.color.ic_launcher_background)
            assertEquals(BrandPalette.ICON_BACKGROUND.toInt(), expected)
            for (attr in listOf(androidx.core.splashscreen.R.attr.windowSplashScreenBackground,
                android.R.attr.windowSplashScreenBackground,
                androidx.core.splashscreen.R.attr.windowSplashScreenIconBackgroundColor,
                android.R.attr.windowBackground, android.R.attr.statusBarColor, android.R.attr.navigationBarColor)) {
                assertEquals("night=$night attr=$attr", expected, themeColor(ctx, attr))
            }
            ctx.setTheme(R.style.AppTheme_Startup)
            for (attr in listOf(android.R.attr.windowBackground, android.R.attr.statusBarColor, android.R.attr.navigationBarColor)) {
                assertEquals(expected, themeColor(ctx, attr))
            }
        }
    }

    private fun render(night: Boolean): Bitmap {
        val ctx = context(night)
        val image = Bitmap.createBitmap(360, 780, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(image)
        canvas.drawColor(themeColor(ctx, androidx.core.splashscreen.R.attr.windowSplashScreenBackground))
        val logo = ctx.getDrawable(R.drawable.splash_icon)!!
        logo.setBounds(60, 270, 300, 510)
        logo.draw(canvas)
        return image
    }

    @Test fun splashLightSnapshot() = render(false).captureRoboImage("src/test/snapshots/splash_light.png")
    @Test fun splashDarkSnapshot() = render(true).captureRoboImage("src/test/snapshots/splash_dark.png")

    @Test fun renderedPixelsHaveNoThemeColoredLogoMatte() {
        val light = render(false)
        val dark = render(true)
        assertTrue("Branding must not change with the content theme", light.sameAs(dark))
        val expected = BrandPalette.ICON_BACKGROUND.toInt()
        // Outside the glyph, including every edge of its 240 dp frame.
        for (x in 60 until 300) {
            assertEquals(expected, light.getPixel(x, 270))
            assertEquals(expected, light.getPixel(x, 509))
        }
        for (y in 270 until 510) {
            assertEquals(expected, light.getPixel(60, y))
            assertEquals(expected, light.getPixel(299, y))
        }
    }

    @Test fun exitKeepsAnIntermediateFrameEvenWithSystemAnimationsDisabled() {
        val originalFramePause = ShadowChoreographer.isPaused()
        val originalFrameDelay = ShadowChoreographer.getFrameDelay()
        // Let window attachment finish before taking manual control of vsync.
        ShadowChoreographer.setPaused(false)
        val controller = Robolectric.buildActivity(android.app.Activity::class.java).setup().visible()
        val activity = controller.get()
        val view = android.view.View(activity)
        activity.setContentView(view)
        shadowOf(android.os.Looper.getMainLooper()).idle()
        assertTrue("The splash fade requires a view attached to a visible window", view.isAttachedToWindow)
        // Drive vsync and uptime together; automatic vsync advances the clock
        // again whenever the fade posts its next frame.
        ShadowChoreographer.setPaused(true)
        ShadowChoreographer.setFrameDelay(Duration.ofMillis(16))
        val resolver = activity.contentResolver
        val key = android.provider.Settings.Global.ANIMATOR_DURATION_SCALE
        val original = android.provider.Settings.Global.getFloat(resolver, key, 1f)
        try {
            for (scale in listOf(1f, 0f)) {
                android.provider.Settings.Global.putFloat(resolver, key, scale)
                view.alpha = 1f
                var finished = false
                SplashExit.fade(view) { finished = true }
                shadowOf(android.os.Looper.getMainLooper()).idleFor(Duration.ofMillis(48))
                assertTrue("scale=$scale must fade; alpha=${view.alpha} finished=$finished", view.alpha > 0f && view.alpha < 1f)
                assertTrue(!finished)
                shadowOf(android.os.Looper.getMainLooper()).idleFor(Duration.ofMillis(400))
                assertTrue(finished)
                assertEquals(0f, view.alpha, 0f)
            }
        } finally {
            android.provider.Settings.Global.putFloat(resolver, key, original)
            controller.pause().stop().destroy()
            ShadowChoreographer.setFrameDelay(originalFrameDelay)
            ShadowChoreographer.setPaused(originalFramePause)
        }
    }

    @Test fun detachedSplashRetiresWithoutSchedulingAnotherFrame() {
        val app = ApplicationProvider.getApplicationContext<android.app.Application>()
        val view = android.view.View(app)
        assertTrue(!view.isAttachedToWindow)
        var completions = 0
        SplashExit.fade(view) { completions++ }
        assertEquals(1, completions)
        shadowOf(android.os.Looper.getMainLooper()).idleFor(Duration.ofMillis(400))
        assertEquals(1, completions)
        assertEquals(1f, view.alpha, 0f)
    }
}
