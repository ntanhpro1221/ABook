import QtQuick
import QtTest
import ABook
import "../../../qml/LibraryLogic.js" as Logic

Item {
    id: host
    width: 1280; height: 900
    Rectangle { anchors.fill: parent; color: Theme.bg }
    ListModel { id: chapters }
    Component { id: listFactory; ChapterList { width: 600; height: 640; model: chapters } }
    Component { id: pageFactory; BookPage { width: 1280; height: 900 } }
    Component { id: libraryFactory; LibraryScreen { width: 1280; height: 900 } }
    TestCase {
        id: test
        name: "G1Library"
        when: windowShown
        function initTestCase() {
            for (let i = 1; i <= 1800; ++i) chapters.append({chapterId: i, title: "Chapter " + i, subtitle: "",
                fullTitle: "Chapter " + i, length: "1:00", status: "", playable: true, done: i % 2 === 0,
                current: false, progress: 0})
        }
        function init() {
            Platform.reset(); Platform.keyboardNav = true
            DesktopApi.reset(); Api.bind(DesktopApi, Theme); Api.loaded = true
            Nav.layers = []; Theme.reduceMotion = false
        }
        function cleanup() { qtAnimationClock.end(); Nav.layers = []; WidthNet.resetBooks(); Theme.reduceMotion = false }
        function test_cachedQueryKeepsUnicodeNaturalSortAndLatestResult() {
            const books = [{bookId: "ten", title: "Sách · Tập 10", author: "Đặng\u202fAn"},
                           {bookId: "two", title: "Sách · Tập 2", author: "Đặng\u00a0An", state: {favorite: true}},
                           {bookId: "new", title: "Other", listeningProgress: {finished: true}}]
            const index = Logic.prepare(books)
            const updated = books.slice()
            updated[1] = Object.assign({}, updated[1], {title: "Sách · Tập 3"})
            const delta = Logic.prepare(updated, index)
            compare(delta[0], index[0]); verify(delta[1] !== index[1])
            compare(Logic.select(delta, "all", "tap 3", "title")[0].bookId, "two")
            compare(Logic.select(index, "all", "dang an", "title").map(b => b.bookId).join(), "two,ten")
            compare(Logic.select(index, "favorite", "", "title")[0].bookId, "two")
            const page = createTemporaryObject(libraryFactory, host, {books: books})
            verify(page)
            page.query = "tap 10"; page.query = "other"; page.query = "tap 2"
            tryCompare(page, "count", 1)
            tryVerify(() => page.shownSections.length === 1 && page.shownSections[0].books[0].bookId === "two")
            page.queueQuery("tap 10"); page.queueQuery("other"); page.queueQuery("tap 2")
            tryCompare(page, "query", "tap 2")
            wait(100) // fixed: proves absence - superseded or cancelled queries never publish
            compare(page.shownSections[0].books[0].bookId, "two")
            page.books = books.concat(Array.from({length: 200}, (_, i) => ({bookId: "extra" + i, title: "Unrelated"})))
            page.queueQuery("other"); page.cancelQuery(); wait(100) // fixed: proves absence - superseded or cancelled queries never publish
            compare(page.query, "tap 2")
            const filters = findChild(page, "libraryFilters")
            verify(filters !== null); verify(findChild(filters, "filterUnderline") !== null)
            const selected = findChild(filters, "filterTab_0")
            selected.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Right)
            compare(page.filter, "listening")
        }
        function test_poolClosesOldMenuAndResetsInputIdentity() {
            const list = createTemporaryObject(listFactory, host)
            verify(list); compare(list.reuseItems, true)
            list.currentIndex = -1
            tryVerify(() => list.itemAtIndex(0) !== null)
            const row = list.itemAtIndex(0), menu = findChild(list, "chapterListMenu")
            row.forceActiveFocus(Qt.TabFocusReason)
            const more = findChild(row, "chapterMore")
            more.forceActiveFocus(Qt.TabFocusReason)
            tryCompare(more, "opacity", 1)
            mouseClick(more, more.width / 2, more.height / 2)
            tryCompare(menu, "open", true)
            compare(list.menuChapter.chapterId, 1)
            list.positionViewAtIndex(600, ListView.Beginning)
            tryCompare(menu, "open", false)
            tryVerify(() => row.reuseGeneration > 0)
            tryVerify(() => list.menuChapter === null)
            verify(!row.onMenuButton)
            tryVerify(() => list.itemAtIndex(600) !== null)
            const target = list.itemAtIndex(600)
            compare(target.chapterId, 601)
            verify(target.Accessible.name.indexOf("601") >= 0)
            const spy = signalSpy.createObject(test, {target: list, signalName: "chapterClicked"})
            target.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Return)
            compare(spy.count, 1); compare(spy.signalArguments[0][0], 601)
            spy.destroy()
            list.positionViewAtIndex(0, ListView.Beginning)
            tryVerify(() => list.itemAtIndex(0) !== null)
            compare(list.itemAtIndex(0).chapterId, 1)
            verify(list.itemAtIndex(0).Accessible.name.indexOf("1") >= 0)
        }
        Component { id: signalSpy; SignalSpy {} }
        function test_pressedDelegateCannotActivateReusedChapter() {
            const list = createTemporaryObject(listFactory, host)
            list.currentIndex = -1
            tryVerify(() => list.itemAtIndex(0) !== null)
            const row = list.itemAtIndex(0)
            const spy = signalSpy.createObject(test, {target: list, signalName: "chapterClicked"})
            mousePress(row, 100, row.height / 2)
            verify(row.pressed)
            list.positionViewAtIndex(700, ListView.Beginning)
            tryVerify(() => row.reuseGeneration > 0)
            mouseRelease(host, 1000, 850)
            verify(!row.pressed); compare(row.scale, 1)
            compare(spy.count, 0)
            spy.destroy()
        }
        function makeBook() {
            const rows = []
            for (let i = 1; i <= 1800; ++i) rows.push({id: i, index: i, title: "Chapter " + i,
                fullTitle: "Chapter " + i, duration: 60, available: true})
            return {id: "g1-pool", title: "Pool fixture", stage: "audio", complete: true, chapters: rows,
                records: [{id: "r1", active: true}], capabilities: {workshop: false}, state: {chapters: {}}}
        }
        function test_bookMenuRetainsItemAndPayloadUntilExitAndReopen() {
            const book = makeBook()
            WidthNet.setBook(book)
            DesktopApi.responses = {"/api/listen/books/g1-pool": {status: 200, data: book}}
            const page = createTemporaryObject(pageFactory, host, {book: {bookId: book.id, title: book.title}})
            verify(page); tryVerify(() => page.loaded)
            const list = findChild(page, "bookChapters"), menu = findChild(page, "chapterMenu")
            compare(list.reuseItems, true)
            tryVerify(() => list.itemAtIndex(0) !== null)
            const anchor = findChild(list.itemAtIndex(0), "chapterMore")
            page.openChapterMenu(anchor, {chapterId: 1, title: "Chapter 1", fullTitle: "Chapter 1", playable: true, done: false})
            tryVerify(() => menu.shown === 1)
            const loader = findChild(page, "chapterMenuContent"), first = loader.item
            verify(first !== null)
            qtAnimationClock.begin()
            menu.close()
            verify(menu.shown > 0); compare(loader.item, first); compare(page.menuChapter.chapterId, 1)
            qtAnimationClock.step(30)
            compare(loader.item, first)
            page.openChapterMenu(anchor, {chapterId: 2, title: "Chapter 2", fullTitle: "Chapter 2", playable: true, done: false})
            verify(qtAnimationClock.advanceUntil(() => menu.shown === 1, 500))
            compare(menu.open, true); compare(loader.item, first); compare(page.menuChapter.chapterId, 2)
            menu.close(); verify(qtAnimationClock.advanceUntil(() => menu.shown === 0, 500))
            compare(menu.shown, 0); compare(loader.item, null); compare(page.menuChapter, null)
        }
    }
}
