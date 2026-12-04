import QtQuick
import QtTest
import ABook
import "../../qml" as App
import "../../qml/UiStrings.js" as S

Item {
    id: host
    width: 1000; height: 900
    Text { text: "Deferred editor"; color: Theme.text; font.pixelSize: 16 }
    Component { id: editor; App.EditBook {} }
    Component {
        id: fakePicker
        Item {
            visible: false
            property int openings: 0
            property url selectedFile: ""
            signal accepted()
            signal rejected()
            Repeater { model: 1000; Item {} }
            function open() { ++openings; visible = true }
            function close() { visible = false }
        }
    }
    Component { id: picker; DeferredFileDialog { sourceComponent: fakePicker } }
    Component { id: acceptance; SignalSpy { signalName: "accepted" } }

    TestCase {
        name: "EditBookDeferred"
        when: windowShown

        function init() {
            DesktopApi.reset()
            Api.bind(DesktopApi, Theme)
            Api.loaded = true
            Api.notice = ""
            Api.preferences = {theme: "system"}
            Nav.layers = []
            Theme.reduceMotion = true
            DesktopApi.responses["GET /api/books/audio/music"] = {status: 200, data: {hasMusic: false, cues: []}}
            qtGlyphAudit.scan()
        }
        function cleanup() { Nav.layers = []; Theme.reduceMotion = false }
        function audio() { return {id: "audio", title: "Audio", stage: "audio", chapters: [], capabilities: {workshop: false}} }
        function studio() {
            return {id: "studio", title: "Studio", stage: "audio", capabilities: {workshop: true}, chapters: [{id: 1}, {id: 2}]}
        }
        function buttons(item, text, found) {
            found = found || []
            if (!item) return found
            if (item.text === text && typeof item.activated === "function") found.push(item)
            for (const child of item.children || []) buttons(child, text, found)
            return found
        }
        function make() {
            const dialog = createTemporaryObject(editor, host, {width: host.width, height: host.height})
            verify(dialog !== null)
            return dialog
        }
        function test_listeningOnlyBookNeverConstructsStudioVolumeControls() {
            const dialog = make()
            dialog.begin(audio())
            compare(buttons(dialog, S.s_volume_add).length, 0)
            verify(dialog.open)
            qtGlyphAudit.scan()
        }
        function test_nativePickerStaysColdUntilThePickAction() {
            const dialog = make()
            dialog.begin(audio())
            const native = findChild(dialog, "editImagePicker")
            verify(native !== null)
            compare(native.active, false)
            compare(native.item, null)
        }
        function test_cancelledPickerNeverOpensLateAndAReadyPickerIsReused() {
            const native = createTemporaryObject(picker, host)
            const accepted = createTemporaryObject(acceptance, host, {target: native})
            verify(native !== null && accepted !== null)
            compare(native.active, false)
            compare(native.item, null)
            Later.incubate(native)
            native.open()
            verify(native.loading)
            native.close()
            tryCompare(native, "ready", true)
            const first = native.item
            compare(first.openings, 0)
            compare(first.visible, false)
            first.accepted()
            compare(accepted.count, 0)
            native.open()
            compare(native.item, first)
            compare(first.openings, 1)
            compare(first.visible, true)
            first.selectedFile = "file:///selection.png"
            first.accepted()
            compare(accepted.count, 1)
            compare(String(native.selectedFile), "file:///selection.png")
            first.accepted()
            compare(accepted.count, 1)
            native.close()
            compare(first.visible, false)
            native.open()
            compare(native.item, first)
            compare(first.openings, 2)
        }
        function test_studioDraftSurvivesClosingAndRetiresWhenTheBookChanges() {
            const dialog = make(), book = studio()
            dialog.begin(book)
            compare(buttons(dialog, S.s_volume_add).length, 1)
            const add = buttons(dialog, S.s_volume_add)[0]
            let draft = add
            while (draft && !(Array.isArray(draft.rows) && typeof draft.change === "function")) draft = draft.parent
            verify(draft !== null)
            draft.change(draft.rows[0].id, "title", "Draft")
            dialog.dismiss()
            dialog.begin(book)
            compare(buttons(dialog, S.s_volume_add)[0], add)
            compare(draft.rows[0].title, "Draft")
            dialog.begin(audio())
            tryVerify(function() { return buttons(dialog, S.s_volume_add).length === 0 })
            verify(dialog.open)
            qtGlyphAudit.scan()
        }
    }
}
