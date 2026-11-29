import QtQuick
import QtTest
import ABook
import "../../qml" as App

Item {
    id: host
    width: 360
    height: 240
    Component {
        id: coverFactory
        App.StartupCover {
            width: host.width
            height: host.height
            logoSource: Qt.resolvedUrl("../../../ui/public/glyph-512.png")
        }
    }
    TestCase {
        name: "StartupBackground"
        when: windowShown
        function cleanup() { qtAnimationClock.end(); Theme.reduceMotion = false; Theme.mode = "auto" }

        function test_waitsForActualFirstContentOrError_data() {
            return [
                {tag: "preferencesErrorBeforeLibrary", args: [false, false, false, false, true], expected: false},
                {tag: "libraryBeforePreferences", args: [false, true, false, false, false], expected: false},
                {tag: "content", args: [false, true, false, true, false], expected: true},
                {tag: "preferencesError", args: [false, true, false, false, true], expected: true},
                {tag: "backendError", args: [true, false, false, false, false], expected: true},
                {tag: "libraryError", args: [false, false, true, false, false], expected: true}
            ]
        }
        function test_waitsForActualFirstContentOrError(data) {
            const cover = createTemporaryObject(coverFactory, host)
            compare(cover.canReveal.apply(cover, data.args), data.expected)
        }

        function test_iconBackgroundInBothThemes_data() {
            return [{tag: "light", theme: "light"}, {tag: "dark", theme: "dark"}]
        }
        function test_iconBackgroundInBothThemes(data) {
            Theme.mode = data.theme
            const cover = createTemporaryObject(coverFactory, host)
            compare(cover.color, Theme.iconBackground)
            host.Window.window.update()
            verify(waitForRendering(cover))
            const image = grabImage(cover)
            for (const point of [[0, 0], [359, 239], [100, 40], [259, 199]]) {
                compare(image.red(point[0], point[1]), Math.round(Theme.iconBackground.r * 255))
                compare(image.green(point[0], point[1]), Math.round(Theme.iconBackground.g * 255))
                compare(image.blue(point[0], point[1]), Math.round(Theme.iconBackground.b * 255))
            }
            compare(cover.opacity, 1)
            verify(cover.visible)
        }

        function test_exitAlwaysFades_data() {
            return [{tag: "normal", reduced: false}, {tag: "reduced", reduced: true}]
        }
        function test_exitAlwaysFades(data) {
            Theme.reduceMotion = data.reduced
            const cover = createTemporaryObject(coverFactory, host)
            qtAnimationClock.begin()
            cover.ready = true
            verify(qtAnimationClock.advanceUntil(() => cover.opacity < 1 && cover.opacity > 0, 1000))
            verify(cover.revealing)
            verify(cover.visible)
            qtAnimationClock.end()
            tryCompare(cover, "visible", false, 1500)
            compare(cover.opacity, 0)
            cover.ready = false
            cover.ready = true
            // Both the queued reveal request and this barrier run on the next turn.
            let revealRequestDelivered = false
            Qt.callLater(() => revealRequestDelivered = true)
            tryVerify(() => revealRequestDelivered)
            compare(cover.opacity, 0)
            verify(!cover.visible)
        }
    }
}
