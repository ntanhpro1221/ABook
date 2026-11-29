package vn.abook.player.ui

import android.os.SystemClock
import android.provider.Settings
import android.view.View
import vn.abook.player.ui.theme.MotionMs

/** A short fade remains visible even when the system disables geometric animation. */
internal object SplashExit {
    fun fade(view: View, finished: () -> Unit) {
        // An already detached view cannot receive postOnAnimation callbacks.
        if (!view.isAttachedToWindow) { finished(); return }
        val reduced = Settings.Global.getFloat(view.context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f
        val duration = if (reduced) MotionMs.REDUCED_FADE_MS else MotionMs.SLOW
        val start = SystemClock.uptimeMillis()
        view.postOnAnimation(object : Runnable {
            override fun run() {
                if (!view.isAttachedToWindow) { finished(); return }
                val progress = ((SystemClock.uptimeMillis() - start).toFloat() / duration).coerceIn(0f, 1f)
                view.alpha = (1f - progress) * (1f - progress) * (1f - progress)
                if (progress < 1f) view.postOnAnimation(this) else finished()
            }
        })
    }
}
