package vn.abook.player.ui

import vn.abook.player.S

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import vn.abook.player.ui.devices.DeviceLinks
import vn.abook.player.ui.export.ExportLinks
import vn.abook.player.M4bExports
import vn.abook.player.Mp3Exports
import android.content.ClipData
import android.content.ComponentCallbacks2
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.core.view.WindowCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import vn.abook.player.AbookApplication
import vn.abook.player.AppLog
import vn.abook.player.BuildConfig
import vn.abook.player.Diagnostics
import vn.abook.player.BookImports
import vn.abook.player.IncomingFile
import vn.abook.player.ui.data.AppNightMode
import vn.abook.player.ui.data.DemoPlaybackCore
import vn.abook.player.ui.data.LibraryState
import vn.abook.player.ui.data.PlayerRepo
import vn.abook.player.ui.nowplaying.AndroidReadAlongSource
import vn.abook.player.ui.nowplaying.DemoReadAlongSource
import vn.abook.player.ui.nowplaying.rememberRepoNowPlaying
import vn.abook.player.ui.screens.SettingsEnv
import vn.abook.player.ui.screens.SettingsLinks
import vn.abook.player.ui.shell.AppShell
import vn.abook.player.ui.pip.PipControl
import vn.abook.player.ui.pip.PipParams
import vn.abook.player.ui.pip.PipSupport
import vn.abook.player.ui.shell.ShellState
import vn.abook.player.ui.studio.StudioRequest
import vn.abook.player.ui.studio.StudioRoute
import androidx.compose.ui.text.font.createFontFamilyResolver
import vn.abook.player.ui.theme.AbookTheme
import vn.abook.player.ui.theme.BeVietnamPro
import vn.abook.player.ui.theme.ThemeReveal
import vn.abook.player.ui.theme.ThemeRevealHost

/**
 * Màn mở app (docs/NATIVE_PHONE_UI.md): một Activity, Compose; nhận cả "Mở bằng" / chia sẻ file (manifest).
 */
class NativeActivity : ComponentActivity() {
    override fun dispatchTouchEvent(event: android.view.MotionEvent): Boolean {
        if (!demo && event.actionMasked == android.view.MotionEvent.ACTION_MOVE) vn.abook.player.Playback.touched("scroll")
        return super.dispatchTouchEvent(event)
    }
    override fun onUserInteraction() {
        super.onUserInteraction()
        if (!demo) vn.abook.player.Playback.touched("touch")
    }

    private val app get() = application as AbookApplication
    private var started = false
    private var contentReady = false
    private val firstContent = kotlinx.coroutines.CompletableDeferred<Unit>()
    private var demo = false
    private lateinit var player: PlayerRepo
    private val playerOwner = Any()
    private lateinit var pip: PipControl

    /** Android 8-11: chính app vừa mở một Activity khác (chọn file, Studio, bảng chia sẻ, hộp xin quyền) - [onUserLeaveHint] cũng nổ ở đó nhưng không phải bạn rời app. */
    private var openedByApp = false

    /** File app khác gửi tới ("Mở bằng", chia sẻ) chờ khung vẽ xong để vào hàng nhập sách ([ShellState.receive]); mở nguội thì khung chưa có, nên cần chỗ đợi. */
    private val incoming = Channel<List<String>>(Channel.UNLIMITED)

    /** Bấm thông báo nhập sách ([vn.abook.player.BookImportNotes]): null = mở "Thêm sách", mã sách = trang của cuốn vừa thêm. Cũng chờ khung vẽ xong. */
    private val imported = Channel<String?>(Channel.UNLIMITED)

    /** Nơi cần mở trong Studio từ xa (thông báo "cần duyệt / đã xong", hàng "Studio" ở Thiết bị): cũng chờ khung vẽ xong rồi [ShellState.openStudio]. */
    private val studioRequests = Channel<StudioRequest>(Channel.UNLIMITED)

    override fun onCreate(savedInstanceState: Bundle?) {
        val splash = installSplashScreen()
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        // Phông Be Vietnam Pro nạp ngay ở luồng nền (bộ nhớ phông dùng chung với Compose): lần dàn chữ đầu tiên của khung đầu khỏi tự nạp từng độ đậm ở luồng chính.
        lifecycleScope.launch(Dispatchers.Default) { createFontFamilyResolver(applicationContext).preload(BeVietnamPro) }
        val library = app.library
        val covers = app.covers
        val demoBooks = if (BuildConfig.DEMO) intent.getIntExtra(DEMO_BOOKS, 0) else 0
        demo = demoBooks > 0
        if (savedInstanceState == null) receive(intent)
        // Chế độ đo: cùng đường thật (PlayerRepo -> cửa sổ Đang nghe) nhưng nguồn là một cuốn giả, không chạm lõi phát thật.
        player = if (demo) PlayerRepo(DemoPlaybackCore(), lifecycleScope, Dispatchers.IO, { null }, { null }) else app.player
        val readAlong = if (demo) DemoReadAlongSource else AndroidReadAlongSource(this)
        val prefs = app.uiPrefs
        val settings = app.settings
        pip = PipControl(PipSupport.available(this)) { enterPip() }
        if (pip.available) {
            addOnPictureInPictureModeChangedListener { info -> pip.active = info.isInPictureInPictureMode }
            // Params của PiP luôn khớp trạng thái phát: nút Phát / Tạm dừng đổi theo, và tự vào PiP chỉ khi công tắc bật + sách đang phát - dừng ở đâu (nút, thông báo, tai nghe) cũng đặt lại ngay (Android 12+ hệ thống tự vào, nên phải đặt trước khi bạn rời app).
            lifecycleScope.launch {
                combine(
                    player.state.map { Triple(it.hasTrack, it.playing, it.buffering) }.distinctUntilChanged(), settings.state.map { it.autoPip }.distinctUntilChanged(),
                ) { track, on -> PipParams.plan(playing = track.second, hasBook = track.first, switchOn = on, buffering = track.third) }
                    .distinctUntilChanged().collect { plan ->
                        try {
                            setPictureInPictureParams(PipParams.build(this@NativeActivity, plan))
                        } catch (error: IllegalStateException) {
                            AppLog.w("Pip", S.s_khong_dat_duoc_thong_so_cua_so_nho_0_2ebecbdd(error.javaClass.simpleName))
                        }
                    }
            }
        }
        if (!demo) app.deviceLinks = deviceLinks
        if (!demo) app.exportLinks = exportLinks
        if (!demo) lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                player.state.map { it.playing }.distinctUntilChanged().collect { playing ->
                    if (playing) settings.offerNotifications { deviceLinks.askNotifications {} }
                }
            }
        }
        // Nhập sách chạy nền và báo tiến độ / kết quả ở thông báo: lượt đầu tiên khi app đang hiện thì mời cho phép thông báo (cùng lời mời một lần như khi phát).
        if (!demo) lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                BookImports.jobs.jobs.map { jobs -> jobs.values.any { it.state == vn.abook.player.ImportJobState.Running } }.distinctUntilChanged().collect { running ->
                    if (running) settings.offerNotifications { deviceLinks.askNotifications {} }
                }
            }
        }
        // Màn chờ giữ tới khi Thư viện có nội dung VÀ đã biết giao diện sáng / tối của bạn: khung đầu đã là lưới bìa đúng màu, không phải màn trống hay
        // màn đổi màu ngay sau khi hiện. Hai lần đọc chạy song song ở luồng nền.
        splash.setKeepOnScreenCondition { library.state.value is LibraryState.Loading || !settings.loaded.value }
        // The content has drawn underneath before this callback. Fade the entire forest
        // surface, including its glyph, so no intermediate theme-colored window flashes.
        splash.setOnExitAnimationListener { provider ->
            SplashExit.fade(provider.view) { provider.remove() }
        }
        lifecycleScope.launch { settings.load() }
        if (demo) library.showDemo(demoBooks, intent.getStringExtra(DEMO_COVERS)) else lifecycleScope.launch { library.refresh() }
        // Dừng phát thì chỗ nghe đã ghi: đọc lại để "Đang nghe" và vạch tiến độ theo kịp.
        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                player.state.map { it.playing }.distinctUntilChanged().drop(1).collect { playing ->
                    if (!playing && !demo) {
                        delay(800)
                        library.refresh()
                    }
                }
            }
        }
        if (!demo) lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                // The cached library is enough for the first frame. Network catalogues
                // publish their updates afterwards, without competing with its disk read.
                firstContent.await()
                kotlinx.coroutines.withContext(Dispatchers.IO) { vn.abook.player.StudioAlerts.checkSoon(this@NativeActivity) }
                launch {
                    while (true) {
                        app.companion.refresh()
                        delay(if (app.companion.state.value.players.any { it.playing }) 2_000 else 8_000)
                    }
                }
                launch {
                    while (true) {
                        app.devices.syncStreamed()
                        delay(8_000)
                    }
                }
            }
        }
        setContent {
            val scope = rememberCoroutineScope()
            val reveal = remember { ThemeReveal(scope) }
            val chosen by settings.state.collectAsStateWithLifecycle()
            val settingsLoaded by settings.loaded.collectAsStateWithLifecycle()
            val dark = chosen.theme.dark(isSystemInDarkTheme())
            // Remember the first content theme. Splash branding itself is independent of this choice.
            LaunchedEffect(chosen.theme, settingsLoaded) {
                AppNightMode.apply(this@NativeActivity, chosen.theme, loaded = settingsLoaded, demo = demo)
            }
            // Biểu tượng thanh trạng thái / điều hướng theo giao diện của APP (app tối trên máy sáng và ngược lại), đổi cùng lúc với giao diện.
            LaunchedEffect(dark) {
                WindowCompat.getInsetsController(window, window.decorView).apply {
                    isAppearanceLightStatusBars = !dark
                    isAppearanceLightNavigationBars = !dark
                }
            }
            ThemeRevealHost(reveal) {
                AbookTheme(dark) {
                    val shell = remember {
                        ShellState(scope) { sort -> lifecycleScope.launch(Dispatchers.IO) { prefs.setSort(sort) } }
                    }
                    val env = remember { SettingsEnv(settings, reveal, links, if (demo) null else app.devices, if (demo) null else app.voice, if (demo) null else app.music, pip, if (demo) null else app.prepare, if (demo) null else app.night, if (demo) null else app.musicLibrary) }
                    LaunchedEffect(shell) { for (files in incoming) shell.receive(app.imports, files) }
                    LaunchedEffect(shell) {
                        for (id in imported) {
                            if (id == null) { shell.showImports(); continue }
                            library.refresh()
                            (library.state.value as? LibraryState.Ready)?.books?.firstOrNull { it.id == id }?.let { shell.showBookPage(it) }
                        }
                    }
                    LaunchedEffect(shell) { for (request in studioRequests) shell.openStudio(request) }
                    LaunchedEffect(Unit) { shell.library.restoreSort(withContext(Dispatchers.IO) { prefs.sort() }) }
                    // Dáng chữ của Đọc theo: đọc một lần lúc mở app, ghi mỗi khi người nghe đổi.
                    LaunchedEffect(shell) {
                        shell.window.look = withContext(Dispatchers.IO) { prefs.readLook() }
                        shell.window.onLook = { look -> lifecycleScope.launch(Dispatchers.IO) { prefs.setReadLook(look) } }
                    }
                    val state by library.state.collectAsStateWithLifecycle()
                    // Thư viện dưới dạng danh sách cuốn cho Đang nghe: lời "Đã nghe hết ..." mời cuốn kế, và hỏi khi máy khác đã nghe xa hơn.
                    val bookList = remember(library) {
                        library.state.map { (it as? vn.abook.player.ui.data.LibraryState.Ready)?.books.orEmpty() }
                            .stateIn(scope, kotlinx.coroutines.flow.SharingStarted.Eagerly, emptyList())
                    }
                    // Bản thử không có kho: trang sách đọc từ chính các cuốn giả (nếu không, trang chương trống và Lịch sử chờ mãi).
                    val bookSource = remember(library) {
                        if (demo) vn.abook.player.ui.data.DemoBookSource { (library.state.value as? vn.abook.player.ui.data.LibraryState.Ready)?.books.orEmpty() } else library
                    }
                    AppShell(
                        shell, state, player, covers, env, onFirstContent = ::onFirstContent, books = bookSource, deletions = library.deletions, companion = if (demo) null else app.companion,
                        nowPlaying = rememberRepoNowPlaying(player, readAlong, env.music, env.voice, bookList, env.prepare, env.night,
                            writeFavorite = { id, on -> bookSource.setFavorite(id, on) }),
                        imports = app.imports, editors = app.editors, exports = if (demo) null else app.exports, demo = demo, askNotifications = deviceLinks.askNotifications, autoPick = !demo,
                        pip = pip, studio = if (demo) null else app.studio,
                    )
                }
            }
        }
    }

    // Mở app là máy tính thấy điện thoại (để "Phát trên điện thoại" được cả khi chưa nghe gì) - Remote.
    override fun onResume() {
        super.onResume()
        vn.abook.player.Remote.foreground = true
        if (!demo) vn.abook.player.SleepTimer.onUserActivity("resume")
    }

    override fun onPause() {
        vn.abook.player.Remote.foreground = false
        super.onPause()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        receive(intent)
    }

    /** "Mở bằng ABook" / chia sẻ một file tới app (địa chỉ lấy ra bằng [IncomingFile]): vào hàng nhập sách như file chọn từ "Thêm sách". */
    private fun receive(intent: Intent?) {
        if (demo || intent == null) return
        StudioRoute.request(intent)?.let { studioRequests.trySend(it) }
        when (intent.action) {
            BookImports.ACTION_SHOW_IMPORTS -> { imported.trySend(null); return }
            BookImports.ACTION_OPEN_BOOK -> { intent.getStringExtra(BookImports.EXTRA_BOOK)?.let { imported.trySend(it) }; return }
        }
        val uri = IncomingFile.uri(intent)
        if (uri == null) {
            if (IncomingFile.textOnly(intent)) Toast.makeText(this, IncomingFile.TEXT_ONLY, Toast.LENGTH_LONG).show()
            return
        }
        runCatching { contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
        incoming.trySend(listOf(uri.toString()))
    }

    // Nơi đang đợi câu trả lời của các hộp hệ thống nằm ở Application ([PendingAnswers]): Activity bị huỷ lúc hộp còn mở thì Activity mới vẫn giao được.
    private val nearby = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted -> app.answers.nearby.deliver(granted) }
    // Từ chối thông báo thì chia sẻ vẫn chạy (chỉ không có thông báo "Tắt chia sẻ").
    private val notifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) { app.answers.notifications.deliver(Unit) }

    /** Cửa ra hệ điều hành của ba màn Thiết bị: Studio của máy tính, trang thông tin ứng dụng, quyền "Thiết bị ở gần" và thông báo. */
    private val deviceLinks = DeviceLinks(
        openStudio = { computer, route -> studioRequests.trySend(StudioRequest(computer, route, fromNotification = false)) },
        openAppSettings = { open(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName"))) },
        askNearby = { result ->
            if (Build.VERSION.SDK_INT < 31) {
                result(true)
            } else {
                app.answers.nearby.expect(result)
                openedByApp = true
                nearby.launch(Manifest.permission.BLUETOOTH_CONNECT)
            }
        },
        askNotifications = { then ->
            if (Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                app.answers.notifications.expect { then() }
                openedByApp = true
                notifications.launch(Manifest.permission.POST_NOTIFICATIONS)
            } else {
                then()
            }
        },
        copyText = { text ->
            val clipboard = getSystemService(android.content.Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
            clipboard != null && runCatching { clipboard.setPrimaryClip(ClipData.newPlainText(S.s_abook_1c37d334, text)) }.isSuccess
        },
        openRelease = { url -> if (url.startsWith(SOURCE_URL)) open(Intent(Intent.ACTION_VIEW, Uri.parse(url))) },
    )

    private val pickFolder = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        app.answers.folder.deliver(result.data?.data?.takeIf { result.resultCode == RESULT_OK }?.toString())
    }
    private val createFile = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        app.answers.file.deliver(result.data?.data?.takeIf { result.resultCode == RESULT_OK }?.toString())
    }

    /** Cửa ra hệ điều hành của màn Xuất sách: bộ chọn thư mục MP3, hộp "tạo file" của M4B và sách nói, bảng chia sẻ file vừa xuất, trang thông tin ứng dụng. */
    private val exportLinks = ExportLinks(
        pickFolder = { result ->
            app.answers.folder.expect(result)
            pickFolder.launch(Mp3Exports.pickIntent(this))
        },
        createFile = { title, result ->
            app.answers.file.expect(result)
            createFile.launch(M4bExports.createIntent(title))
        },
        share = ::shareExport,
        openAppSettings = { open(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName"))) },
    )

    /** Gửi file vừa xuất cho app khác qua bảng chia sẻ của hệ thống (quyền đọc đi kèm); máy không gửi được thì false. */
    private fun shareExport(uri: String, name: String): Boolean = try {
        val file = Uri.parse(uri)
        val send = Intent(Intent.ACTION_SEND).setType(M4bExports.MIME).putExtra(Intent.EXTRA_STREAM, file).putExtra(Intent.EXTRA_TITLE, name)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        send.clipData = ClipData.newRawUri(name, file)
        startActivity(Intent.createChooser(send, null))
        true
    } catch (error: ActivityNotFoundException) {
        false
    } catch (error: SecurityException) {
        false
    }

    /** Cửa ra hệ điều hành của Cài đặt: trang thông báo của ABook, bảng chia sẻ nhật ký, trang mã nguồn. */
    private val links = SettingsLinks(
        openNotificationSettings = {
            open(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName))
        },
        shareLogs = ::shareLogs,
        openSource = { open(Intent(Intent.ACTION_VIEW, Uri.parse(SOURCE_URL))) },
        openRelease = { url ->
            if (url.startsWith("https://github.com/ntanhpro1221/ABook/")) open(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        },
        saveOld = { name, result ->
            app.answers.file.expect(result)
            createFile.launch(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType(vn.abook.player.OldSaves.mimeOf(name)).putExtra(Intent.EXTRA_TITLE, name))
        },
    )

    private fun open(intent: Intent) {
        try {
            startActivity(intent)
        } catch (error: ActivityNotFoundException) {
            AppLog.w("Settings", S.s_may_khong_mo_duoc_0_0265535d(intent.action))
            app.settings.problem.value = S.s_chua_mo_duoc_trinh_duyet_3735f072
        }
    }

    /** "Gửi nhật ký": gom gói ở luồng nền ([Diagnostics.shareIntent]) rồi mở bảng chia sẻ - bạn tự chọn gửi cho ai. */
    private fun shareLogs() {
        lifecycleScope.launch {
            val shared = withContext(Dispatchers.IO) {
                try {
                    Diagnostics.shareIntent(this@NativeActivity)
                } catch (error: Exception) {
                    AppLog.w("Diagnostics", S.s_khong_gom_duoc_nhat_ky_de_gui_0_4f5019a9(error.javaClass.simpleName))
                    app.settings.problem.value = S.s_chua_gui_duoc_nhat_ky_b7c68516
                    null
                }
            } ?: return@launch
            open(shared.first)
            AppLog.i("Diagnostics", S.s_mo_bang_chia_se_nhat_ky_0_byte_3fd57b21(shared.second.length()))
        }
    }

    /** Khung nội dung đầu đã vẽ: báo "vẽ xong" và bắt đầu nghe lõi phát (Playback.init không nằm trong đường mở nguội). */
    private fun onFirstContent() {
        reportFullyDrawn()
        contentReady = true
        if (started) player.attach(playerOwner)
        // Lượt tải còn giữ, chia sẻ đã bật từ lần trước, sách nghe thẳng của máy đã ghép: sau khung đầu, không nằm trong đường mở nguội.
        if (!demo) app.devices.apply { restore(); syncStreamed() }
        if (!demo) {
            app.settings.openRelease = links.openRelease
            app.settings.loadMaintenance()
            lifecycleScope.launch(Dispatchers.IO) { vn.abook.player.AppStartup.run(applicationContext) }
        }
        firstContent.complete(Unit)
    }

    /** Vào cửa sổ nhỏ (PiP) ngay: nút "Cửa sổ mini" của Đang nghe, và [onUserLeaveHint] trên Android 8-11. */
    private fun enterPip() {
        if (!pip.available) return
        try {
            enterPictureInPictureMode(PipParams.build(this, currentPipPlan()))
        } catch (error: IllegalStateException) {
            AppLog.w("Pip", S.s_khong_vao_duoc_cua_so_nho_0_00b1c99d(error.javaClass.simpleName))
        }
    }

    private fun currentPipPlan() = player.state.value.let { PipParams.plan(it.playing, it.hasTrack, app.settings.state.value.autoPip, it.buffering) }

    // Android 12+ tự vào PiP nhờ setAutoEnterEnabled (PipParams); 8-11 thì gọi tay ở đây khi bạn rời app (Home / vuốt).
    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S && pip.available && !openedByApp && !isInPictureInPictureMode && currentPipPlan().autoEnter) enterPip()
    }

    @Suppress("DEPRECATION")
    override fun startActivityForResult(intent: Intent, requestCode: Int, options: Bundle?) {
        openedByApp = true
        super.startActivityForResult(intent, requestCode, options)
    }

    override fun onStart() {
        super.onStart()
        started = true
        openedByApp = false
        pip.active = pip.available && isInPictureInPictureMode
        if (contentReady) player.attach(playerOwner)
    }

    override fun onStop() {
        super.onStop()
        started = false
        player.detach(playerOwner)
    }

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        // Giao diện đã ẩn (phát nền): trả bộ nhớ bìa ngay (ngân sách RAM phát nền, NATIVE_PHONE_UI.md §1).
        if (level >= ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN) app.covers.trim()
    }

    override fun onDestroy() {
        // Application sống lâu hơn Activity (phát nền sau khi bạn bấm Back): gỡ cầu nối của Activity này, không giữ cả cây Compose đã huỷ.
        if (app.deviceLinks === deviceLinks) app.deviceLinks = DeviceLinks()
        if (app.exportLinks === exportLinks) app.exportLinks = ExportLinks()
        super.onDestroy()
    }

    companion object {
        /** Extra của Intent: số sách giả thay Thư viện thật (đo đạc; chỉ bản thử -PbenchAppId, [BuildConfig.DEMO]). */
        const val DEMO_BOOKS = "abook.demo.books"
        /** Optional original artwork for benchmark builds; production never enters demo mode. */
        const val DEMO_COVERS = "abook.demo.covers"

        /** "Mã nguồn mở" (Cài đặt > Nâng cao): trang của ABook trên GitHub - địa chỉ cố định, không nhận từ đâu. */
        const val SOURCE_URL = "https://github.com/ntanhpro1221/ABook/"
    }
}
