import QtQuick
import QtTest
import "../../width/VisualReady.js" as VisualReady
import ABook
import "../../../qml" as App
import "../../../qml/ScriptLogic.js" as Script

Item {
    id: host
    width: 1280; height: 800
    Item { id: anchor; x: 420; y: 240; width: 40; height: 40 }
    Shortcut { sequence: "Escape"; onActivated: Nav.back() }
    Component { id: scriptFactory; App.ScriptTab { width: 1000; overlay: host } }
    Component { id: projectsFactory; App.ProjectsScreen { width: host.width; height: host.height } }
    Component { id: storeFactory; App.StudioStore { active: false } }
    Component { id: studioFactory; App.StudioScreen { width: host.width; height: host.height } }
    Component { id: incubatedProjects; Loader {
        asynchronous: true
        width: host.width; height: host.height
        property var store
        sourceComponent: App.ProjectsScreen { store: parent.store }
        onStatusChanged: if (status === Loader.Loading) Later.incubate(this)
    } }
    Component { id: rowFactory; App.ProjectRow { width: 1000 } }
    Component { id: sampleFactory; App.CastSample { clipId: "g4-fixture" } }
    Component { id: bannerFactory; App.PrecastBanner { width: 800 } }
    Component { id: sourceFactory; App.NewDrop { width: 800 } }
    Component { id: formFactory; QtObject {
        property bool browser: false
        property bool dialogs: true
        property bool remote: false
        property var problem: null
        property bool scanning: false
        property bool uploading: false
    } }
    TestCase {
        name: "G4StudioLifecycle"
        when: windowShown
        function init() {
            DesktopApi.reset(); Platform.reset(); Api.bind(DesktopApi, Theme)
            Api.info = {dialogs: true, studio: {installed: true}}
            Nav.layers = []; Nav.studioPeer = ""; Theme.reduceMotion = false
            Clip.current = ""; Clip.loading = false; Clip.paused = false
        }
        function cleanup() { qtAnimationClock.end(); Clip.current = ""; Nav.layers = []; Nav.studioPeer = "" }
        function book(id) {
            return {id: id, title: "Fixture " + id, phase: "done", statusLabel: "Done", running: false,
                createdAt: 100, updatedAt: 100, pendingChanges: 0, audioSeconds: 60, paused: "",
                chapters: {total: 2, completed: 2, redo: 0, missingAudio: 0, failed: 0, working: 0},
                segments: {total: 10, analyzed: 10, recorded: 10, finished: 10, failed: 0, warnings: 0},
                progress: {overall: 1, analysis: 1, synthesis: 1}, settings: {narrator: "Fixture", profile: "balanced"}}
        }
        function scriptPage() {
            const page = createTemporaryObject(scriptFactory, host)
            verify(page)
            page.scriptStore.chapterId = 1
            page.scriptStore.script.setData({chapterId: 1, castReady: true, cast: [], others: [],
                lines: [{stableId: "line-a", text: "Fixture speech.", spoken: null, kind: "dialogue", editable: true,
                    current: "NARRATOR", speaker: "NARRATOR", label: "Narrator", seq: 1, paragraph: 1,
                    emotion: "neutral", intensity: 0, lineWish: null, wish: null, hint: null, hasAudio: false}]})
            return page
        }
        function tick(ms) { qtAnimationClock.step(1); for (let i = 0; i < ms; i += 8) qtAnimationClock.step(8) }
        function test_emptyScriptKeepsTheP3States() {
            for (const who of ["", "GUEST"]) for (const filter of ["all", "doubt"]) {
                compare(Script.emptyTitle(who, "Guest", filter, true), "Chưa có kịch bản")
                compare(Script.emptyText(who, filter, true), "Kịch bản hiện ra khi máy đã phân tích xong chương đầu tiên: câu nào là lời kể, câu nào của ai.")
            }
            verify(Script.emptyTitle("", "", "all", false) !== Script.emptyTitle("", "", "doubt", false))
            verify(Script.emptyTitle("GUEST", "Guest", "all", false).indexOf("Guest") >= 0)
        }
        function test_menuExit_data() {
            return [{tag: "speaker-close", speaker: true, dismiss: false},
                {tag: "speaker-dismiss", speaker: true, dismiss: true},
                {tag: "delivery-close", speaker: false, dismiss: false},
                {tag: "delivery-dismiss", speaker: false, dismiss: true},
                {tag: "speaker-back", speaker: true, method: "back"},
                {tag: "delivery-escape", speaker: false, method: "escape"},
                {tag: "delivery-outside", speaker: false, method: "outside"}]
        }
        function test_menuExit(data) {
            const page = scriptPage(), line = page.script.lines[0]
            qtAnimationClock.begin()
            if (data.speaker) page.openSpeaker(line, anchor); else page.openDelivery(line, anchor)
            const pop = findChild(page, data.speaker ? "scriptSpeakerPop" : "scriptDeliveryPop")
            const loader = findChild(pop, data.speaker ? "scriptSpeakerLoader" : "scriptDeliveryLoader")
            verify(pop && loader); tick(160); compare(pop.shown, 1)
            const content = loader.item
            verify(content)
            if (data.method === "back") Nav.back()
            else if (data.method === "escape") keyClick(Qt.Key_Escape)
            else if (data.method === "outside") mouseClick(findChild(pop, "backdrop"), 4, 4)
            else if (data.dismiss) pop.dismiss(); else pop.close()
            compare(pop.open, false); compare(pop.line.stableId, "line-a")
            compare(loader.item, content)
            for (let i = 0; i < 30 && pop.shown > 0; ++i) {
                verify(loader.item !== null, "Exit lost its content while shown > 0")
                compare(pop.line.stableId, "line-a")
                tick(8)
            }
            compare(pop.shown, 0); compare(loader.item, null); compare(pop.line, null)
        }
        function test_reopenCancelsReleaseAndOldFocus() {
            const page = scriptPage(), line = page.script.lines[0]
            qtAnimationClock.begin(); page.openDelivery(line, anchor); tick(160)
            const pop = findChild(page, "scriptDeliveryPop"), loader = findChild(pop, "scriptDeliveryLoader")
            const content = loader.item
            content.emotion = "happy"
            pop.close(); tick(24); verify(pop.shown > 0)
            page.openDelivery(line, anchor); tick(200)
            compare(loader.item, content); compare(pop.line.stableId, "line-a")
            compare(content.emotion, "happy"); compare(pop.open, true); compare(pop.shown, 1)
        }
        function test_projectRemovalRetainsPayloadAndNeighbor() {
            const store = createTemporaryObject(storeFactory, host)
            store.libraryData = {books: [book("a"), book("b"), book("c")], rootMissing: false}
            store.libraryLoading = false
            const page = createTemporaryObject(projectsFactory, host, {store: store})
            VisualReady.waitForSettledFrame(this, host.Window.window, page, qtVisualReady)
            const row = findChild(page, "projectCell_book:a"), neighbor = findChild(page, "projectCell_book:b")
            verify(row && neighbor); const y = neighbor.y, title = row.row.book.title
            qtAnimationClock.begin()
            store.libraryData = {books: [book("b"), book("c")], rootMissing: false}
            page.list.forceLayout()
            compare(row.row.book.title, title); fuzzyCompare(neighbor.y, y, 1)
            tick(24)
            if (row.opacity > 0) compare(row.row.book.title, title)
            // A replacement with the same ID cannot rewrite the outgoing row.
            store.libraryData = {books: [Object.assign(book("a"), {title: "Replacement"}), book("b"), book("c")], rootMissing: false}
            if (row.opacity > 0) compare(row.row.book.title, title)
            tick(300)
            store.libraryData = {books: [Object.assign(book("b"), {title: "Updated"}), book("c")], rootMissing: false}
            tryVerify(() => neighbor.row.book.title === "Updated")
            compare(findChild(page, "projectCell_book:b"), neighbor, "the surviving key keeps its owner")
            compare(neighbor.retiring, false)
            compare(page.rowKeys.count, 2)
        }
        function cells(item) {
            let result = []
            for (const child of item.children || []) {
                if (child.objectName.indexOf("projectCell_") === 0) result.push(child)
                result = result.concat(cells(child))
            }
            return result
        }
        function test_incubatedListKeepsViewportBounded() {
            const store = createTemporaryObject(storeFactory, host)
            const books = []
            for (let i = 0; i < 200; ++i) books.push(book("bounded" + i))
            books[199].title = "Last project " + "long title ".repeat(30)
            store.libraryData = {books: books, rootMissing: false}
            store.libraryLoading = false
            const loader = createTemporaryObject(incubatedProjects, host, {store: store})
            let largest = 0
            const started = Date.now()
            while (loader.status !== Loader.Ready && Date.now() - started < 10000) {
                largest = Math.max(largest, cells(loader).length)
                wait(1) // fixed: samples timing - sample delegate residency or retained content during each real fade/incubation poll
            }
            compare(loader.status, Loader.Ready)
            const page = loader.item, list = page.list
            compare(page.rowKeys.count, 200)
            const limit = Math.ceil((list.height + 2 * list.cacheBuffer) / 60) + 3
            largest = Math.max(largest, cells(loader).length)
            verify(largest <= limit, "Incubation constructed " + largest + " delegates for a viewport bounded by " + limit)
            list.positionViewAtEnd()
            tryVerify(() => list.itemAtIndex(199) !== null)
            const last = list.itemAtIndex(199)
            compare(last.row.book.title, books[199].title)
            tryVerify(() => last.height > 60)
            verify(cells(loader).length <= limit)
            list.positionViewAtBeginning()
            tryVerify(() => list.itemAtIndex(0) !== null)
            compare(list.itemAtIndex(0).row.book.id, "bounded0")
        }
        function test_rowBranchesKeepFadePayloadUntilExit() {
            const row = createTemporaryObject(rowFactory, host, {book: book("branch")})
            compare(findChild(row, "brokenLine"), null)
            verify(findChild(row, "projectRowButton"))
            qtAnimationClock.begin()
            row.book = Object.assign(book("branch"), {broken: "Fixture failure", brokenKind: "busy"})
            tick(24)
            verify(findChild(row, "brokenLine"))
            verify(findChild(row, "projectRowButton"), "Normal branch disappeared before its fade ended")
            tick(200)
            compare(findChild(row, "normalProjectBody").item, null)
            row.book = book("branch")
            tick(24)
            verify(findChild(row, "brokenLine"), "Broken branch disappeared before its fade ended")
            tick(200)
            compare(findChild(row, "brokenProjectBody").item, null)
            verify(findChild(row, "projectRowButton"))
        }
        function test_nativeRowBranchesKeepContentUntilRealFadeEnds() {
            const row = createTemporaryObject(rowFactory, host, {book: book("real-fade")})
            const normal = findChild(row, "normalProjectBody"), broken = findChild(row, "brokenProjectBody")
            const original = normal.item
            row.book = Object.assign(book("real-fade"), {broken: "Fixture failure", brokenKind: "busy"})
            compare(normal.item, original)
            let started = Date.now()
            while (normal.opacity > 0 && Date.now() - started < 3000) {
                compare(normal.item, original, "Normal content must outlive every positive fade sample")
                wait(1) // fixed: samples timing - sample delegate residency or retained content during each real fade/incubation poll
            }
            compare(normal.opacity, 0); compare(normal.item, null)
            const outgoing = broken.item
            verify(outgoing)
            row.book = book("real-fade")
            compare(broken.item, outgoing)
            started = Date.now()
            while (broken.opacity > 0 && Date.now() - started < 3000) {
                compare(broken.item, outgoing, "Broken content must outlive every positive fade sample")
                wait(1) // fixed: samples timing - sample delegate residency or retained content during each real fade/incubation poll
            }
            compare(broken.opacity, 0); compare(broken.item, null)
            verify(normal.item)
        }
        function test_previewDemandAndInvisibleActivity() {
            const sample = createTemporaryObject(sampleFactory, host)
            const vu = findChild(sample, "castSampleVu")
            verify(vu); compare(vu.wanted, false)
            qtAnimationClock.begin(); tick(200); compare(vu.phase, 0)
            Clip.current = sample.clipId; Clip.loading = false; tick(160)
            compare(vu.wanted, true); const phase = vu.phase; tick(100); verify(vu.phase !== phase)
            sample.opacity = 0; const idle = vu.phase; tick(100); compare(vu.phase, idle)
            sample.opacity = 1; tick(100); verify(vu.phase !== idle)
            Clip.paused = true; compare(vu.wanted, false); const paused = vu.phase; tick(100); compare(vu.phase, paused)
        }
        function test_pendingDialogBackCancelsCreation() {
            const store = createTemporaryObject(storeFactory, host)
            store.libraryData = {books: [book("a")], rootMissing: false}
            const page = createTemporaryObject(projectsFactory, host, {store: store})
            compare(page.dialogs, null)
            page.menuId = "a"
            findChild(page, "projectMenu").picked("rename")
            verify(Nav.layers.length > 0)
            verify(Nav.back())
            wait(200) // fixed: proves absence - cancelled dialog cannot publish a late owner
            compare(page.dialogs, null); compare(Nav.layers.length, 0)
        }
        function test_precastAndSourcePrimaryOwnership() {
            const banner = createTemporaryObject(bannerFactory, host, {book: {precast: {held: false}}})
            const open = findChild(banner, "precastBannerOpen")
            compare(open.kind, "primary"); banner.primaryAvailable = false; compare(open.kind, "outline")
            const form = createTemporaryObject(formFactory, host)
            const source = createTemporaryObject(sourceFactory, host, {form: form})
            const path = findChild(source, "newPathGo")
            compare(path.kind, "outline"); form.dialogs = false; compare(path.kind, "primary")
            form.browser = true; compare(path.kind, "outline")
            source.primaryAvailable = false
            compare(findChild(source, "newUploadFiles").kind, "outline")
        }
        function test_studioIncubationAndCancelledNewIntent() {
            const page = createTemporaryObject(studioFactory, host)
            verify(page); const list = findChild(page, "studioProjectsLoader")
            verify(list); compare(list.asynchronous, true)
            compare(list.item, null)
            verify(findChild(page, "studioHeader").visible, "The first shell must identify Studio while its list incubates")
            tryVerify(() => page.projectsScreenModel !== null, 5000)
            page.openNew("continue", "obsolete"); page.goList()
            tryVerify(() => page.newStore !== null, 5000)
            compare(page.pendingNew, null); compare(page.route, "list")
            verify(!DesktopApi.requests.some(r => r.path.indexOf("obsolete") >= 0), "Cancelled intent reached the store")
        }
    }
}
