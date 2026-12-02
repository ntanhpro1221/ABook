package vn.abook.player.ui

import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.grid.LazyGridState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.Composer
import androidx.compose.runtime.InternalComposeTracingApi
import vn.abook.player.CompositionCounts
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.longClick
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTouchInput
import vn.abook.player.ui.snapshot.captureRoboImage
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.RoborazziTaskType
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import vn.abook.player.ui.components.SheetHost
import vn.abook.player.ui.components.SheetLayer
import vn.abook.player.ui.data.CoverLoader
import vn.abook.player.ui.data.DemoLibrary
import vn.abook.player.ui.data.LibraryFilter
import vn.abook.player.ui.data.LibrarySort
import vn.abook.player.ui.data.LibraryState
import vn.abook.player.ui.data.Last
import vn.abook.player.ui.data.ListenBook
import vn.abook.player.ui.data.ListenState
import vn.abook.player.ui.screens.LibraryActions
import vn.abook.player.ui.screens.LibraryScreen
import vn.abook.player.ui.screens.LibraryUiState
import vn.abook.player.ui.theme.Abook
import vn.abook.player.ui.theme.AbookTheme

/** Màn Thư viện trên JVM: ảnh chụp (Roborazzi) sáng / tối cho từng dáng và kịch bản bấm thật qua cây semantics. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "w360dp-h780dp-xxhdpi")
class LibraryScreenTest {
    @get:Rule
    val rule = createAndroidComposeRule<ComponentActivity>()

    private val opened = ArrayList<String>()
    private val played = ArrayList<String>()
    private var addOpened = 0
    private lateinit var ui: LibraryUiState
    private var expectedBackground = 0
    private var expectedAccent = 0
    private val sheets = SheetHost()

    @Test fun gridCellsReserveEqualTitleAndSubtitleHeights() = assertGridTextSlots()

    @Test
    @Config(sdk = [35], qualifiers = "w360dp-h780dp-xxhdpi", fontScale = 1.3f)
    fun gridCellsReserveEqualTextSlotsAtLargeScale() = assertGridTextSlots()

    /** Chủ sách 15-11 ("quyển helo còn không hiện tên"): bìa vẽ (không ảnh) vẫn có tên thấy được dưới bìa, đọc được bởi trình đọc màn hình. */
    @Test fun drawnCoverTileShowsReadableTitleUnderCover() {
        show(listOf(ListenBook("hello", "Hello, Hello and Hello", "Tác giả")))
        val title = rule.onNodeWithTag("tile_title", useUnmergedTree = true)
        title.assertIsDisplayed()
        val name = title.fetchSemanticsNode().boundsInRoot
        // Có mực thật (không alpha 0): trong khung của tên trên ảnh màn hình phải có điểm khác màu nền.
        val file = "build/icon_probe/drawn_cover_title.png"
        rule.onRoot().captureRoboImage(file, roborazziOptions = RoborazziOptions(taskType = RoborazziTaskType.Record))
        val bitmap = android.graphics.BitmapFactory.decodeFile(file)
        val inked = (name.left.toInt() until name.right.toInt()).any { x ->
            (name.top.toInt() until name.bottom.toInt()).any { y -> bitmap.getPixel(x, y) != expectedBackground }
        }
        bitmap.recycle()
        assertTrue("tên dưới bìa vẽ không có mực", inked)
        // Trình đọc màn hình: tên nằm trong cây semantics đã gộp (không bị clearAndSetSemantics).
        rule.onNodeWithText("Hello, Hello and Hello").assertExists()
        val sub = rule.onNodeWithTag("tile_sub", useUnmergedTree = true).fetchSemanticsNode().boundsInRoot
        assertTrue("tên ở trên dòng phụ như ô có ảnh", name.bottom <= sub.top + 0.5f)
    }

    @Test fun authorHasItsOwnEllipsizedLine() {
        show(listOf(ListenBook("paper-lake", "Hồ giấy", "Người Viết Có Một Tên Hiển Thị Rất Dài", textOnly = true, chaptersTotal = 1)))
        rule.onNodeWithTag("tile_author", useUnmergedTree = true).assertIsDisplayed()
        rule.onNodeWithTag("tile_sub", useUnmergedTree = true).assertTextEquals("1 chương")
        rule.onRoot().captureRoboImage("src/test/snapshots/bookmeta_library.png")
    }

    private fun assertGridTextSlots() {
        show(listOf(
            ListenBook("short", "Chí Phèo", "Nam Cao"),
            ListenBook("long", "Dế Mèn phiêu lưu ký với tên sách rất dài", "Một tên tác giả rất dài để phải cắt ở cuối dòng"),
        ))
        val names = rule.onAllNodesWithTag("tile_title", useUnmergedTree = true).fetchSemanticsNodes()
        val subs = rule.onAllNodesWithTag("tile_sub", useUnmergedTree = true).fetchSemanticsNodes()
        assertEquals(2, names.size)
        assertEquals(2, subs.size)
        assertEquals(names[0].boundsInRoot.height, names[1].boundsInRoot.height, 0f)
        assertEquals(subs[0].boundsInRoot.height, subs[1].boundsInRoot.height, 0f)
        assertEquals(names[0].boundsInRoot.bottom, names[1].boundsInRoot.bottom, 0f)
    }
    private val actions = LibraryActions(
        openBook = { opened += it.id },
        playNow = { played += it },
        addBook = { addOpened++ },
    )

    private fun show(books: List<ListenBook>, dark: Boolean = false, sort: LibrarySort = LibrarySort.Recent) {
        rule.setContent {
            AbookTheme(dark) {
                expectedBackground = Abook.colors.bg.toArgb()
                expectedAccent = Abook.colors.accent.toArgb()
                val scope = rememberCoroutineScope()
                ui = remember { LibraryUiState(scope, sort) }
                val grid = remember { LazyGridState() }
                Box(Modifier.fillMaxSize().background(Abook.colors.bg)) {
                    LibraryScreen(LibraryState.Ready(books), ui, grid, CoverLoader(1 shl 20), sheets, actions)
                    SheetLayer(sheets)
                }
            }
        }
    }

    private fun shot(name: String) = rule.onRoot().captureRoboImage("src/test/snapshots/$name.png")

    private val listening = ListenBook(
        "l1", "Dế Mèn phiêu lưu ký", "Tô Hoài", duration = 7200.0, chaptersTotal = 10, chaptersAvailable = 10,
        state = ListenState(last = Last(1, 100.0, 1_760_000_000.0)),
        progress = vn.abook.player.ui.data.Progress.None.copy(heardSeconds = 2400.0, fraction = 0.33f),
        resume = vn.abook.player.ui.data.ResumeSpot(4, "Chương 4: Bài học đầu tiên", 724.0),
    )
    private val fresh = ListenBook("n1", "Chí Phèo", "Nam Cao", duration = 3600.0, chaptersTotal = 5, chaptersAvailable = 5)

    @Test
    fun progressStaysInsideCoverCornersLight() = assertProgressCorners(dark = false)

    @Test
    fun progressStaysInsideCoverCornersDark() = assertProgressCorners(dark = true)

    private fun assertProgressCorners(dark: Boolean) {
        show(listOf(ListenBook(
            "half", "Sách nghe dở", "Tác giả", duration = 7200.0, chaptersTotal = 10, chaptersAvailable = 10,
            progress = listening.progress.copy(fraction = 0.5f),
        )), dark)
        val cover = rule.onNodeWithTag("library_cover", useUnmergedTree = true).fetchSemanticsNode().boundsInRoot
        // Capture the screen so pixels outside the cover retain the library background.
        val file = "build/icon_probe/cover_progress_${if (dark) "dark" else "light"}.png"
        rule.onRoot().captureRoboImage(file, roborazziOptions = RoborazziOptions(taskType = RoborazziTaskType.Record))
        val bitmap = android.graphics.BitmapFactory.decodeFile(file)
        val x = cover.left.toInt()
        val y = cover.bottom.toInt() - 2
        val background = bitmap.getPixel(x - 2, y)
        val accent = bitmap.getPixel((cover.left + cover.width * 0.25f).toInt(), y)
        assertEquals("Library background", expectedBackground, background)
        assertEquals("50% progress must be visible inside the cover", expectedAccent, accent)
        assertEquals("Accent must not escape the bottom-left corner", background, bitmap.getPixel(x + 1, y))
        assertEquals("Track must not escape the bottom-right corner", background, bitmap.getPixel(cover.right.toInt() - 2, y))
        assertTrue("Track must remain visible inside the cover", background != bitmap.getPixel((cover.left + cover.width * 0.75f).toInt(), y))
        bitmap.recycle()
    }

    // ---- thả tim (heart): dấu tim nhỏ đầu dòng phụ của ô, kệ "Yêu thích" ----

    private val loved = ListenBook("f1", "Số đỏ", "Vũ Trọng Phụng", duration = 3600.0, chaptersTotal = 5, chaptersAvailable = 5,
        state = ListenState(favorite = true))

    private fun hearts(books: List<ListenBook>, dark: Boolean, name: String) {
        show(books, dark)
        rule.waitForIdle()
        val heart = rule.onNodeWithTag("tile_favorite", useUnmergedTree = true).assertContentDescriptionEquals("Yêu thích").fetchSemanticsNode().boundsInRoot
        // Dấu tim không đè bìa, không che tên sách (máy dò chồng lấn).
        for (tag in listOf("library_cover", "tile_title")) {
            for (node in rule.onAllNodesWithTag(tag, useUnmergedTree = true).fetchSemanticsNodes()) {
                assertFalse("tim chồng lên $tag", heart.overlaps(node.boundsInRoot))
            }
        }
        shot(name)
    }

    @Test fun heartMarkLight() = hearts(listOf(loved, fresh), dark = false, name = "library_heart_light")
    @Test fun heartMarkDark() = hearts(listOf(loved, fresh), dark = true, name = "library_heart_dark")

    @Test
    @Config(sdk = [35], qualifiers = "w360dp-h780dp-xxhdpi", fontScale = 1.3f)
    fun heartMarkAtLargeFontScale() {
        hearts(listOf(loved, fresh), dark = false, name = "library_heart_font130_light")
        rule.assertNoTextOverflow()
    }

    @Test
    fun favoriteShelfKeepsOnlyHeartedBooks() {
        show(listOf(loved, fresh))
        rule.onNodeWithTag(LibraryFilter.Favorite.tag).performClick()
        rule.waitForIdle()
        assertEquals(LibraryFilter.Favorite, ui.shown)
        assertEquals(1, rule.onAllNodesWithTag("book_cell").fetchSemanticsNodes().size)
        shot("library_filter_favorite_light")
    }

    @Test
    fun emptyFavoriteShelfExplainsHowToFillIt() {
        show(listOf(fresh))
        rule.onNodeWithTag(LibraryFilter.Favorite.tag).performClick()
        rule.waitForIdle()
        rule.onNodeWithText("Chạm hình tim ở trang sách để thêm cuốn vào đây.").assertIsDisplayed()
        shot("library_filter_favorite_empty_light")
    }

    // ---- ảnh chụp ----

    @Test
    fun emptyLight() {
        show(emptyList())
        rule.onNodeWithText("Chưa có sách").assertIsDisplayed()
        // Thư viện trống: lời mời giữa màn là nút chính duy nhất, đầu màn không lặp nút "Thêm sách" (cùng web, soát UX a9).
        rule.onNodeWithTag("library_empty_add").assertIsDisplayed()
        rule.onNodeWithTag("add_book").assertDoesNotExist()
        shot("library_empty_light")
    }

    @Test
    fun emptyDark() {
        show(emptyList(), dark = true)
        shot("library_empty_dark")
    }

    @Test
    fun oneBookWithoutListeningLight() {
        show(listOf(fresh))
        rule.onNodeWithText("1 cuốn").assertIsDisplayed()
        shot("library_one_light")
    }

    @Test
    fun oneBookWithoutListeningDark() {
        show(listOf(fresh), dark = true)
        shot("library_one_dark")
    }

    @Test
    fun oneBookListeningLight() {
        show(listOf(listening))
        rule.onNodeWithText("1 cuốn").assertIsDisplayed()
        rule.onAllNodesWithTag("book_cell").assertCountEquals(1)
        shot("library_listening_light")
    }

    @Test
    fun theLibraryHasNoPlayControlForTheBookBeingHeard() {
        // Cuốn đang nghe chỉ có MỘT nút phát - ở thanh phát nhỏ của khung. Thư viện một mình không có hàng "Đang nghe" và không có nút phát / dừng nào.
        show(listOf(listening, fresh))
        rule.onNodeWithTag("continue_row").assertDoesNotExist()
        rule.onNodeWithTag("continue_play").assertDoesNotExist()
        rule.onAllNodes(hasContentDescription("Phát") or hasContentDescription("Tạm dừng"), useUnmergedTree = true).assertCountEquals(0)
        rule.onNodeWithText("Đang nghe").assertDoesNotExist()
        rule.onAllNodesWithTag("book_cell").assertCountEquals(2)
    }

    @Test
    fun thirtyBooksLight() {
        show(DemoLibrary.books(30))
        rule.onNodeWithTag("library_grid").assertIsDisplayed()
        shot("library_30_light")
    }

    @Test
    fun thirtyBooksDark() {
        show(DemoLibrary.books(30), dark = true)
        shot("library_30_dark")
    }

    // ---- bấm thật ----

    @Test
    fun theHeaderCountsAllBooksAndAddOpensTheSheet() {
        show(DemoLibrary.books(30))
        rule.onNodeWithText("30 cuốn").assertIsDisplayed()
        rule.onNodeWithTag("add_book").performClick()
        assertEquals(1, addOpened)
    }

    @Test
    fun filterSlidesTheGridAndKeepsOnlyThatState() {
        val books = DemoLibrary.books(30)
        show(books)
        val total = rule.onAllNodesWithTag("book_cell").fetchSemanticsNodes().size
        assertTrue(total > 0)
        rule.onNodeWithTag(LibraryFilter.Finished.tag).performClick()
        rule.waitForIdle()
        assertEquals(LibraryFilter.Finished, ui.shown)
        assertEquals(LibraryFilter.Finished.ordinal, ui.pager.settledPage)
        assertEquals(LibraryFilter.Finished.ordinal.toFloat(), ui.position.value, 0f)
        val finished = books.count { it.progress.finished }
        // Mỗi ô đang hiện là một cuốn đã xong (bộ nhiều tập tính một ô).
        assertTrue(finished > 0)
        shot("library_filter_finished_light")
        rule.onNodeWithTag(LibraryFilter.All.tag).performClick()
        rule.waitForIdle()
        assertEquals(LibraryFilter.All, ui.shown)
    }

    @Test
    fun warmAdjacentTabsDoNotRecomposeRetainedBookTilesOrCovers() = assertRetainedArtworkSkips()

    @Test
    @Config(sdk = [35], qualifiers = "w360dp-h440dp-xxhdpi")
    fun compactAdjacentTabsDoNotRecomposeRetainedBookTilesOrCovers() = assertRetainedArtworkSkips()

    @OptIn(InternalComposeTracingApi::class)
    private fun assertRetainedArtworkSkips() {
        val counts = CompositionCounts()
        Composer.setTracer(counts)
        try {
            show(warmListeningBooks())
            rule.waitForIdle()
            val initial = counts.snapshot()
            for (name in listOf("vn.abook.player.ui.screens.BookTile ", "vn.abook.player.ui.components.BookCover ")) {
                assertTrue("The probe must observe initial $name construction: $initial", initial.any { it.key.startsWith(name) && it.value > 0 })
            }
            counts.clear()
            repeat(3) {
                rule.onNodeWithTag(LibraryFilter.Listening.tag).performClick()
                rule.waitForIdle()
                rule.onNodeWithTag(LibraryFilter.All.tag).performClick()
                rule.waitForIdle()
            }
        } finally {
            Composer.setTracer(null)
        }
        val traced = counts.snapshot()
        assertTrue("The compiler tracing probe must be active", traced.isNotEmpty())
        val cells = traced.filterKeys { it.startsWith("vn.abook.player.ui.screens.BookTile ") || it.startsWith("vn.abook.player.ui.components.BookCover ") }
        assertTrue("Tab selection recomposed retained artwork: $cells", cells.isEmpty())
    }

    private fun warmListeningBooks() = List(36) { index -> ListenBook(
        "warm-$index", "Warm library book $index", "Writer", duration = 7200.0,
        chaptersTotal = 10, chaptersAvailable = 10, state = listening.state, progress = listening.progress,
    ) }

    @Test
    fun warmTabsStartMovingWithinTwoFramesWithThirtyBooks() {
        show(DemoLibrary.books(36))
        rule.waitForIdle()
        rule.mainClock.autoAdvance = false
        for (filter in listOf(LibraryFilter.Listening, LibraryFilter.New, LibraryFilter.Finished, LibraryFilter.All)) {
            val before = ui.position.value
            rule.onNodeWithTag(filter.tag).performClick()
            assertEquals(filter, ui.filter)
            rule.mainClock.advanceTimeByFrame()
            rule.mainClock.advanceTimeByFrame()
            assertTrue("Tab stayed frozen for two frames", ui.position.value != before)
            rule.mainClock.advanceTimeBy(600)
        }
        rule.mainClock.autoAdvance = true
    }

    @Test
    fun filterPagesMoveTogetherAndKeepTheirCoverAspectRatios() {
        show(DemoLibrary.books(30))
        rule.mainClock.autoAdvance = false
        rule.onNodeWithTag(LibraryFilter.Listening.tag).performClick()
        rule.mainClock.advanceTimeBy(60)
        assertTrue(ui.position.value > 0f)
        val covers = rule.onAllNodesWithTag("library_cover", useUnmergedTree = true).fetchSemanticsNodes()
        assertTrue("both pages keep visible artwork during the swipe", covers.isNotEmpty())
        covers.forEach { node ->
            val bounds = node.size
            if (bounds.width > 0 && bounds.height > 0) assertTrue(kotlin.math.abs(bounds.width.toFloat() / bounds.height - 2f / 3f) < 0.034f)
        }
        rule.mainClock.advanceTimeBy(60)
        rule.mainClock.advanceTimeBy(60)
        assertEquals(LibraryFilter.Listening, ui.shown)
        assertTrue(ui.position.value > 0f)
        rule.mainClock.autoAdvance = true
        rule.waitForIdle()
        assertEquals(LibraryFilter.Listening.ordinal, ui.pager.settledPage)
    }

    @Test
    fun searchExpandsFiltersAndClosesBack() {
        show(DemoLibrary.books(30))
        rule.onNodeWithTag("search_button").performClick()
        rule.waitForIdle()
        assertTrue(ui.searchOpen)
        assertEquals(1f, ui.search.value, 0f)
        rule.onNodeWithTag("search_field").performTextInput("tat den")
        rule.waitForIdle()
        val shown = rule.onAllNodesWithTag("book_cell").fetchSemanticsNodes().size + rule.onAllNodesWithTag("series_cell").fetchSemanticsNodes().size
        assertTrue("chỉ còn sách khớp 'tat den', không dấu", shown in 1..6)
        shot("library_search_light")
        // Như web: nút X lần đầu chỉ xoá chữ (ô vẫn mở để gõ lại), lần sau mới đóng ô.
        rule.onNodeWithTag("search_close").performClick()
        rule.waitForIdle()
        assertEquals("", ui.query)
        assertTrue(ui.searchOpen)
        rule.onNodeWithTag("search_close").performClick()
        rule.waitForIdle()
        assertEquals(false, ui.searchOpen)
        assertEquals(0f, ui.search.value, 0f)
    }

    @Test
    fun sortMenuListsFourWaysAndRemembersTheChoice() {
        show(DemoLibrary.books(30))
        rule.onNodeWithTag("sort_button").performClick()
        rule.waitForIdle()
        rule.onNodeWithTag("sort_menu").assertIsDisplayed()
        shot("library_sort_menu_light")
        for (sort in LibrarySort.entries) rule.onNodeWithTag("sort_${sort.name}").assertIsDisplayed()
        rule.onNodeWithTag("sort_${LibrarySort.Title.name}").performClick()
        rule.waitForIdle()
        assertEquals(LibrarySort.Title, ui.sort)
        rule.onNodeWithTag("sort_menu").assertDoesNotExist()
    }

    @Test
    fun aSeriesIsOneCoverThatOpensTheVolumesAndLongPressPlays() {
        val books = DemoLibrary.books(30)
        show(books)
        val series = rule.onAllNodesWithTag("series_cell")
        assertTrue("bộ ba tập gom thành một bìa", series.fetchSemanticsNodes().isNotEmpty())
        series[0].performClick()
        rule.waitForIdle()
        rule.onNodeWithTag("series_sheet").assertIsDisplayed()
        shot("library_series_sheet_light")
        rule.onAllNodesWithTag("series_row")[1].performClick()
        rule.waitForIdle()
        assertEquals(1, opened.size)
        series[0].performTouchInput { longClick() }
        rule.waitForIdle()
        assertEquals(1, played.size)
    }

    @Test
    fun tappingABookOpensItAndLongPressPlaysIt() {
        show(listOf(fresh, ListenBook("z", "Số đỏ")))
        val cell = rule.onAllNodesWithTag("book_cell")[0]
        cell.performClick()
        assertEquals(1, opened.size)
        cell.performTouchInput { longClick() }
        rule.waitForIdle()
        assertEquals(1, played.size)
    }
}
