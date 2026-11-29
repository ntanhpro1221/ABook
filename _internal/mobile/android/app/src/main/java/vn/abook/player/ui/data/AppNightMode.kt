package vn.abook.player.ui.data

import android.app.UiModeManager
import android.content.Context
import android.os.Build

/**
 * Startup branding uses the icon background in every mode. Android 12+ still
 * remembers the app's night mode so its first content uses the saved theme.
 * System mode follows the device; older Android versions select it at runtime.
 */
object AppNightMode {
    fun of(theme: ThemeMode): Int = when (theme) {
        ThemeMode.Light -> UiModeManager.MODE_NIGHT_NO
        ThemeMode.Dark -> UiModeManager.MODE_NIGHT_YES
        ThemeMode.System -> UiModeManager.MODE_NIGHT_AUTO
    }

    fun apply(context: Context, theme: ThemeMode, loaded: Boolean, demo: Boolean = false) {
        // SettingsRepo starts at System before its stored choice loads. Preserve the remembered content theme until then.
        if (!loaded || demo || Build.VERSION.SDK_INT < Build.VERSION_CODES.S) return
        context.getSystemService(UiModeManager::class.java)?.setApplicationNightMode(of(theme))
    }
}
