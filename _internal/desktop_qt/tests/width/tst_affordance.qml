import QtQuick
import QtTest
import ABook
import "VisualReady.js" as VisualReady

Item {
    id: host
    width: 1024; height: 768
    Rectangle { anchors.fill: parent; color: Theme.bg }
    Component { id: voice; PlayerVoicePopover {} }
    Component { id: footer; InlineActionRow {} }
    Component { id: choices; ChoiceRow { options: [{value:"all",label:"Tất cả"},{value:"speech",label:"Chỉ lời nói"}]; value:"all" } }
    Component { id: projectTabs; StudioTabs { width: 320; counts: ({chapters: 3}) } }
    Component { id: filters; FilterRow { width: 320; options: [{value:"all",label:"Tất cả"},{value:"speech",label:"Chỉ lời nói"}]; value:"all" } }
    Component { id: asynchronous; Loader { width: 320; asynchronous: true } }
    SignalSpy { id: settingsSpy }
    TestCase {
        name: "Affordance"
        when: windowShown
        function ready() { VisualReady.render(this, host.Window.window, host, qtVisualReady) }
        function init() {
            settingsSpy.clear()
            Theme.reduceMotion = true; Nav.layers = []; Nav.uiVisible = true
            Platform.reset(); DesktopApi.reset(); Api.bind(DesktopApi, Theme)
            Api.voiceList = [{id: "device:local", name: "Google ngoại tuyến 1", provider: "device", default: true, online: false}, {id: "device:other", name: "Samsung cần mạng", provider: "device", online: true}]
            DesktopApi.responses["/api/readaloud/voices"] = {status: 200, data: Api.voiceList}
            DesktopApi.responses["POST /api/readaloud/clip"] = {status: 200, data: {url: "/media/sample.mp3", duration_ms: 4000}}
            Player.open("width", 1, 0, false); Player.pause()
        }
        function cleanup() { settingsSpy.target = null; Nav.layers = []; Theme.reduceMotion = false; Theme.mode = "auto" }
        function test_voice_data() { return [{tag: "light"}, {tag: "dark"}] }
        function test_voice(data) {
            Theme.mode = data.tag
            const sheet = createTemporaryObject(voice, host, {width: host.width, height: host.height})
            sheet.show(); tryCompare(sheet, "open", true); ready()
            const action = findChild(sheet, "playerVoiceAdd")
            verify(action); compare(action.action, true); compare(action.icon, "plus")
            const selected = findChild(sheet, "playerVoice_device:local")
            compare(selected.radio.Accessible.checked, true)
            const name = findChild(selected, "voiceName")
            const sample = findChild(selected, "voiceTry")
            selected.radio.forceActiveFocus()
            keyClick(Qt.Key_Down)
            const other = findChild(sheet, "playerVoice_device:other")
            compare(other.radio.activeFocus, true)
            keyClick(Qt.Key_Home)
            compare(selected.radio.activeFocus, true)
            compare(name.lineCount, 1)
            verify(sample.mapToItem(selected, 0, 0).x - name.mapToItem(selected, name.width, 0).x >= 12)
            compare(sample.Accessible.name, "Nghe thử Google ngoại tuyến 1")
            mouseClick(sample)
            tryCompare(selected, "playing", true)
            compare(DesktopApi.requests.filter(r => r.path === "/api/readaloud/clip").pop().body.voice, "device:local")
            mouseClick(sample)
            tryCompare(selected, "playing", false)
            settingsSpy.signalName = "settingsRequested"; settingsSpy.target = sheet
            const path = Qt.resolvedUrl("../../build/d2shots/affordance_voice_" + data.tag + ".png").toString().replace(/^file:\/\/\/([A-Za-z]:)/, "$1")
            grabImage(host).save(path); verify(qtUiTree.save(path, host))
            action.forceActiveFocus(); keyClick(Qt.Key_Return)
            compare(settingsSpy.count, 1); compare(sheet.open, false)
        }
        function test_voiceClosingCancelsLatePreview() {
            const sheet = createTemporaryObject(voice, host, {width: host.width, height: host.height})
            sheet.show(); ready()
            DesktopApi.delayed = true
            const selected = findChild(sheet, "playerVoice_device:local")
            mouseClick(findChild(selected, "voiceTry"))
            sheet.close()
            DesktopApi.finish()
            tryCompare(selected, "playing", false)
        }
        function test_footer_responds_to_pointer() {
            const action = createTemporaryObject(footer, host, {width: 320, text: "Thêm giọng"})
            settingsSpy.signalName = "clicked"; settingsSpy.target = action
            ready(); mouseClick(action); compare(settingsSpy.count, 1)
        }
        function test_initial_choice_has_a_painted_underline() {
            const row = createTemporaryObject(choices, host, {width:320})
            ready()
            const marks = row.children.filter(child => child.height === 2 && child.width > 0 && String(child.color) === String(Theme.accent))
            compare(marks.length, 1)
            verify(marks[0].visible)
        }
        function test_async_selection_has_a_painted_underline_data() {
            const rows = []
            for (const kind of ["choices", "tabs", "filters"])
                for (const mode of ["light", "dark"])
                    for (const reduced of [false, true])
                        rows.push({tag: kind + "_" + mode + "_" + reduced, kind, mode, reduced})
            return rows
        }
        function test_async_selection_has_a_painted_underline(data) {
            Theme.mode = data.mode; Theme.reduceMotion = data.reduced
            const loader = createTemporaryObject(asynchronous, host)
            loader.sourceComponent = data.kind === "choices" ? choices : data.kind === "tabs" ? projectTabs : filters
            tryCompare(loader, "status", Loader.Ready)
            const row = loader.item
            ready()
            function marks(item) {
                let result = []
                for (const child of item.children) {
                    if (child.height === 2 && child.width > 0 && String(child.color) === String(Theme.accent)) result.push(child)
                    result = result.concat(marks(child))
                }
                return result
            }
            const lines = marks(row)
            compare(lines.length, 1, "the initial selected action must paint its underline after asynchronous creation")
            const line = lines[0]
            verify(line.visible); compare(line.opacity, 1)
            compare(line.color, Theme.accent)
            verify(line.width >= 32)
            const at = line.mapToItem(host, line.width / 2, 1)
            const image = grabImage(host)
            const pixel = image.pixel(Math.round(at.x), Math.round(at.y))
            // Check the configured color exactly above, and paint against its
            // rendered background here. Software alpha composition can round
            // the final fade's channels by one even when Item.opacity is 1.
            const background = image.pixel(Math.round(at.x), Math.round(at.y) + 3)
            verify(!Qt.colorEqual(pixel, background), "the selection cue must exist in rendered pixels")
            if (data.kind === "tabs") {
                compare(line.width, findChild(row, "tab_chapters").width)
                row.tab = "cast"
                ready()
                compare(line.width, findChild(row, "tab_cast").width)
            } else {
                // Replace the delegates while retaining the selected value.
                row.options = [{value:"all",label:"Mọi chương trong cuốn sách"},{value:"speech",label:"Lời nói"}]
                ready()
                verify(line.visible); compare(line.opacity, 1)
                verify(line.width > 100, "replacement delegates must replace the underline target too")
                row.value = "speech"
                ready()
                verify(line.visible); verify(line.width >= 32); verify(line.width < 100)
            }
        }
    }
}
