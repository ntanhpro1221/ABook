@file:OptIn(androidx.compose.animation.ExperimentalSharedTransitionApi::class)

package vn.abook.player.ui.nowplaying

import androidx.activity.ComponentActivity
import androidx.activity.BackEventCompat
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.*
import vn.abook.player.ui.createAndroidComposeRule
import vn.abook.player.ui.assertNoTextOverflow
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.DpRect
import androidx.compose.ui.unit.dp
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.onNodeWithText
import org.junit.Assert.assertTrue
import androidx.compose.ui.unit.width
import androidx.compose.ui.unit.height
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.semantics.getOrNull
import vn.abook.player.ui.snapshot.captureRoboImage
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import vn.abook.player.ui.data.CoverLoader
import vn.abook.player.ui.data.PlayerChapter
import vn.abook.player.ui.data.PlayerState
import vn.abook.player.ui.data.FakePrepareSource
import vn.abook.player.ui.data.PreparePlan
import vn.abook.player.ui.data.PreparedChapter
import vn.abook.player.ui.data.PrepareState
import vn.abook.player.ui.data.PrepareStatus
import kotlinx.coroutines.Dispatchers
import vn.abook.player.ui.player.MiniPlayerSlot
import vn.abook.player.ui.player.MorphingMiniPlayer
import vn.abook.player.ui.theme.Abook
import vn.abook.player.ui.theme.AbookTheme

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "w360dp-h780dp-xxhdpi")
class NowPlayingUiTest {
    @get:Rule val rule = createAndroidComposeRule<ComponentActivity>()
    private lateinit var window: NowPlayingWindowState
    private lateinit var model: FakeNowPlayingModel
    private lateinit var scope: CoroutineScope
    private val miniCovers = CoverLoader()

    private fun show(dark: Boolean = false, expanded: Boolean = true, reading: Boolean = false,
                     playing: Boolean = false, sheet: PlayerSheet? = null, longTitles: Boolean = false, base: NowPlayingState? = null,
                     prepare: vn.abook.player.ui.data.PrepareState? = null, fontScale: Float = 1f, voiceSettings: (() -> Unit)? = null) {
        val initial = (base ?: FakeNowPlayingModel.demoState()).copy(playing = playing,
            chapterTitle = if (longTitles) LONG_CHAPTER else FakeNowPlayingModel.demoState().chapterTitle,
            bookTitle = if (longTitles) LONG_BOOK else FakeNowPlayingModel.demoState().bookTitle)
        model = FakeNowPlayingModel(initial, prepare = prepare)
        rule.setContent {
            val density = LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(density.density, fontScale)) {
            AbookTheme(dark) {
                scope = rememberCoroutineScope()
                window = rememberNowPlayingWindowState()
                window.voiceSettings = voiceSettings
                LaunchedEffect(Unit) {
                    window.reading = reading
                    if (expanded) window.open()
                    if (sheet != null) window.openSheet(sheet)
                }
                // The real mini player (not a stand-in) over a tab-bar-sized strip, as in the shell: it is the morph source.
                NowPlayingLayer(model, window, sampleClock = false) {
                    Column(Modifier.fillMaxSize().background(Abook.colors.bg)) {
                        Box(Modifier.weight(1f).fillMaxWidth()) { BasicText("Thư viện", style = Abook.type.screenTitle) }
                        val now by model.state.collectAsState()
                        MiniPlayerSlot(visible = true) {
                            MorphingMiniPlayer(
                                PlayerState(
                                    bookId = now.bookId, bookTitle = now.bookTitle, chapterId = now.chapterId, chapterTitle = now.chapterTitle,
                                    playing = now.playing, durationMs = now.durationMs, cover = now.cover,
                                ),
                                { model.position.milliseconds.value }, miniCovers, model::toggle, window::open,
                            )
                        }
                        Box(Modifier.fillMaxWidth().height(56.dp).background(Abook.colors.panel))
                    }
                }
            }
            }
        }
        rule.waitForIdle()
    }
    /** The real mini player stays composed under the window (hidden from accessibility), so text of the window itself is looked up inside it. */
    private fun inWindow(matcher: SemanticsMatcher) = matcher and hasAnyAncestor(hasTestTag("now_playing"))
    private fun shot(name: String) {
        if (name.contains("sleep") || name.contains("speed") || name.contains("audio")) {
            val origin = rule.onRoot().fetchSemanticsNode().boundsInRoot.topLeft
            val key = androidx.compose.ui.semantics.SemanticsProperties.TestTag
            for (node in rule.onAllNodes(SemanticsMatcher.keyIsDefined(key), useUnmergedTree = true).fetchSemanticsNodes()) {
                val tag = node.config[key]
                if (tag.contains("_tick_") || tag.contains("_label_") || tag.endsWith("_section_label") || tag.endsWith("_value_text") || tag.endsWith("_ruler")) {
                    val r = node.boundsInRoot.translate(-origin.x, -origin.y)
                    println("PICKER3_COORD image=np_$name.png tag=$tag x=${r.left} y=${r.top} w=${r.width} h=${r.height}")
                }
            }
        }
        rule.onRoot().captureRoboImage("src/test/snapshots/np_$name.png")
    }
    private fun bounds(tag: String): DpRect {
        if (tag != "now_playing") return rule.onNodeWithTag(tag).getUnclippedBoundsInRoot()
        // The window is laid out at its final size and clipped by a rectangle that grows out of the bar (graphicsLayer only), so the container's
        // bounds are the window state's own clip rectangle, in the overlay's pixels.
        val layer = rule.onNodeWithTag("now_playing_bounds").getUnclippedBoundsInRoot()
        val clip = with(rule.density) { window.containerBounds(layer.width.toPx(), layer.height.toPx()) }
        return with(rule.density) { DpRect(clip.left.toDp(), clip.top.toDp(), clip.right.toDp(), clip.bottom.toDp()) }
    }
    private fun assertBounds(a: DpRect, b: DpRect, tolerance: Float = 1f) {
        assertEquals("left", a.left.value, b.left.value, tolerance)
        assertEquals("top", a.top.value, b.top.value, tolerance)
        assertEquals("width", a.width.value, b.width.value, tolerance)
        assertEquals("height", a.height.value, b.height.value, tolerance)
    }

    @Test fun playingLight() { show(playing = true); shot("playing_light") }
    @Test fun playingDark() { show(dark = true, playing = true); shot("playing_dark") }
    @Test fun pausedLight() { show(); shot("paused_light") }
    @Test fun pausedDark() { show(dark = true); shot("paused_dark") }
    @Test fun readingLight() { show(reading = true); shot("reading_light") }
    @Test fun readingDark() { show(dark = true, reading = true); shot("reading_dark") }
    @Test fun speedLight() { show(sheet = PlayerSheet.Speed); shot("speed_light") }
    @Test fun speedDark() { show(dark = true, sheet = PlayerSheet.Speed); shot("speed_dark") }
    @Test fun sleepLight() { show(sheet = PlayerSheet.Sleep); shot("sleep_light") }
    @Test fun sleepDark() { show(dark = true, sheet = PlayerSheet.Sleep); shot("sleep_dark") }

    private fun voiceAffordance(dark: Boolean) {
        var opened = false
        show(dark = dark, reading = true, sheet = PlayerSheet.Voice, base = FakeNowPlayingModel.demoState().copy(
            voices = List(6) { PlayerVoice("device:test$it", "Tiếng Việt ${it + 1}") }, voiceId = "device:test0"), voiceSettings = { opened = true })
        rule.onNodeWithTag("voice_add").assertIsDisplayed()
        shot(if (dark) "voice_affordance_dark" else "voice_affordance_light")
        rule.onNodeWithTag("voice_add").performClick()
        org.junit.Assert.assertTrue(opened)
    }
    /** Soát 17-11: viên "Kéo xuống còn giọng khác" giữ cú BẤM (chạm nó không chọn giọng nằm dưới) nhưng để cú VUỐT bắt đầu trên nó cuộn danh sách
     *  giọng - đúng chỗ nó mời kéo. Bản trước (pointerInput{detectTapGestures}) chặn luôn cú vuốt. */
    @Test fun voiceHintSwallowsTapsButScrolls() {
        show(reading = true, sheet = PlayerSheet.Voice, base = FakeNowPlayingModel.demoState().copy(
            voices = List(30) { PlayerVoice("device:test$it", "Tiếng Việt ${it + 1}") }, voiceId = "device:test0"))
        rule.waitForIdle()
        val hint = rule.onNodeWithTag("voice_more_hint").fetchSemanticsNode().boundsInRoot
        val rowUnder = rule.onAllNodes(SemanticsMatcher("voice row") { node ->
            node.config.getOrNull(androidx.compose.ui.semantics.SemanticsProperties.TestTag)?.startsWith("voice_device:") == true
        }).fetchSemanticsNodes().firstOrNull { it.boundsInRoot.contains(hint.center) }
        org.junit.Assert.assertNotNull("a voice row lies under the hint", rowUnder)
        rule.onRoot().performTouchInput { click(hint.center) }
        rule.waitForIdle()
        assertEquals("a tap on the hint picked the voice under it", "device:test0", model.state.value.voiceId)
        rule.onNodeWithTag("voice_more_hint").assertExists()
        val first = rule.onNodeWithTag("voice_device:test0").fetchSemanticsNode().boundsInRoot.top
        rule.onRoot().performTouchInput {
            down(hint.center)
            repeat(10) { moveBy(androidx.compose.ui.geometry.Offset(0f, -30f)) }
            up()
        }
        rule.waitForIdle()
        val after = rule.onAllNodesWithTag("voice_device:test0").fetchSemanticsNodes().firstOrNull()?.boundsInRoot?.top ?: Float.NEGATIVE_INFINITY
        org.junit.Assert.assertTrue("a swipe from the hint did not scroll the voice list: $first -> $after", after < first - 100f)
        assertEquals("device:test0", model.state.value.voiceId)
    }
    @Test fun voiceAffordanceLight() = voiceAffordance(false)
    @Test fun voiceAffordanceDark() = voiceAffordance(true)
    // Bộ chọn giá trị (DESIGN mục 6): ảnh gallery mỗi tấm đã chuyển, sáng / tối, 360 dp, chữ 130 %.
    @Test fun pickerSpeedLargeLight() { show(sheet = PlayerSheet.Speed, fontScale = 1.3f); shot("picker_speed_font130_light") }
    @Test fun pickerSpeedLargeDark() { show(dark = true, sheet = PlayerSheet.Speed, fontScale = 1.3f); shot("picker_speed_font130_dark") }
    @Test fun pickerSleepLargeLight() { show(sheet = PlayerSheet.Sleep, fontScale = 1.3f); shot("picker_sleep_font130_light") }
    @Test fun pickerSleepLargeDark() { show(dark = true, sheet = PlayerSheet.Sleep, fontScale = 1.3f); shot("picker_sleep_font130_dark") }
    @Test fun pickerLookLargeLight() { show(sheet = PlayerSheet.Look, fontScale = 1.3f); shot("picker_look_font130_light") }
    @Test fun pickerLookLargeDark() { show(dark = true, sheet = PlayerSheet.Look, fontScale = 1.3f); shot("picker_look_font130_dark") }
    @Test @Config(qualifiers = "w360dp-h3400dp-xxhdpi") fun pickerAudioLight() {
        show(sheet = PlayerSheet.Audio)
        println("PICKER2_AUDIO_SHEET_DP=${bounds("player_sheet_audio").height.value}")
        val layout = rule.onNodeWithTag("player_sheet_audio").fetchSemanticsNode().layoutInfo
        val frames = (layout.getModifierInfo().map { it.coordinates } + layout.coordinates).map { it.boundsInRoot() }
        val frame = androidx.compose.ui.geometry.Rect(frames.minOf { it.left }, frames.minOf { it.top }, frames.maxOf { it.right }, frames.maxOf { it.bottom })
        val rootFrame = rule.onRoot().fetchSemanticsNode().layoutInfo.coordinates.boundsInRoot()
        println("PICKER2_AUDIO_FRAME_PX=${frame.left},${frame.top},${frame.right},${frame.bottom};ROOT_TOP_PX=${rootFrame.top}")
        println("PICKER2_AUDIO_OUTER_DP=${frame.height / rule.density.density}")
        shot("picker_audio_light")
    }
    @Test @Config(qualifiers = "w360dp-h3400dp-xxhdpi") fun pickerAudioDark() { show(dark = true, sheet = PlayerSheet.Audio); shot("picker_audio_dark") }
    @Test @Config(qualifiers = "w360dp-h3400dp-xxhdpi") fun pickerAudioLargeLight() { show(sheet = PlayerSheet.Audio, fontScale = 1.3f); shot("picker_audio_font130_light") }
    @Test @Config(qualifiers = "w360dp-h3400dp-xxhdpi") fun pickerAudioLargeDark() { show(dark = true, sheet = PlayerSheet.Audio, fontScale = 1.3f); shot("picker_audio_font130_dark") }
    @Test fun pickerSleepChaptersLight() {
        show(sheet = PlayerSheet.Sleep)
        rule.onNodeWithTag("sleep_chapters_up").performClick()
        rule.onNodeWithTag("sleep_chapters_up").performClick()
        rule.runOnIdle { assertEquals(SleepKind.Off, model.state.value.sleep.kind) }
        rule.onNodeWithTag("sleep_chapters_value").performClick()
        rule.waitForIdle()
        assertEquals(SleepKind.Chapter, model.state.value.sleep.kind)
        assertEquals(3, model.state.value.sleep.minutes)
        rule.onNodeWithTag("sleep_chapters").assertIsSelected()
        rule.onNode(hasTestTag("sleep_chapters") and hasAnyDescendant(hasText("3")), useUnmergedTree = true).assertExists()
        rule.onAllNodes(hasText("Hết 3 chương") and hasAnyAncestor(hasTestTag("player_sheet_sleep"))).assertCountEquals(1)
        shot("picker_sleep_chapters_light")
    }
    @Test fun sleepStepButtonsOnlyDraftUntilDone() {
        show(sheet = PlayerSheet.Sleep)
        rule.onNodeWithTag("sleep_picker_up").performClick()
        rule.runOnIdle { assertEquals(SleepKind.Off, model.state.value.sleep.kind) }
        rule.onNodeWithTag("sleep_confirm").performClick()
        rule.runOnIdle {
            assertEquals(SleepKind.Minutes, model.state.value.sleep.kind)
            assertEquals(31, model.state.value.sleep.minutes)
        }
    }
    @Test fun chaptersLight() { show(sheet = PlayerSheet.Chapters); shot("chapters_light") }
    @Test fun chaptersDark() { show(dark = true, sheet = PlayerSheet.Chapters); shot("chapters_dark") }
    @Test fun longTitlesLight() { show(longTitles = true); rule.onNode(inWindow(hasText(LONG_CHAPTER))).assertIsDisplayed(); shot("long_light") }
    @Test fun longTitlesDark() { show(dark = true, longTitles = true); rule.onNode(inWindow(hasText(LONG_BOOK))).assertIsDisplayed(); shot("long_dark") }

    @Test fun titlesAndNoticesKeepThePlayerAnchorsAtLargeFontScale() {
        show(fontScale = 1.3f)
        shot("anchors_font130_light")
        val tags = listOf("player_cover", "player_chapter", "player_seek", "transport")
        val original = tags.associateWith(::bounds)
        val base = model.state.value
        val variants = listOf(
            // Tên chương HAI dòng (DESIGN 5.5: ô tên chương cao sẵn hai dòng) + tên sách dài chạy chữ: không mốc nào dời, kể cả khối tên
            "long" to base.copy(chapterTitle = TWO_LINE_CHAPTER, bookTitle = LONG_BOOK),
            "sleep" to base.copy(sleep = PlayerSleep(SleepKind.Minutes, 30, true)),
            "error" to base.copy(error = "Không đọc được chương này. Hãy thử lại."),
            "ended" to base.copy(ended = true),
            "caught_up" to base.copy(ended = true, whole = false),
        )
        for ((name, state) in variants) {
            rule.runOnUiThread { model.update(state) }
            rule.waitForIdle()
            for (tag in tags) assertBounds(original.getValue(tag), bounds(tag))
            shot("anchor_${name}_font130_light")
            assertTrue(rule.assertNoTextOverflow() > 8)
        }
        // Dài hơn hai dòng: ô tên chương cao thêm (chữ sách không bị cắt), bìa nhường chỗ - thanh tua và nút phát vẫn đứng yên
        rule.runOnUiThread { model.update(base.copy(chapterTitle = LONG_CHAPTER)) }
        rule.waitForIdle()
        rule.onNode(inWindow(hasText(LONG_CHAPTER))).assertIsDisplayed()
        assertTrue("ô tên chương cao thêm", bounds("player_chapter").height > original.getValue("player_chapter").height)
        for (tag in listOf("player_seek", "transport")) assertBounds(original.getValue(tag), bounds(tag))
        assertTrue(rule.assertNoTextOverflow() > 8)
    }

    @Test fun secondaryActionsShareOneLabelLineAndEqualColumns() {
        show()
        val labels = listOf("Tốc độ", "Yêu thích", "Hẹn giờ", "Chương").map { rule.onNodeWithText(it, useUnmergedTree = true).getUnclippedBoundsInRoot() }
        // Nhãn dưới cùng một đường dù ô trên là chữ ("1×") hay icon.
        labels.forEach { assertEquals("đáy nhãn lệch: $labels", labels[0].bottom.value, it.bottom.value, 0.5f) }
        // Bốn cột bằng nhau: khoảng giữa các tâm bằng nhau.
        val centers = labels.map { (it.left.value + it.right.value) / 2 }
        for (i in 1 until centers.lastIndex) assertEquals("tâm không cách đều: $centers", centers[1] - centers[0], centers[i + 1] - centers[i], 1f)
    }

    // ---- thả tim (heart): nút trong hàng nút phụ, không đè bìa / điều khiển (bài học chipfix) ----

    private fun loved() = FakeNowPlayingModel.demoState().copy(favorite = true)

    @Test fun heartTapTogglesAndNamesTheAction() {
        show()
        rule.onNodeWithTag("player_favorite").assertContentDescriptionEquals("Yêu thích").performClick()
        rule.waitForIdle()
        assertEquals("favorite:true", model.actions.last())
        rule.onNodeWithTag("player_favorite").assertContentDescriptionEquals("Bỏ yêu thích").performClick()
        rule.waitForIdle()
        assertEquals("favorite:false", model.actions.last())
    }

    @Test fun heartNeverOverlapsTheCoverOrControls() {
        show(base = loved())
        val heart = bounds("player_favorite")
        for (tag in listOf("player_cover", "player_seek", "transport", "player_speed", "player_sleep", "player_chapters")) {
            val other = bounds(tag)
            val overlap = heart.left < other.right && other.left < heart.right && heart.top < other.bottom && other.top < heart.bottom
            assertFalse("tim chồng lên $tag: $heart / $other", overlap)
        }
    }

    @Test fun heartOffLight() { show(); shot("heart_off_light") }
    @Test fun heartOnLight() { show(base = loved()); shot("heart_on_light") }
    @Test fun heartOffDark() { show(dark = true); shot("heart_off_dark") }
    @Test fun heartOnDark() { show(dark = true, base = loved()); shot("heart_on_dark") }
    @Test fun heartOnLargeLight() { show(base = loved(), fontScale = 1.3f); rule.assertNoTextOverflow(); shot("heart_on_font130_light") }

    @Test fun readingHeaderKeepsCoverAndTitlesBesideEachOtherAboveTheText() {
        show(reading = true)
        val cover = bounds("player_cover_small")
        val chapter = rule.onNode(inWindow(hasText(FakeNowPlayingModel.demoState().chapterTitle)), useUnmergedTree = true).getUnclippedBoundsInRoot()
        val text = bounds("read_along_text")
        assertEquals("ô bìa nhỏ 48 dp", 48f, cover.width.value, 0.5f)
        assertTrue("tên chương đứng cạnh bìa nhỏ: $cover / $chapter", chapter.left >= cover.right)
        assertTrue("tên chương nằm trên vùng chữ: $chapter / $text", chapter.bottom <= text.top + 0.5.dp)
        assertTrue("không còn nút đáy kiểu cũ", rule.onAllNodesWithText("Đóng đọc theo").fetchSemanticsNodes().isEmpty())
    }
    @Test fun readingModeMidTransition() {
        show()
        rule.mainClock.autoAdvance = false
        rule.onNodeWithTag("mode_read").performClick()
        rule.mainClock.advanceTimeBy(160)
        shot("reading_mid")
        // Giữa chuyển cảnh, chữ chương luôn nằm dưới mép bìa và khối tên đang thu lại - không đè lên nhau.
        val cover = rule.onNodeWithTag("player_cover").getUnclippedBoundsInRoot()
        // Tên sách dưới bìa (không phải chữ trang trí trên bìa tự vẽ).
        val book = rule.onAllNodes(inWindow(hasText(FakeNowPlayingModel.demoState().bookTitle)), useUnmergedTree = true)
            .filterToOne(!hasTestTag("cover_title")).getUnclippedBoundsInRoot()
        val text = rule.onNodeWithTag("read_along_text").getUnclippedBoundsInRoot()
        assertTrue("chữ đè tên: $book / $text", text.top >= book.bottom - 0.5.dp)
        assertTrue("chữ đè bìa: $cover / $text", text.top >= cover.top)
    }
    @Test fun tappingTheCoverSwitchesModeBothWays() {
        show()
        rule.onNodeWithTag("player_cover").performClick()
        rule.onNodeWithTag("read_along_text").assertIsDisplayed()
        rule.onNodeWithTag("mode_read").assertIsSelected()
        // Chạm vào chữ khi đang đọc không được đưa về chế độ nghe.
        rule.onNodeWithTag("read_along_text").performClick()
        rule.onNodeWithTag("mode_read").assertIsSelected()
        rule.onNodeWithTag("player_cover_small").performClick()
        rule.onNodeWithTag("read_along_text").assertDoesNotExist()
        rule.onNodeWithTag("mode_listen").assertIsSelected()
    }

    @Test fun moreSheetHoldsOnlyWhatThePhoneLacks() {
        show(sheet = PlayerSheet.More)
        shot("more_light")
        // Âm lượng thiết bị là việc của phím cứng; hàng "Sắp có" tắt sẵn không phải lựa chọn; "Về chỗ cũ" nằm cạnh thanh tua.
        listOf("Âm lượng", "Sắp có", "Chỗ vừa nghe").forEach {
            assertTrue("còn hàng \"$it\"", rule.onAllNodesWithText(it, substring = true).fetchSemanticsNodes().isEmpty())
        }
        // Không có nguồn nhạc (bản thử) thì không có hàng "Nhạc nền"; hàng thật và tấm của nó: MusicScreenTest.
        assertTrue(rule.onAllNodesWithText("Nhạc nền").fetchSemanticsNodes().isEmpty())
        rule.onNodeWithTag("player_sheet_more").assertIsDisplayed()
    }
    @Test fun sheetHandleReallyDragsAndCloses() {
        show(sheet = PlayerSheet.Speed)
        assertTrue("không còn nút đóng trùng Back", rule.onAllNodesWithContentDescription("Đóng").fetchSemanticsNodes().size <= 1)
        rule.onNodeWithTag("player_sheet_grip").performTouchInput { swipeDown(startY = centerY, endY = centerY + 40f, durationMillis = 300) }
        rule.onNodeWithTag("player_sheet_speed").assertIsDisplayed()
        rule.onNodeWithTag("player_sheet_grip").performTouchInput { swipeDown(startY = centerY, endY = centerY + 900f, durationMillis = 200) }
        rule.waitForIdle()
        rule.onNodeWithTag("player_sheet_speed").assertDoesNotExist()
        rule.onNodeWithTag("now_playing").assertIsDisplayed()
    }
    /** Chủ sách 09-11: chạm chỗ trống TRONG tấm không đóng tấm - chỉ nền tối đóng. */
    private fun tapInsideKeepsOpen(sheet: PlayerSheet) {
        show(sheet = sheet)
        val tag = "player_sheet_${sheet.name.lowercase()}"
        // Dòng tên tấm, mép phải: không nút nào ở đó.
        rule.onNodeWithTag(tag).performTouchInput { click(Offset(width - 12f, 48.dp.toPx())) }
        rule.waitForIdle()
        rule.onNodeWithTag(tag).assertIsDisplayed()
        rule.onNodeWithContentDescription("Đóng").performClick() // nền tối thì đóng
        rule.waitForIdle()
        rule.onNodeWithTag(tag).assertDoesNotExist()
    }
    @Test fun aTapOnEmptySpaceInsideSpeedKeepsItOpen() = tapInsideKeepsOpen(PlayerSheet.Speed)
    @Test fun aTapOnEmptySpaceInsideChaptersKeepsItOpen() = tapInsideKeepsOpen(PlayerSheet.Chapters)

    /** Kéo xuống từ GIỮA tấm (không chỉ vạch kéo) 30 % chiều cao, chậm (không phải vuốt nhanh): tấm đóng - cả tấm có danh sách cuộn (Chương).
     *  Tay đi thêm đúng ngưỡng nhận kéo để TẤM đi 30 %: tấm Tốc độ (bộ chọn giá trị) thấp, ngưỡng 16 dp của Robolectric ăn hết phần dư 5 %. */
    private fun middleDragCloses(sheet: PlayerSheet) {
        show(sheet = sheet)
        val tag = "player_sheet_${sheet.name.lowercase()}"
        rule.onNodeWithTag(tag).performTouchInput { swipeDown(startY = centerY, endY = centerY + height * .3f + viewConfiguration.touchSlop, durationMillis = 900) }
        rule.waitForIdle()
        rule.onNodeWithTag(tag).assertDoesNotExist()
    }
    @Test fun aThirtyPercentDragFromTheMiddleClosesSpeed() = middleDragCloses(PlayerSheet.Speed)
    @Test fun aThirtyPercentDragFromTheMiddleClosesChapters() = middleDragCloses(PlayerSheet.Chapters)

    @Test fun aShortDragFromTheMiddleSnapsBack() {
        show(sheet = PlayerSheet.Chapters)
        rule.onNodeWithTag("player_sheet_chapters").performTouchInput { swipeDown(startY = centerY, endY = centerY + height * .1f, durationMillis = 900) }
        rule.waitForIdle()
        rule.onNodeWithTag("player_sheet_chapters").assertIsDisplayed()
    }

    /** Thêm tuỳ chọn: mọi dòng một icon; Trang sách và Cửa sổ mini (cuối) có khi có đường; hàng nút chính chỉ còn ba ô. */
    @Test fun moreSheetRowsAllHaveIconsAndMiniWindowIsLast() {
        show()
        var entered = 0
        var opened = 0
        rule.runOnIdle { window.miniWindow = { entered++ }; window.bookPage = { opened++ }; window.openSheet(PlayerSheet.More) }
        rule.waitForIdle()
        rule.onNodeWithTag("player_mini").assertDoesNotExist()
        val rows = listOf("more_audio", "more_voice", "more_book", "more_mini").map { rule.onNodeWithTag(it).getUnclippedBoundsInRoot() }
        rows.zipWithNext().forEach { (a, b) -> assertTrue("thứ tự dòng: $rows", a.top < b.top) }
        val icons = rule.onAllNodesWithTag("sheet_row_icon", useUnmergedTree = true).fetchSemanticsNodes()
        assertEquals(rule.onAllNodes(hasTestTag("more_audio") or hasTestTag("more_voice") or hasTestTag("more_look") or hasTestTag("more_devices")
            or hasTestTag("more_book") or hasTestTag("more_mini")).fetchSemanticsNodes().size, icons.size)
        rule.onNodeWithTag("more_mini").performClick()
        rule.waitForIdle()
        assertEquals(1, entered)
        rule.onNodeWithTag("player_sheet_more").assertDoesNotExist()
    }

    /** Dòng Trang sách gọi đúng đường tới trang sách mà tên sách trong trình phát dùng (window.bookPage), rồi đóng tấm. */
    @Test fun moreSheetBookRowOpensTheBookPage() {
        show()
        var opened = 0
        rule.runOnIdle { window.bookPage = { opened++ }; window.openSheet(PlayerSheet.More) }
        rule.waitForIdle()
        rule.onNodeWithTag("more_book").performClick()
        rule.waitForIdle()
        assertEquals(1, opened)
        rule.onNodeWithTag("player_sheet_more").assertDoesNotExist()
    }

    /** Âm thanh: nhóm Giọng đọc có Âm lượng 0-200 %, Âm sắc một hàng, Cao độ rồi Về mặc định ở cuối. */
    @Test fun audioPageOrderAndToneRow() {
        vn.abook.player.AudioFx.update(vn.abook.player.AudioFxSettings())
        show(sheet = PlayerSheet.Audio)
        shot("audio_light")
        rule.onNodeWithTag("audiofx_voice").assertIsDisplayed()
        rule.onNodeWithTag("audiofx_tones").assertExists()
        assertTrue(rule.onAllNodesWithText("80 Hz").fetchSemanticsNodes().isEmpty())
        rule.onNodeWithTag("audiofx_tones").performClick()
        rule.waitForIdle()
        rule.onNodeWithTag("tone_clear").performClick()
        rule.runOnIdle { rule.activity.onBackPressedDispatcher.onBackPressed() }
        rule.waitForIdle()
        rule.onNodeWithTag("player_sheet_audio").assertExists()
        rule.onNodeWithTag("tone_page").assertDoesNotExist()
        rule.onNodeWithText("Giọng rõ").assertExists()
        rule.onNodeWithTag("audiofx_tones").performClick()
        rule.waitForIdle()
        rule.runOnIdle { vn.abook.player.AudioFx.changeTone { it.save("Mine");it.edit(2,7.0) } }
        rule.onNodeWithTag("sheet_back").performClick()
        rule.waitForIdle()
        rule.onNodeWithTag("tone_overwrite").performScrollTo().performClick()
        rule.waitForIdle()
        rule.onNodeWithTag("player_sheet_audio").assertExists()
        assertEquals(7.0,vn.abook.player.AudioFx.current.bands[2],0.0)
        val voice = rule.onNodeWithTag("audiofx_voice").getUnclippedBoundsInRoot()
        val pitch = rule.onNodeWithTag("audiofx_pitch").getUnclippedBoundsInRoot()
        val reset = rule.onNodeWithTag("audiofx_reset").getUnclippedBoundsInRoot()
        assertTrue(voice.top < pitch.top && pitch.top < reset.top)
        rule.onNodeWithText("Âm lượng").assertExists()
        listOf("Equalizer", "Preset", "Tăng âm").forEach {
            assertTrue("còn \"$it\"", rule.onAllNodesWithText(it).fetchSemanticsNodes().isEmpty())
        }
        rule.onNodeWithTag("audiofx_reset").performScrollTo().performClick()
        rule.onNodeWithTag("destructive_confirm").assertIsDisplayed()
        assertTrue(vn.abook.player.AudioFxSettings() != vn.abook.player.AudioFx.current)
        rule.onNodeWithTag("destructive_accept").performClick()
        rule.waitForIdle()
        assertEquals(vn.abook.player.AudioFxSettings(), vn.abook.player.AudioFx.current)
    }

    /** Hai tấm làm lại ở bề ngang máy phổ biến (412 dp): Âm sắc vẫn một hàng, mọi dòng Thêm tuỳ chọn có icon. */
    @Config(qualifiers = "w412dp-h892dp-xxhdpi")
    @Test fun moreAndAudioAt412() {
        vn.abook.player.AudioFx.update(vn.abook.player.AudioFxSettings())
        show(sheet = PlayerSheet.More)
        shot("more_412_light")
        rule.runOnIdle { window.openSheet(PlayerSheet.Audio) }
        rule.waitForIdle()
        shot("audio_412_light")
        rule.onNodeWithTag("audiofx_tones").assertIsDisplayed()
        rule.onNodeWithTag("audiofx_tones").performClick()
        rule.waitForIdle()
        rule.onNodeWithTag("tone_page").assertExists()

    }

    /** Chủ sách 30-10: giờ đổi tại chỗ, không có khung nào mà dòng cũ và dòng mới cùng hiện (trượt). */
    @Test fun timeReadoutsChangeInPlaceWithoutRolling() {
        show(playing = true)
        rule.mainClock.autoAdvance = false
        rule.runOnUiThread { model.skip(15) }
        rule.mainClock.advanceTimeByFrame()
        rule.mainClock.advanceTimeBy(40)
        for (tag in listOf("time_elapsed", "time_left")) {
            val texts = rule.onAllNodes(inWindow(hasTestTag(tag)), useUnmergedTree = true).fetchSemanticsNodes()
                .flatMap { it.config.getOrElse(androidx.compose.ui.semantics.SemanticsProperties.Text) { emptyList() } }
            assertEquals("$tag shows one line mid-change: $texts", 1, texts.size)
        }
        rule.mainClock.autoAdvance = true
    }

    private fun assertReturnFloatsAboveAllPlaybackControls(fontScale: Float) {
        show(reading = true, fontScale = fontScale)
        rule.runOnUiThread { model.update(model.state.value.copy(returnAvailable = true, returnSerial = 1)) }
        rule.waitForIdle()
        val chip = bounds("return_place")
        val text = bounds("read_along_text")
        assertTrue("return=$chip text=$text", chip.top >= text.top && chip.bottom <= text.bottom)
        for (tag in listOf("player_seek", "time_elapsed", "time_left", "transport")) {
            val control = bounds(tag)
            assertTrue("return=$chip overlaps $tag=$control", chip.bottom <= control.top)
        }
    }

    @Test @Config(qualifiers = "w320dp-h560dp-xxhdpi")
    fun returnStaysInTextOnSmallScreens() = assertReturnFloatsAboveAllPlaybackControls(1f)

    @Test @Config(qualifiers = "w360dp-h780dp-xxhdpi")
    fun returnStaysInTextWithLargeFonts() = assertReturnFloatsAboveAllPlaybackControls(1.6f)

    @Test @Config(qualifiers = "w720dp-h480dp-xxhdpi")
    fun returnStaysInTextInLandscape() = assertReturnFloatsAboveAllPlaybackControls(1.3f)

    @Test fun returnChipAppearsAfterSeekAndNeverMovesTransport() {
        show()
        val before = bounds("transport")
        rule.onNodeWithTag("return_place").assertDoesNotExist()
        rule.runOnUiThread { model.skip(15) }
        rule.waitForIdle()
        rule.onNodeWithTag("return_place").assertIsDisplayed()
        val chip = bounds("return_place")
        val title = bounds("player_chapter")
        assertTrue("return=$chip overlaps chapter=$title", chip.bottom <= title.top || chip.top >= title.bottom)
        shot("return_chip_light")
        assertBounds(before, bounds("transport"), 0.1f)
        rule.onNodeWithTag("return_place").performClick()
        assertTrue("return" in model.actions)
        rule.onNodeWithTag("return_place").assertDoesNotExist()
        assertBounds(before, bounds("transport"), 0.1f)
    }

    /** Chủ sách 22-11 ("thẻ về chỗ vừa nghe bị cái gì này"): chữ dính mép trên của thẻ. Chữ phải nằm giữa thẻ theo cả hai chiều. */
    private fun assertLabelCentred(tag: String, label: String) {
        val chip = bounds(tag)
        val text = rule.onNode(hasText(label) and hasAnyAncestor(hasTestTag(tag)), useUnmergedTree = true).getUnclippedBoundsInRoot()
        assertEquals("label centred vertically in $tag: chip=$chip text=$text", (chip.top + chip.bottom).value / 2, (text.top + text.bottom).value / 2, 1f)
        assertEquals("label centred horizontally in $tag: chip=$chip text=$text", (chip.left + chip.right).value / 2, (text.left + text.right).value / 2, 1f)
    }

    /** Nền thẻ đục (chủ sách 22-11: chữ truyện lộ qua thẻ): điểm ảnh trong thẻ, ngoài chữ, đúng bằng màu nền đục - không pha thứ nằm dưới. */
    // Reads the frame `shot(name)` just recorded (build/design_lint, written in every mode): captureToImage waits for a redraw that the
    // read-along pane's running clock never lets settle.
    private fun assertChipOpaque(tag: String, dark: Boolean, shotName: String) {
        val colors = if (dark) vn.abook.player.ui.theme.DarkColors else vn.abook.player.ui.theme.LightColors
        val fill = vn.abook.player.ui.components.floatingFill(colors)
        assertEquals(1f, fill.alpha, 0f)
        val bitmap = android.graphics.BitmapFactory.decodeFile("build/design_lint/np_$shotName.png")
        assertNotNull("frame of $shotName", bitmap)
        val root = rule.onRoot().getUnclippedBoundsInRoot()
        val scale = bitmap.width / root.width.value
        val chip = bounds(tag)
        val y = (((chip.top + chip.bottom).value / 2 - root.top.value) * scale).toInt()
        for (xDp in listOf(chip.left.value + 6f, chip.right.value - 6f)) {
            val x = ((xDp - root.left.value) * scale).toInt()
            val px = androidx.compose.ui.graphics.Color(bitmap.getPixel(x, y))
            for ((name, a, b) in listOf(Triple("r", px.red, fill.red), Triple("g", px.green, fill.green), Triple("b", px.blue, fill.blue))) {
                assertEquals("$tag $name at ($x,$y): $px vs fill $fill", b, a, 2f / 255f)
            }
        }
    }

    private fun returnOnListen(dark: Boolean) {
        show(dark = dark, fontScale = 1.3f)
        val transport = bounds("transport")
        rule.runOnUiThread { model.skip(15) }
        rule.waitForIdle()
        rule.onNodeWithTag("return_place").assertIsDisplayed()
        val chip = bounds("return_place")
        // Not over the cover, the titles or any control (the cover yields room above the titles).
        for (tag in listOf("player_cover", "player_chapter", "player_seek", "transport")) {
            val other = bounds(tag)
            assertTrue("return=$chip overlaps $tag=$other", chip.bottom <= other.top || chip.top >= other.bottom)
        }
        assertLabelCentred("return_place", "Về chỗ vừa nghe")
        assertBounds(transport, bounds("transport"), 0.1f)
        val name = if (dark) "return_chip_listen_font130_dark" else "return_chip_listen_font130_light"
        shot(name)
        assertChipOpaque("return_place", dark, name)
    }

    @Test fun returnChipOnListenLight() = returnOnListen(dark = false)

    @Test fun returnChipOnListenDark() = returnOnListen(dark = true)

    private fun returnOnReading(dark: Boolean) {
        show(dark = dark, reading = true, fontScale = 1.3f)
        rule.runOnUiThread { model.update(model.state.value.copy(returnAvailable = true, returnSerial = 1)) }
        rule.waitForIdle()
        rule.onNodeWithTag("return_place").assertIsDisplayed()
        assertLabelCentred("return_place", "Về chỗ vừa nghe")
        val name = if (dark) "return_chip_read_font130_dark" else "return_chip_read_font130_light"
        shot(name)
        assertChipOpaque("return_place", dark, name)
    }

    @Test fun returnChipOnReadingLight() = returnOnReading(dark = false)

    @Test fun returnChipOnReadingDark() = returnOnReading(dark = true)

    /** Cửa sổ thấp: thẻ ở trong dòng chảy cuối cột, không đè thanh đầu, tên hay điều khiển, và hàng nút phát không dời. */
    @Test @Config(qualifiers = "w600dp-h400dp-xxhdpi")
    fun returnChipInShortWindowCoversNothing() {
        show()
        val transport = bounds("transport")
        rule.runOnUiThread { model.skip(15) }
        rule.waitForIdle()
        rule.onNodeWithTag("return_place").assertExists()
        val chip = bounds("return_place")
        for (tag in listOf("collapse_player", "player_more", "player_seek", "transport", "player_speed", "player_chapters")) {
            val other = bounds(tag)
            val apart = chip.bottom <= other.top || chip.top >= other.bottom || chip.right <= other.left || chip.left >= other.right
            assertTrue("return=$chip overlaps $tag=$other", apart)
        }
        assertBounds(transport, bounds("transport"), 0.1f)
        assertLabelCentred("return_place", "Về chỗ vừa nghe")
    }

    @Test fun readingModeKeepsTransportAtExactlyTheSameCoordinates() {
        show()
        val before = bounds("transport")
        rule.onNodeWithTag("mode_read").performClick()
        rule.onNodeWithTag("read_along_text").assertIsDisplayed()
        assertBounds(before, bounds("transport"), 0.1f)
        rule.onNodeWithTag("mode_listen").performClick()
        rule.onNodeWithTag("read_along_text").assertDoesNotExist()
        assertBounds(before, bounds("transport"), 0.1f)
    }
    @Test fun sheetNeverMovesOrShrinksTheScreenAndBackClosesOnlyTheSheet() {
        show()
        val before = bounds("transport")
        rule.onNodeWithTag("player_speed").performClick()
        assertBounds(before, bounds("transport"), 0.1f)
        rule.onNodeWithTag("player_sheet_speed").assertIsDisplayed()
        rule.activityRule.scenario.onActivity { it.onBackPressedDispatcher.onBackPressed() }
        rule.onNodeWithTag("player_sheet_speed").assertDoesNotExist()
        rule.onNodeWithTag("now_playing").assertIsDisplayed()
        assertBounds(before, bounds("transport"), 0.1f)
    }

    @Test fun everyPlayerSheetKeepsUnderlayFixedOnEveryFrameInBothModes() {
        show()
        rule.mainClock.autoAdvance = false
        for (reading in listOf(false, true)) {
            rule.runOnUiThread { window.reading = reading }
            rule.mainClock.advanceTimeBy(400)
            val tags = listOf("transport", "player_seek", "player_speed", "player_more", "player_cover")
            val before = tags.associateWith(::bounds)
            for (sheet in listOf(PlayerSheet.More, PlayerSheet.Speed, PlayerSheet.Sleep, PlayerSheet.Chapters)) {
                rule.runOnUiThread { window.openSheet(sheet) }
                repeat(24) {
                    rule.mainClock.advanceTimeByFrame()
                    for (tag in tags) assertBounds(before.getValue(tag), bounds(tag), 0.1f)
                }
                rule.runOnUiThread { window.closeSheet() }
                repeat(16) {
                    rule.mainClock.advanceTimeByFrame()
                    for (tag in tags) assertBounds(before.getValue(tag), bounds(tag), 0.1f)
                }
            }
        }
        rule.mainClock.autoAdvance = true
    }
    @Test fun sharedContainerStartsAtMiniBoundsAndReturnsThere() {
        show(expanded = false)
        val mini = bounds("mini_player")
        rule.mainClock.autoAdvance = false
        rule.onNodeWithTag("mini_open").performClick()
        // One build frame (the window is composed and laid out hidden), then the motion starts at the bar.
        repeat(2) { rule.mainClock.advanceTimeByFrame() }
        val start = bounds("now_playing")
        shot("opening_start")
        assertBounds(mini, start, 4f)
        rule.mainClock.advanceTimeBy(1000)
        val full = bounds("now_playing")
        // Thanh phát thật rộng đúng bề ngang màn (như thanh tab): chỉ chiều cao lớn lên; cửa sổ đầy là cả màn hình.
        assertTrue("mini=$mini start=$start full=$full", full.width >= mini.width && full.height > mini.height)
        rule.runOnUiThread { scope.launch { window.dragClose(0.5f) } }
        rule.mainClock.advanceTimeByFrame()
        val half = bounds("now_playing")
        assertTrue(half.height > mini.height && half.height < full.height)
        rule.runOnUiThread { scope.launch { window.settleClose(commit = false) } }
        rule.mainClock.advanceTimeBy(1000)
        assertBounds(full, bounds("now_playing"), 1f)
        rule.onNodeWithTag("collapse_player").performClick()
        rule.mainClock.advanceTimeBy(1000)
        assertBounds(mini, bounds("mini_player"), 1f)
        rule.mainClock.autoAdvance = true
    }

    @Test fun cancelledPredictiveBackRestoresTheFullPlayerInBothModes() {
        show()
        rule.mainClock.autoAdvance = false
        try {
            for (reading in listOf(false, true)) {
                rule.runOnUiThread { window.reading = reading }
                rule.mainClock.advanceTimeBy(1000)
                val full = bounds("now_playing")
                rule.runOnUiThread {
                    rule.activity.onBackPressedDispatcher.dispatchOnBackStarted(BackEventCompat(0f, 100f, 0f, BackEventCompat.EDGE_LEFT))
                }
                repeat(2) { rule.mainClock.advanceTimeByFrame() }
                rule.runOnUiThread {
                    rule.activity.onBackPressedDispatcher.dispatchOnBackProgressed(BackEventCompat(100f, 100f, .5f, BackEventCompat.EDGE_LEFT))
                }
                repeat(2) { rule.mainClock.advanceTimeByFrame() }
                rule.runOnIdle { assertEquals(.5f, window.progress.value, .05f) }
                rule.runOnUiThread { rule.activity.onBackPressedDispatcher.dispatchOnBackCancelled() }
                rule.mainClock.advanceTimeBy(1000)
                rule.runOnIdle {
                    assertTrue(window.shown)
                    assertEquals("cancelled Back must settle after the gesture job is cancelled", 1f, window.progress.value, .001f)
                }
                assertBounds(full, bounds("now_playing"), 1f)
            }
        } finally {
            rule.mainClock.autoAdvance = true
        }
    }
    /** A real image file as the book's cover (a two-colour picture, so a placeholder and the artwork differ in pixels as well as in text). */
    private fun artCover(): vn.abook.player.ui.data.CoverRef {
        val file = java.io.File.createTempFile("np_cover", ".png").apply { deleteOnExit() }
        val bitmap = android.graphics.Bitmap.createBitmap(120, 180, android.graphics.Bitmap.Config.ARGB_8888)
        android.graphics.Canvas(bitmap).apply {
            drawColor(android.graphics.Color.rgb(200, 40, 40))
            drawRect(0f, 90f, 120f, 180f, android.graphics.Paint().apply { color = android.graphics.Color.rgb(30, 60, 200) })
        }
        file.outputStream().use { bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it) }
        return vn.abook.player.ui.data.CoverRef(file.path, 1)
    }

    @Test fun miniBarKeepsItsArtworkThroughOpenAndCloseAndNeverFallsBackToInitials() {
        val ref = artCover()
        show(expanded = false, base = FakeNowPlayingModel.demoState().copy(cover = ref))
        val initials = vn.abook.player.ui.data.CoverArt.label(FakeNowPlayingModel.demoState().bookTitle, null)
        val px = with(rule.density) { 36.dp.roundToPx() }
        // The art is decoded off the main thread: wait for it, then the bar must show it (no initials text) before anything opens.
        rule.waitUntil(5_000) { miniCovers.peek(miniCovers.key(ref.path, ref.stamp, px, px * 3 / 2)) != null }
        rule.waitForIdle()
        rule.onAllNodesWithText(initials, useUnmergedTree = true).assertCountEquals(0)
        rule.mainClock.autoAdvance = false
        rule.onNodeWithTag("mini_open").performClick()
        rule.mainClock.advanceTimeBy(1000)
        rule.onAllNodesWithText(initials, useUnmergedTree = true).assertCountEquals(0)
        rule.onNodeWithTag("collapse_player").performClick()
        // Every frame of the way back, down to the last, the bar's cover is the artwork.
        repeat(30) {
            rule.mainClock.advanceTimeByFrame()
            rule.onAllNodesWithText(initials, useUnmergedTree = true).assertCountEquals(0)
        }
        rule.mainClock.advanceTimeBy(1000)
        rule.onNodeWithTag("now_playing").assertDoesNotExist()
        // The bar kept its decoded artwork the whole time (it is still the cached image, not re-decoded or dropped).
        assertNotNull(miniCovers.peek(miniCovers.key(ref.path, ref.stamp, px, px * 3 / 2)))
        rule.onAllNodesWithText(initials, useUnmergedTree = true).assertCountEquals(0)
        rule.mainClock.autoAdvance = true
    }

    /** Quiet time after which the layer composes the window ahead of its first opening (the test clock runs the delay). */
    private fun letTheLayerPark() {
        rule.mainClock.advanceTimeBy(PARK_AFTER_MS + 500)
        rule.waitForIdle()
    }

    @Test fun aParkedWindowIsInTheTreeButNeitherOnTheScreenNorInTheSemantics() {
        show(expanded = false)
        assertFalse(window.composed)
        letTheLayerPark()
        assertTrue(window.composed)
        assertFalse(window.shown)
        // Not in the accessibility / test tree, so a screen reader and every "closed" assertion see nothing of it.
        rule.onNodeWithTag("now_playing").assertDoesNotExist()
        rule.onNodeWithTag("now_playing", useUnmergedTree = true).assertExists()
    }

    @Test fun aParkedWindowTakesNoTouchAndOpensWithoutBeingBuiltAgain() {
        show(expanded = false)
        letTheLayerPark()
        val overlay = window.flight.overlay
        assertNotNull(overlay)
        // The window's own buttons are laid out over the bar; a tap on the bar must still reach the bar.
        rule.onNodeWithTag("mini_open").performClick()
        rule.mainClock.advanceTimeBy(1500)
        rule.waitForIdle()
        assertTrue(window.shown)
        rule.onNodeWithTag("now_playing").assertIsDisplayed()
        assertSame("the parked composition is the one that opens", overlay, window.flight.overlay)
        assertBounds(bounds("now_playing"), bounds("now_playing_bounds"))
    }

    @Test fun aClosedWindowStaysParkedForTheNextOpening() {
        show()
        val overlay = window.flight.overlay
        rule.onNodeWithTag("collapse_player").performClick()
        rule.mainClock.advanceTimeBy(1500)
        rule.waitForIdle()
        assertFalse(window.shown)
        assertTrue(window.composed)
        rule.onNodeWithTag("now_playing").assertDoesNotExist()
        rule.onNodeWithTag("mini_open").performClick()
        rule.mainClock.advanceTimeBy(1500)
        rule.waitForIdle()
        rule.onNodeWithTag("now_playing").assertIsDisplayed()
        assertSame(overlay, window.flight.overlay)
    }

    @Test fun noBookNoParkedWindow() {
        show(expanded = false, base = FakeNowPlayingModel.demoState().copy(bookId = ""))
        letTheLayerPark()
        assertFalse(window.composed)
    }

    @Test fun aParkedReadingWindowReadsNothingUntilItIsOpen() {
        show(expanded = false, reading = true)
        letTheLayerPark()
        assertTrue(window.composed)
        assertFalse("loadText" in model.actions)
        rule.runOnUiThread { window.open() }
        rule.mainClock.advanceTimeBy(1500)
        rule.waitForIdle()
        assertTrue("loadText" in model.actions)
        rule.onNodeWithTag("collapse_player").performClick()
        rule.mainClock.advanceTimeBy(1500)
        rule.waitForIdle()
        rule.onNodeWithTag("read_along_text", useUnmergedTree = true).assertDoesNotExist()
    }

    @Test fun windowIsTransparentOverTheBarAtBothEndsOfTheMotion() {
        // At progress 0 (the start of an opening, the landing of a closing) the real bar shows, untouched; the window is fully there from a few percent on.
        assertEquals(0f, windowAlpha(0f), 0f)
        assertEquals(1f, windowAlpha(1f), 0f)
        assertTrue(windowAlpha(0.02f) in 0f..1f && windowAlpha(0.02f) > 0f)
        assertEquals(1f, windowAlpha(0.2f), 0f)
    }

    @Test fun controlsUseRealModelActionsAndValuesApplyAtOnce() {
        show()
        rule.onNodeWithContentDescription("Tới 15\u00a0giây").performClick()
        assertTrue(model.actions.contains("skip:15"))
        rule.onNodeWithTag("player_speed").performClick()
        rule.onNodeWithTag("speed_picker_chip_1,5").performClick()
        assertEquals(1.5, model.state.value.rate, 0.0)
        // Áp ngay, tấm đứng yên để chỉnh tiếp: một bước + là 1,55×.
        rule.onNodeWithTag("speed_picker_up").performClick()
        assertEquals(1.55, model.state.value.rate, 1e-9)
        rule.onNodeWithTag("player_sheet_speed").assertIsDisplayed()
        rule.runOnIdle { window.closeSheet() }
        rule.waitForIdle()
        rule.onNodeWithTag("player_sleep").performClick()
        rule.onNodeWithTag("sleep_picker_chip_15").performClick()
        assertEquals(SleepKind.Minutes, model.state.value.sleep.kind)
        assertEquals(15, model.state.value.sleep.minutes)
        rule.runOnIdle { window.closeSheet() }
        rule.waitForIdle()
        rule.onNodeWithTag("player_chapters").performClick()
        rule.onNodeWithText("Chương 2 · Trên con đường").performClick()
        assertEquals(2, model.state.value.chapterId)
    }
    @Test fun positionTicksDoNotRecomposeTheHost() {
        show(reading = true)
        val before = Recomposer.runningRecomposers.value.sumOf { it.changeCount }
        rule.runOnIdle { repeat(60) { model.setPosition(12_000 + it * 16L) } }
        rule.waitForIdle()
        assertEquals(before, Recomposer.runningRecomposers.value.sumOf { it.changeCount })
    }
    @Test fun swipeDownClosesThroughTheSharedContainer() {
        show()
        rule.onNodeWithTag("now_playing").performTouchInput {
            swipe(Offset(width * 0.5f, height * 0.2f), Offset(width * 0.5f, height * 0.8f), 400)
        }
        rule.onNodeWithTag("mini_player").assertIsDisplayed()
        rule.onNodeWithTag("now_playing").assertDoesNotExist()
    }
    @Test fun scrollingAwayShowsAFollowPillInsideTheTextAndTappingItFollowsAgain() {
        show(reading = true)
        rule.onNodeWithTag("follow_sentence").assertDoesNotExist()
        // Nút chỉ hiện khi câu đang nghe đã ra khỏi khung (như web): cuộn đi đủ xa.
        repeat(3) {
            rule.onNodeWithTag("reading_scroll").performTouchInput {
                swipe(Offset(width * 0.5f, height * 0.9f), Offset(width * 0.5f, height * 0.1f), 200)
            }
        }
        rule.waitForIdle()
        rule.onNodeWithTag("follow_sentence").assertIsDisplayed()
        val pill = bounds("follow_sentence")
        val text = bounds("read_along_text")
        assertTrue("pill ở trong vùng chữ: $pill / $text", pill.top >= text.top && pill.bottom <= text.bottom)
        assertLabelCentred("follow_sentence", "Tới câu đang nghe")
        shot("reading_follow_light")
        assertChipOpaque("follow_sentence", dark = false, "reading_follow_light")
        rule.onNodeWithTag("follow_sentence").performClick()
        rule.waitForIdle()
        rule.onNodeWithTag("follow_sentence").assertDoesNotExist()
    }

    @Test fun readerHeaderCanBeDraggedDownWithoutTakingTheTextScrollGesture() {
        show(reading = true)
        rule.onNodeWithTag("now_playing").performTouchInput {
            swipe(Offset(width * 0.5f, height * 0.035f), Offset(width * 0.5f, height * 0.6f), 400)
        }
        rule.onNodeWithTag("mini_player").assertIsDisplayed()
    }

    private fun endedState(whole: Boolean = true) = FakeNowPlayingModel.demoState().copy(ended = true, whole = whole)

    @Test fun finishedBookSaysSoOffersRestartOtherBooksAndTheLibrary() {
        show(base = endedState())
        var home = 0
        window.toLibrary = { home++ }
        model.choices = PlayerEnd.Choices(others = listOf(
            PlayerEnd.Pick("b2", "Truyện thứ hai", "Đã nghe 40% cả cuốn · còn 3 giờ"), PlayerEnd.Pick("b3", "Truyện thứ ba", "Chưa nghe · 5 giờ")))
        // Lời đọc model.endChoices() khi `ended` hay danh sách giọng đổi: đổi số giọng để đọc lại.
        model.update(endedState().copy(voices = listOf(PlayerVoice("v", "Giọng"))))
        rule.waitForIdle()
        rule.onNodeWithText(PlayerText.ENDED_BOOK, substring = true).assertIsDisplayed()
        rule.onNodeWithTag("end_restart").assertIsDisplayed().performClick()
        assertTrue(model.actions.contains("restart"))
        rule.onNodeWithText("Nghe cuốn khác").assertIsDisplayed()
        shot("ended_light")
        rule.onNodeWithTag("end_other_b2").assertIsDisplayed().performClick()
        assertTrue(model.actions.contains("listen:b2"))
        rule.onNodeWithTag("end_library").assertIsDisplayed().performClick()
        assertEquals(1, home)
    }

    @Test fun finishedPartOffersTheNextVolumeInsteadOfRestart() {
        show(base = endedState())
        model.choices = PlayerEnd.Choices(next = PlayerEnd.Pick("t2", "Bộ truyện · Tập 2", "Chưa nghe · 6 giờ"))
        model.update(endedState().copy(bookTitle = "Bộ truyện · Tập 1", voices = listOf(PlayerVoice("v", "Giọng"))))
        rule.waitForIdle()
        rule.onNodeWithText(PlayerText.ENDED_PART).assertIsDisplayed()
        rule.onNodeWithTag("end_next").assertIsDisplayed()
        rule.onNodeWithText("Nghe tiếp Tập 2").assertIsDisplayed().performClick()
        assertTrue(model.actions.contains("listen:t2"))
        rule.onNodeWithTag("end_restart").assertDoesNotExist()
    }

    @Test fun caughtUpBookNamesWhatIsLeftAndReplacesTheBookTitleInTheSubtitle() {
        caughtUp(false)
    }
    @Test fun caughtUpBookDarkNamesWhatIsLeftAndReplacesTheBookTitleInTheSubtitle() = caughtUp(true)
    private fun caughtUp(dark: Boolean) {
        show(dark = dark, base = endedState(whole = false))
        rule.onNodeWithTag("end_caught_up").assertIsDisplayed()
        rule.onNodeWithText("${PlayerText.CAUGHT_UP_HEAD}. ${PlayerText.CAUGHT_UP_DETAIL}").assertIsDisplayed()
        rule.onAllNodesWithText(PlayerText.CAUGHT_UP_HEAD, substring = true, useUnmergedTree = true).assertCountEquals(2)
        shot(if (dark) "caught_up_dark" else "caught_up_light")
    }

    private fun oneChapter() = FakeNowPlayingModel.demoState().let { it.copy(chapters = it.chapters.take(1)) }

    @Test fun lastChapterButtonSaysSo() {
        show(base = oneChapter())
        rule.onNodeWithContentDescription("Đây là chương cuối").assertIsDisplayed()
    }

    @Test fun nextChapterWithoutAudioSaysWhy() {
        show(base = oneChapter().copy(moreChapters = true))
        rule.onNodeWithContentDescription("Chương sau chưa có audio").assertIsDisplayed()
    }

    @Test fun nextChapterIsPlainWhenThereIsOne() {
        show()
        rule.onNodeWithContentDescription("Chương sau").assertIsDisplayed()
    }

    @Test fun playButtonSaysWhatItWaitsFor() {
        show(base = FakeNowPlayingModel.demoState().copy(buffering = true, speaking = false), playing = true)
        rule.onNodeWithContentDescription("Đang đệm").assertIsDisplayed()
    }

    @Test fun aNoteShowsItsActionAndTappingRunsIt() {
        note(false)
    }
    @Test fun aDarkNoteShowsItsActionAndTappingRunsIt() = note(true)
    private fun note(dark: Boolean) {
        show(dark = dark)
        model.say(PlayerNote("Máy khác đã nghe tới Chương 5 · 12:04", PlayerText.ELSEWHERE_ACTION, serial = 1, lifeMs = 20_000))
        rule.waitForIdle()
        rule.onNodeWithText("Máy khác đã nghe tới Chương 5 · 12:04").assertIsDisplayed()
        shot(if (dark) "note_dark" else "note_light")
        rule.onNodeWithTag("player_note_action").performClick()
        assertTrue(model.actions.contains("note"))
        rule.waitForIdle()
        rule.onNodeWithTag("player_note").assertDoesNotExist()
    }

    @Test fun moreSheetStartsWithTheWholeBookProgressLine() {
        show(sheet = PlayerSheet.More, base = FakeNowPlayingModel.demoState().copy(chapters = List(4) { vn.abook.player.ui.data.PlayerChapter(it + 1, "C${it + 1}", 600_000) }, chapterId = 1))
        rule.onNodeWithTag("book_progress").assertIsDisplayed()
        shot("more_progress_light")
    }

    @Test fun lookSheetChangesAndRemembersTheTextSizeAndLineSpacing() {
        show(sheet = PlayerSheet.Look)
        var saved: ReadLook? = null
        window.onLook = { saved = it }
        rule.onNodeWithTag("read_size_chip_24").assertIsDisplayed().performClick()
        assertEquals(24, window.look.size)
        rule.onNodeWithTag("read_leading_chip_1,9").assertIsDisplayed().performClick()
        assertEquals(1.9, window.look.leading, 0.0)
        assertEquals(ReadLook(24, 1.9), saved)
        shot("look_light")
    }

    @Test fun lookSheetLabelsTheLineSpacingRowWithRoomAboveAndItsOwnRowRightBelow() {
        show(sheet = PlayerSheet.Look, dark = true)
        val sizes = rule.onNodeWithTag("read_size").getUnclippedBoundsInRoot()
        val label = rule.onNodeWithText("Giãn dòng").getUnclippedBoundsInRoot()
        val spacing = rule.onNodeWithTag("read_leading_ruler").getUnclippedBoundsInRoot()
        val above = label.top - sizes.bottom
        val below = spacing.top - label.bottom
        assertTrue("chỗ trên nhãn ($above) phải >= 12 dp", above >= 12.dp)
        assertTrue("nhãn gần thước nó gọi tên ($below) hơn hàng trên ($above)", below < above)
        shot("look_dark")
    }

    @Test fun anyFreeSizeIsTwoTouchesAway() {
        show(sheet = PlayerSheet.Look)
        // Mở tấm (đã mở) + chạm số + gõ: cỡ 23 không có chip nào.
        rule.onNodeWithTag("read_size_value").performClick()
        rule.onNodeWithTag("read_size_value_input").performTextReplacement("23")
        rule.onNodeWithTag("read_size_value_input").performImeAction()
        rule.waitForIdle()
        assertEquals(23, window.look.size)
        // Gõ quá biên: kẹp về 40 và báo nhẹ khoảng.
        rule.onNodeWithTag("read_size_value").performClick()
        rule.onNodeWithTag("read_size_value_input").performTextReplacement("99")
        rule.onNodeWithTag("read_size_value_input").performImeAction()
        rule.waitForIdle()
        assertEquals(40, window.look.size)
        rule.onNodeWithTag("read_size_clamped").assertIsDisplayed()
    }

    @Test fun moreSheetOffersTheTextLookOnlyWhereThereIsTextToRead() {
        show(sheet = PlayerSheet.More)
        rule.onNodeWithContentDescription("Chữ và giãn dòng").assertIsDisplayed()
    }

    private val readingList get() = hasScrollAction() and hasAnyAncestor(hasTestTag("read_along_text"))

    @Test fun readingShowsTheHintAndTouchingATextListensFromThere() {
        show(reading = true, base = FakeNowPlayingModel.demoState().copy(voices = listOf(PlayerVoice("v", "Giọng"))))
        rule.onNode(readingList).performScrollToNode(hasTestTag("read_hint"))
        rule.onNodeWithTag("read_hint").assertIsDisplayed()
        rule.onNodeWithText(ReadHint.TAP).assertIsDisplayed()
        rule.onNodeWithTag("paragraph_0").performClick()
        assertTrue("nghe từ chữ vừa chạm: ${model.actions}", model.actions.any { it.startsWith("seek:") })
        assertTrue(window.look.tapped)
        rule.waitForIdle()
        rule.onNodeWithTag("read_hint").assertDoesNotExist()
    }

    @Test fun theEndOfTheTextOffersTheNextChapter() {
        show(reading = true)
        rule.onNode(readingList).performScrollToNode(hasTestTag("read_next_chapter"))
        rule.onNodeWithTag("read_next_chapter").assertIsDisplayed().performClick()
        assertTrue(model.actions.any { it.startsWith("jump:2") })
    }

    private fun prepareScene(): NowPlayingState = FakeNowPlayingModel.demoState().copy(
        chapterId = 1, voiceId = "vieneu:a", voices = listOf(PlayerVoice("vieneu:a", "Giọng A")),
        chapters = listOf(PlayerChapter(1, "Chương 1", 600_000), PlayerChapter(2, "Chương 2", 0, "t/2.txt"), PlayerChapter(3, "Chương 3", 0, "t/3.txt")),
    )

    @Test fun voiceSheetOffersToPrepareTheNextChaptersAndStopsWhenAsked() {
        val source = FakePrepareSource(plan = PreparePlan(2, 2, 1800, 1500))
        val prepare = PrepareState(source, CoroutineScope(Dispatchers.Unconfined))
        show(sheet = PlayerSheet.Voice, base = prepareScene(), prepare = prepare)
        rule.onNodeWithText(PrepareText.INTRO).assertIsDisplayed()
        rule.onNodeWithText("30\u00a0phút nghe · máy cần khoảng 25\u00a0phút.").assertIsDisplayed()
        rule.onNodeWithText("Làm trước 2 chương").assertIsDisplayed()
        rule.onNodeWithText("Chỉ khi đang sạc").assertIsDisplayed()
        shot("prepare_light")
        rule.onNodeWithText("Làm trước 2 chương").performClick()
        rule.waitForIdle()
        assertEquals(listOf("start vieneu:a [2, 3] 2 chương tới charging=true"), source.calls.filter { it.startsWith("start") })
        rule.onNodeWithText("Dừng làm trước").assertIsDisplayed().performClick()
        rule.waitForIdle()
        assertTrue(source.calls.contains("cancel"))
    }

    @Test fun voiceSheetShowsWhyPreparingWaitsAndWhyItFailed() {
        val source = FakePrepareSource(status = PrepareStatus("running", "vieneu:a", "2 chương tới", bookId = FakeNowPlayingModel.demoState().bookId,
            chapters = listOf(PreparedChapter(2, "Chương 2", 10, 4, false), PreparedChapter(3, "Chương 3", 10, 0, false)), waitingFor = "charging"))
        val prepare = PrepareState(source, CoroutineScope(Dispatchers.Unconfined))
        show(sheet = PlayerSheet.Voice, base = prepareScene(), prepare = prepare)
        rule.onNodeWithText("Đã sẵn sàng 0/2 chương · chờ cắm sạc").assertIsDisplayed()
        shot("prepare_waiting_light")
    }

    @Test fun deviceVoicesHaveNothingToPrepare() {
        val prepare = PrepareState(FakePrepareSource(), CoroutineScope(Dispatchers.Unconfined))
        show(sheet = PlayerSheet.Voice, base = prepareScene().copy(voiceId = "device:x"), prepare = prepare)
        rule.onNodeWithTag("prepare_block").assertDoesNotExist()
    }

    @Test fun lastChapterOffersNothingToPrepare() {
        val prepare = PrepareState(FakePrepareSource(), CoroutineScope(Dispatchers.Unconfined))
        show(sheet = PlayerSheet.Voice, base = prepareScene().copy(chapterId = 3), prepare = prepare)
        rule.onNodeWithTag("prepare_block").assertDoesNotExist()
    }

    // Soát 0.4.173: chữ 130 % làm "Đọc theo" xuống hai dòng, tràn khỏi viên chọn chế độ. Mỗi nhãn một dòng, trọn trong ô của nó, ở 360 và 320 dp.
    private fun assertModeLabelsFitOneLine() {
        val pill = bounds("player_mode")
        for ((tag, label) in listOf("mode_listen" to vn.abook.player.S.s_nghe_a43aafef, "mode_read" to vn.abook.player.S.s_doc_theo_df342819)) {
            val layouts = mutableListOf<androidx.compose.ui.text.TextLayoutResult>()
            val text = rule.onNode(hasText(label) and hasAnyAncestor(hasTestTag(tag)), useUnmergedTree = true)
            text.fetchSemanticsNode().config[androidx.compose.ui.semantics.SemanticsActions.GetTextLayoutResult].action!!(layouts)
            assertEquals("$label: một dòng", 1, layouts.single().lineCount)
            assertFalse("$label: không tràn", layouts.single().hasVisualOverflow)
            val box = text.getUnclippedBoundsInRoot()
            assertTrue("$label trọn trong viên: $box / $pill", box.left >= pill.left - 0.5.dp && box.right <= pill.right + 0.5.dp
                && box.top >= pill.top - 0.5.dp && box.bottom <= pill.bottom + 0.5.dp)
        }
    }

    @Test fun modeSwitchLabelsFitOneLineAtLargeText() { show(fontScale = 1.3f); rule.waitForIdle(); assertModeLabelsFitOneLine() }

    @Test @Config(qualifiers = "w320dp-h780dp-xxhdpi")
    fun modeSwitchLabelsFitOneLineAtLargeTextOnNarrowPhone() { show(fontScale = 1.3f); rule.waitForIdle(); assertModeLabelsFitOneLine() }

    @Test fun modeSwitchLabelsFitOneLineAtDefaultText() { show(); rule.waitForIdle(); assertModeLabelsFitOneLine() }

    // ---- khổ cửa sổ (DESIGN.md §5.5): hai cột từ large khi sách có chữ để đọc theo ----

    @Test
    @Config(qualifiers = "w900dp-h780dp-xxhdpi")
    fun expandedButBelowLargeStaysOneColumn() {
        show()
        rule.onNodeWithTag("read_along_text").assertDoesNotExist()
        assertTrue("cột phải chưa mở", rule.onNodeWithTag("player_read_side").getUnclippedBoundsInRoot().width.value.let { it.isNaN() || it < 0.5f })
        rule.onNodeWithTag("player_mode").assertIsDisplayed()
        assertEquals("điều khiển chiếm cả bề ngang trừ hai lề 20", 860f, bounds("transport").width.value, 0.5f)
    }

    @Test
    @Config(qualifiers = "w1300dp-h780dp-xxhdpi")
    fun largeWidthPutsTheControlsBesideTheReadFace() {
        show()
        rule.onNode(inWindow(hasTestTag("cover_title")), useUnmergedTree = true)
            .assertTextEquals(FakeNowPlayingModel.demoState().bookTitle)
        val transport = bounds("transport")
        val side = bounds("player_read_side")
        val text = bounds("read_along_text")
        assertEquals("cột trái giữ chiều rộng cố định", 440f, transport.width.value, 0.5f)
        assertTrue("mặt đọc theo bên phải điều khiển: $transport / $text", text.left >= transport.right + 32.dp - 0.5.dp)
        assertEquals("chữ đọc tối đa 640", 640f, text.width.value, 0.5f)
        assertTrue("cột phải trọn trong khung: $side", side.right.value <= 1300f - 20f + 0.5f)
        // Cả hai cùng thấy nên không còn công tắc Nghe / Đọc theo và bìa không đổi chế độ.
        rule.onNodeWithTag("player_mode").assertDoesNotExist()
        rule.onNodeWithTag("player_cover").assertIsDisplayed()
        shot("large_light")
    }

    @Test
    @Config(qualifiers = "w1300dp-h780dp-xxhdpi")
    fun largeWidthWithoutTextKeepsOneColumn() {
        show(base = FakeNowPlayingModel.demoState().copy(readAlongAvailable = false))
        assertTrue("không có chữ thì không mở cột phải", rule.onNodeWithTag("player_read_side").getUnclippedBoundsInRoot().width.value.let { it.isNaN() || it < 0.5f })
        rule.onNodeWithTag("read_along_text").assertDoesNotExist()
    }

    @Test
    @Config(qualifiers = "w1300dp-h780dp-xxhdpi")
    fun largeWidthDarkWithLongTitles() {
        show(dark = true, longTitles = true, playing = true)
        rule.onNode(inWindow(hasTestTag("cover_title")), useUnmergedTree = true).assertTextEquals(LONG_BOOK)
        rule.onNode(inWindow(hasText(LONG_CHAPTER))).assertIsDisplayed()
        shot("large_dark")
    }

    companion object {
        const val LONG_CHAPTER = "Chương mười hai · Người lữ khách trở về qua những con đường mùa thu"
        /** Hai dòng ở cỡ chữ 130 % trên khổ 360 dp - vừa ô tên chương cao sẵn hai dòng. */
        const val TWO_LINE_CHAPTER = "Chương mười hai · Người lữ khách trở về"
        const val LONG_BOOK = "Những ngày gió hát bên kia ngọn đồi và câu chuyện chưa kể"
    }
}
