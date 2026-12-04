import QtQuick
import QtTest
import ABook
import "../../qml" as App
import "../../qml/UiStrings.js" as S

Item {
    id: host
    width: 900; height: 600
    Text { text: "Seed banner"; color: Theme.text; font.pixelSize: 16 }
    Component {
        id: formFactory
        QtObject {
            property var draft: ({seed: null})
            property var scan: ({files: []})
            function dropSeed() { draft = {seed: null} }
        }
    }
    Component { id: bannerFactory; App.NewSeedBanner {} }
    TestCase {
        name: "SeedBannerLifecycle"
        when: windowShown
        function init() { Theme.reduceMotion = true; qtGlyphAudit.scan() }
        function cleanup() { Theme.reduceMotion = false }
        function make(seed) {
            const form = createTemporaryObject(formFactory, host, {draft: {seed: seed}})
            const banner = createTemporaryObject(bannerFactory, host, {width: host.width, form: form})
            verify(banner !== null)
            return banner
        }
        function seed() { return {part: 2, title: "Example", folder: "E:/Library/Next", carries: {}, analyzed: true} }
        function test_anEmptySeedIsSafeEvenWhileRevealIsVisible() {
            const banner = make(null), hint = findChild(banner, "newSeedFolder")
            verify(hint !== null)
            hint.visible = true
            compare(hint.text, "")
            compare(hint.hasFolder, false)
            qtGlyphAudit.scan()
        }
        function test_folderTextFollowsDataRatherThanRevealVisibility() {
            const value = seed(), banner = make(value), hint = findChild(banner, "newSeedFolder")
            compare(hint.text, S.s_continuation_hint(value.folder))
            hint.visible = false
            compare(hint.text, S.s_continuation_hint(value.folder))
            compare(hint.hasFolder, true)
            qtGlyphAudit.scan()
        }
        function test_clearingASeedKeepsTheLastTextDuringCollapse() {
            const value = seed(), banner = make(value), hint = findChild(banner, "newSeedFolder")
            const text = hint.text
            banner.form.dropSeed()
            compare(banner.seed, null)
            compare(hint.text, text)
            qtGlyphAudit.scan()
        }
    }
}
