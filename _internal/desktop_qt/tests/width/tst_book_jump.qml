import QtQuick
import QtTest
import ABook
import "VisualReady.js" as VisualReady
import "ParityFixtures.js" as Fixture

Item {
    id: host
    width: 1000; height: 900
    TestCase {
        id: test
        name: "BookJump"
        when: windowShown
        function init() {
            Platform.reset(); DesktopApi.reset(); Api.bind(DesktopApi, Theme)
            Api.preferences = {}; Api.loaded = true; Nav.layers = []; Theme.reduceMotion = true
        }
        function cleanup() { Nav.layers = []; Theme.reduceMotion = false; WidthNet.resetBooks() }
        function test_opensTheVolumeContainingTheSavedChapterWithoutPlayback() {
            const book = Fixture.playerBook(true)
            book.id = "jump"
            book.chapters[2].available = true; book.chapters[2].duration = 60
            book.state.last = {chapterId: 3, seconds: 20, at: 1793000000}
            book.chapters.forEach((chapter, index) => chapter.volumeId = index < 2 ? 1 : 2)
            book.volumes = [{id: 1, title: "Volume 1", chapters: book.chapters.slice(0, 2)},
                            {id: 2, title: "Volume 2", chapters: book.chapters.slice(2)}]
            WidthNet.setBook(book)
            DesktopApi.responses = {"/api/listen/books/jump": {status: 200, data: book}}
            const component = Qt.createComponent(Qt.resolvedUrl("../../qml/BookPage.qml"))
            compare(component.status, Component.Ready, component.errorString())
            const page = createTemporaryObject(component, host, {width: host.width, height: host.height, book: {bookId: "jump", title: "Example"}})
            verify(page); tryVerify(() => page.loaded && page.volumePicker)
            VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            const before = Player.playing
            findChild(page, "bookJumpCurrent").activated()
            tryCompare(page, "volumePicker", false)
            VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            compare(findChild(page, "bookVolumeTitle").text, "Volume 2")
            compare(findChild(page, "bookChapters").count, 1)
            compare(Player.playing, before)
        }
        function test_originalLabelIsVisibleInTheRenameDialog() {
            const component = Qt.createComponent(Qt.resolvedUrl("../../qml/EditBookRename.qml"))
            compare(component.status, Component.Ready, component.errorString())
            const dialog = createTemporaryObject(component, host, {width: host.width, height: host.height})
            verify(dialog)
            dialog.begin({id: "book"}, {id: 1, title: "Renamed", fullTitle: "Renamed", sourceTitle: "Original"})
            VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            verify(dialog.description.indexOf("Original") >= 0)
        }
    }
}
