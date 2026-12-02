import QtQuick
import QtTest
import ABook
import "VisualReady.js" as VisualReady

Item {
    id: host
    width: 900; height: 800
    TestCase {
        id: test
        name: "PackageRecordingReview"
        when: windowShown
        property var opened: []
        property int writes: 0
        function init() {
            DesktopApi.reset(); Api.bind(DesktopApi, Theme); Api.loaded = true
            Api.info = {}; Api.notice = ""; Nav.layers = []; opened = []; writes = 0
            DesktopApi.responses = {"/api/listen/open-book-file": function(body) {
                if (body.allowOlder) { writes++; return {status: 200, data: {id: "current", how: "updated"}} }
                return {status: 200, data: {id: "current", how: "conflict", source: "D:/example.abook"}}
            }}
        }
        function cleanup() { Nav.layers = []; Theme.mode = "auto"; host.width = 900 }
        function make() {
            // Load the worktree source even when reusing a previously built test harness.
            const component = Qt.createComponent(Qt.resolvedUrl("../../qml/AddBook.qml"))
            compare(component.status, Component.Ready, component.errorString())
            const item = createTemporaryObject(component, host, {width: host.width, height: host.height})
            verify(item); item.openBook.connect(id => opened.push(id))
            return item
        }
        function test_keepDoesNotReplace() {
            const item = make(); item.openFile()
            const review = findChild(item, "packageRecordingReview")
            tryCompare(review, "open", true); VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            compare(writes, 0); compare(opened.length, 0)
            findChild(item, "packageKeep").activated()
            compare(writes, 0); compare(opened, ["current"])
        }
        function test_backKeepsAudioWithoutOpening() {
            const item = make(); item.openFile()
            const review = findChild(item, "packageRecordingReview")
            tryCompare(review, "open", true); VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady); review.close()
            compare(writes, 0); compare(opened.length, 0)
        }
        function test_replaceRequiresExplicitAction() {
            const item = make(); item.openFile()
            const review = findChild(item, "packageRecordingReview")
            tryCompare(review, "open", true); VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady); compare(writes, 0)
            findChild(item, "packageReplace").activated()
            tryCompare(review, "open", false); compare(writes, 1); compare(opened, ["current"])
        }
        function test_failedReplaceRetainsChoice() {
            const item = make(); item.openFile()
            const review = findChild(item, "packageRecordingReview")
            tryCompare(review, "open", true); VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            DesktopApi.responses = {"/api/listen/open-book-file": {status: 500, data: {error: "Disk unavailable"}}}
            findChild(item, "packageReplace").activated()
            tryVerify(() => review.problem !== ""); verify(review.open); compare(opened.length, 0)
            findChild(item, "packageKeep").activated(); compare(opened, ["current"])
        }
        function test_capture_data() {
            return [{tag: "narrow_light", width: 412, mode: "light"}, {tag: "narrow_dark", width: 412, mode: "dark"},
                    {tag: "desktop_light", width: 1280, mode: "light"}, {tag: "desktop_dark", width: 1280, mode: "dark"}]
        }
        function test_capture(sample) {
            host.width = sample.width; Theme.mode = sample.mode
            const item = make(); item.openFile()
            tryCompare(findChild(item, "packageRecordingReview"), "open", true)
            VisualReady.render(test, host.Window.window, host, qtVisualReady)
            const target = VisualReady.grabTarget(host.Window.window, host)
            const file = Qt.resolvedUrl("../../build/p3shots/recording_" + sample.tag + ".png").toString()
                .replace(/^file:\/\/\/([A-Za-z]:)/, "$1").replace(/^file:\/\//, "")
            grabImage(target).save(file)
            verify(qtUiTree.save(file, target))
        }
    }
}
