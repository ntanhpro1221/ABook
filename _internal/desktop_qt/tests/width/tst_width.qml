import QtQuick
import QtTest
import "VisualReady.js" as VisualReady
import ABook

Item {
    id: host
    width: 2560
    height: 1080
    Component { id: bookFactory; BookPage {} }
    Component { id: libraryFactory; LibraryScreen {} }
    Component { id: nowFactory; NowPlaying {} }
    Component { id: settingsFactory; SettingsScreen {} }
    Component { id: studioFactory; StudioScreen {} }
    Component { id: rowFactory; ChapterRow {} }

    TestCase {
        name: "Width"
        when: windowShown
        function init() { Theme.reduceMotion = false; Platform.reset(); Backend.library.count = 200 }
        function cleanup() { Theme.reduceMotion = false }
        function sizes() {
            return [
                {tag: "1024x700", w: 1024, h: 700, sidebar: 232},
                {tag: "1366x900", w: 1366, h: 900, sidebar: 232},
                {tag: "1440x900", w: 1440, h: 900, sidebar: 232},
                {tag: "1630x900", w: 1630, h: 900, sidebar: 232},
                {tag: "1920x1080", w: 1920, h: 1080, sidebar: 232},
                {tag: "rail1024", w: 1024, h: 700, sidebar: 56},
                {tag: "rail1920", w: 1920, h: 1080, sidebar: 56},
                {tag: "compact", w: 560, h: 700, sidebar: 56}
            ]
        }
        function make(factory, data, extra) {
            let props = {width: data.w - data.sidebar, height: data.h - 120}
            if (extra) for (let k in extra) props[k] = extra[k]
            let item = createTemporaryObject(factory, host, props)
            verify(item !== null)
            VisualReady.render(this, host.Window.window, item, qtVisualReady)
            return item
        }
        function test_book_data() { return sizes().concat([{tag: "2560", w: 2560, h: 1080, sidebar: 232}]) }
        // Measure painted text, not the row/background/Column width. Right-aligned
        // Text has a leading offset inside its box; wrapped text uses paintedWidth.
        function textInkRight(item, page) {
            if (!item.visible || item.opacity === 0) return 0
            let right = 0
            if (item.text !== undefined && item.paintedWidth !== undefined && item.text !== "") {
                let offset = 0
                if (item.horizontalAlignment === Text.AlignRight) offset = item.width - item.paintedWidth
                else if (item.horizontalAlignment === Text.AlignHCenter) offset = (item.width - item.paintedWidth) / 2
                right = item.mapToItem(page, offset + item.paintedWidth, 0).x
            }
            for (let child of item.children) right = Math.max(right, textInkRight(child, page))
            return right
        }
        function test_bookInk_data() {
            return [{tag: "1920", w: 1920, h: 1080, sidebar: 232},
                    {tag: "2560", w: 2560, h: 1080, sidebar: 232}]
        }
        function test_bookInk(data) {
            const page = make(bookFactory, data, {book: {bookId: "width", title: "Sách"}})
            const list = findChild(page, "bookChapters")
            tryCompare(list, "count", 32)
            let right = 0
            let rows = 0
            tryVerify(function() {
                right = 0
                rows = 0
                for (let row of list.contentItem.children) {
                    if (row.objectName !== "bookChapterRow" || row.y < list.contentY
                        || row.y + row.height > list.contentY + list.height) continue
                    const rowRight = textInkRight(row, page)
                    right = Math.max(right, rowRight)
                    rows++
                }
                const left = list.mapToItem(page, 0, 0).x
                return rows >= 4 && right > left && right <= left + Theme.listMeasure + 0.5
            })
            // DESIGN.md caps the complete row, including its duration/action.
            // Measuring an empty fraction of the window would reward stretched rows.
            verify(list.width <= Theme.listMeasure + 0.5, "chapter column exceeds readable measure")
            console.log("ROW_MEASURE window=" + data.w + " row=" + list.width.toFixed(2))
        }
        function test_trackRow_data() {
            return [{tag: "compact-dark", w: 300, mode: "dark"},
                    {tag: "wide-dark", w: 940, mode: "dark"},
                    {tag: "compact-light", w: 300, mode: "light"},
                    {tag: "wide-light", w: 940, mode: "light"}]
        }
        function test_trackRow(data) {
            Theme.mode = data.mode
            const row = createTemporaryObject(rowFactory, host, {width: data.w,
                title: "Chương 12", subtitle: "Con đường rất dài bên bờ sông trong buổi sáng đầu mùa",
                length: "1 giờ 12 phút", progress: 0.4})
            verify(row !== null)
            const duration = findChild(row, "chapterDuration")
            const fill = findChild(row, "chapterFill")
            const progress = findChild(row, "chapterProgress")
            tryVerify(function() { return Math.abs(duration.x + duration.paintedWidth - (row.width - Theme.s12)) <= 0.5 })
            verify(!duration.font.features.tnum)   // độ dài chương là chữ chạy: số tỉ lệ (DESIGN.md 5.5)
            tryVerify(function() { return Math.abs(fill.width - row.width) <= 0.5 })
            tryVerify(function() { return Math.abs(progress.width - (row.width - progress.x - Theme.s12) * 0.4) <= 0.5 })
            verify(progress.visible)
            // Soát 10-11 L13: dưới 2 % không vẽ gạch tiến độ (trông như lỗi dưới tên chương).
            row.progress = 0.015
            tryVerify(function() { return !progress.visible })
            row.progress = Theme.progressFillMin
            verify(progress.visible)
            row.progress = 0.4
            // Render at the far end of the row, beyond the short title's ink.
            mouseMove(host, 1500, 1000)
            tryCompare(row, "hovered", false)
            tryCompare(fill, "opacity", 0)
            row.Window.window.update(); waitForRendering(row)
            const plain = grabImage(row).red(data.w - 20, 5)
            mouseMove(row, data.w - 20, 5)
            tryCompare(row, "hovered", true)
            tryVerify(function() { return grabImage(row).red(data.w - 20, 5) !== plain }, 5000, "hover must paint the row end")
            row.current = true
            tryCompare(fill, "opacity", 1)
            tryVerify(function() { return grabImage(row).red(data.w - 20, 5) !== plain }, 5000, "current fill must paint the row end")
            row.done = true
            tryCompare(progress, "visible", false)
            row.status = "Chưa có audio"
            tryCompare(duration, "visible", false)
            verify(row.detail.indexOf("Chưa có audio") >= 0)
            Theme.mode = "auto"
        }
        function test_book(data) {
            const page = make(bookFactory, data, {book: {bookId: "width", title: "Hành trình qua những miền đất mới", author: "Người kể chuyện", chapters: 32, detail: "8 giờ", progress: 0.2}})
            const cover = findChild(page, "bookCover")
            const list = findChild(page, "bookChapters")
            tryCompare(list, "count", 32)
            tryVerify(function() { return cover.height <= data.h * 0.45 }, 5000, "cover exceeds window cap")
            tryVerify(function() { return Math.abs(cover.height / cover.width - 1.5) <= 0.01 })
            // The model count can arrive before delegate layout and the opening
            // slide settle. Re-read the rows and their geometry on every retry.
            tryVerify(function() {
                let rows = 0
                for (let c of list.contentItem.children) {
                    if (c.objectName !== "bookChapterRow") continue
                    rows++
                    if (!(Math.abs(c.width - list.width) <= 0.5)) return false
                }
                return rows > 0
            }, 5000, "row must fill the column")
            if (data.w >= 1024) tryVerify(function() {
                let visible = 0
                for (let c of list.contentItem.children) {
                    if (c.objectName === "bookChapterRow" && c.y >= list.contentY - 0.5
                        && c.y + c.height <= list.contentY + list.height + 0.5) visible++
                }
                return visible >= 4
            }, 5000, "at least four complete chapter rows")
            const summary = findChild(page, "bookSummary")
            const region = findChild(page, "bookChapterRegion")
            tryVerify(function() {
                const a = summary.mapToItem(page, 0, 0)
                const b = region.mapToItem(page, 0, 0)
                return Math.min(a.x, b.x) <= page.width * 0.35
                    && page.width - Math.max(a.x + summary.width, b.x + region.width) <= page.width * 0.35
            })
            if (page.expanded) {
                tryVerify(function() { return summary.width + Theme.s32 + region.width <= 1360.5 }, 5000, "composition exceeds cap")
                tryVerify(function() {
                    const a = summary.mapToItem(page, 0, 0)
                    const b = region.mapToItem(page, 0, 0)
                    return Math.abs(a.x - (page.width - b.x - region.width)) <= 0.5
                }, 5000, "composition must be centred")
                const title = findChild(page, "bookTitle")
                tryVerify(function() { return Math.abs(cover.mapToItem(page, 0, 0).x - title.mapToItem(page, 0, 0).x) <= 1 },
                          5000, "cover and title must share their left edge")
            } else {
                tryVerify(function() { return Math.abs(region.mapToItem(page, 0, 0).x - Theme.margin) <= 0.5 })
                tryVerify(function() { return Math.abs(region.width - Math.min(page.width - 2 * Theme.margin, Theme.listMeasure)) <= 0.5 })
            }
            const top = findChild(page, "scrollFadeTop")
            const bottom = findChild(page, "scrollFadeBottom")
            compare(top.visible, false)
            compare(bottom.visible, true)
            const coverY = cover.mapToItem(page, 0, 0).y
            list.positionViewAtEnd()
            list.contentY = list.originY + list.contentHeight - list.height + list.bottomMargin
            tryCompare(top, "visible", true)
            tryCompare(bottom, "visible", false)
            tryVerify(function() { return (cover.mapToItem(page, 0, 0).y) === (coverY) }, 5000, "summary must stay fixed while chapters scroll")
        }
        function test_library_data() {
            return sizes().concat([{tag: "2560", w: 2560, h: 1080, sidebar: 232}])
        }
        function test_library(data) {
            const page = make(libraryFactory, data)
            tryVerify(function() { return page.coverW >= 160 && page.coverW <= 200 }, 5000, "cover width must be 160–200")
            const row = findChild(page, "libraryGridRow")
            verify(row !== null)
            tryVerify(function() {
                const p = row.mapToItem(page, 0, 0)
                return Math.abs(p.x - (page.width - p.x - row.width)) <= 0.5
            }, 5000, "grid margins differ")
            tryVerify(function() { return row.mapToItem(page, 0, 0).x <= page.width * 0.35 })
        }
        function test_shortLibrarySharesFrame() {
            Backend.library.count = 3
            const page = make(libraryFactory, sizes()[2])
            const row = findChild(page, "libraryGridRow")
            tryVerify(function() {
                const p = row.mapToItem(page, 0, 0)
                return Math.abs(p.x - (page.width - p.x - row.width)) <= 0.5
            })
            tryVerify(function() { return Math.abs(row.mapToItem(page, 0, 0).x - findChild(page, "libraryHeader").x) <= 0.5 })
            tryVerify(function() { return Math.abs(row.children[0].x) <= 0.5 }, 5000, "short row starts at the content edge")
        }
        function test_nowPlaying_data() { return sizes() }
        function test_nowPlaying(data) {
            const page = make(nowFactory, data, {height: data.h - 40})
            page.show()
            tryVerify(() => page.p === 1)
            const region = findChild(page, "nowReadAlongRegion")
            const read = findChild(page, "nowReadAlong")
            const beside = page.width >= Theme.widthLarge
            compare(region.visible, beside)
            if (beside) {
                verify(read.visible)
                tryVerify(function() { return region.x >= page.colX + page.colW })
                tryVerify(function() { return Math.abs(region.x + region.width - (page.width - Theme.margin)) <= 0.5 })
                tryVerify(function() { return region.width > 500 })
            } else {
                page.page = 1
                tryCompare(region, "visible", true)
            }
            page.close()
        }
        function test_settings_data() { return sizes() }
        function test_settings(data) {
            const page = make(settingsFactory, data)
            const a = findChild(page, "settingsGroups")
            const b = findChild(page, "settingsContent")
            if (page.width >= Theme.widthExpanded) {
                verify(a.visible && b.visible)
                tryVerify(function() { return b.x >= a.width + Theme.s32 - 1 })
            } else {
                verify(a.visible && !b.visible)
                page.active = "look"
                tryVerify(function() { return !a.visible && b.visible })
                tryVerify(function() { return Math.abs((b.x) - (a.x)) <= 0.5 })
            }
            // Measure the settled frame: the compact page slides in, and mapToItem includes that slide.
            tryVerify(function() {
                const p = a.mapToItem(page, 0, 0)
                const q = b.mapToItem(page, b.width, 0)
                return Math.abs(p.x - (page.width - q.x)) <= 0.5
            })
        }
        function test_transitionAndReducedMotion() {
            Theme.reduceMotion = false
            const page = make(bookFactory, {w: 839, h: 900, sidebar: 0}, {book: {bookId: "width", title: "Sách"}})
            const cover = findChild(page, "bookCover")
            const info = findChild(page, "bookInfo")
            const summary = findChild(page, "bookSummary")
            const chapters = findChild(page, "bookChapterRegion")
            page.width = 1200
            // Offscreen rendering can start its first animation tick later than
            // 40 ms on a busy machine. Wait for that tick, still requiring an
            // intermediate frame rather than accepting the final geometry.
            tryVerify(function() { return page.split > 0 }, 1000)
            verify(page.split > 0 && page.split < 1, "class transition must have intermediate geometry")
            for (let direction = 0; direction < 2; direction++) {
                for (let frame = 0; frame < 12; frame++) {
                    verify(info.x >= cover.x + cover.width - 0.5 || info.y >= cover.height - 0.5,
                           "moving text must stay clear of the cover")
                    verify(chapters.x >= summary.width - 0.5 || chapters.y >= summary.height - 0.5,
                           "moving chapters must stay clear of the summary")
                    page.Window.window.update(); waitForRendering(page)
                }
                if (direction === 0) page.width = 839
            }
            page.width = 1200
            tryCompare(page, "split", 1)
            Theme.reduceMotion = true
            page.width = 700
            tryCompare(page, "split", 0, 50)
        }
        function test_sidebarChangesContentClass() {
            const page = make(bookFactory, {w: 1024, h: 700, sidebar: 232})
            compare(page.expanded, false)
            page.width = 1024 - 56
            compare(page.expanded, true)
        }
        function test_studioCentred() {
            const page = make(studioFactory, sizes()[2])
            tryVerify(function() { return !page.waitingForList && findChild(page, "projectsHeader") !== null })
            tryVerify(function() { return !findChild(page, "studioHeader").visible })
            for (let c of page.children) {
                if (!c.visible || (c.item !== undefined && c.item === null)) continue
                if (c.objectName === "studioContentSlide") {
                    compare(c.x, 0)
                    compare(c.width, page.width)
                    compare(c.height, page.height - c.y)
                    verify(c.clip)
                    continue
                }
                // Thanh "Đang mở Studio của …" (máy đã ghép) tràn cả bề ngang như PeerBar của web; nội dung của nó thẳng khối giữa
                // Vùng nội dung tràn cả bề ngang; đầu màn dự án của nó thẳng khối giữa
                if (c.objectName === "studioContent") {
                    const h = findChild(c, "projectsHeader")
                    tryVerify(function() { return Math.abs(h.x - (page.width - h.width) / 2) <= 0.5 })
                    tryVerify(function() { return h.width <= 1180 })
                    continue
                }
                if (c.objectName === "peerBar") {
                    tryVerify(function() { return Math.abs(c.contentX - (page.width - c.contentWidth) / 2) <= 0.5 })
                    tryVerify(function() { return c.contentWidth <= 880 })
                    continue
                }
                tryVerify(function() { return c.width <= 880 })
                tryVerify(function() { return Math.abs(c.x - (page.width - c.width) / 2) <= 0.5 })
            }
        }
    }
}
