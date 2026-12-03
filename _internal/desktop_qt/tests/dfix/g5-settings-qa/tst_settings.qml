import QtQuick
import QtTest
import "../../width/VisualReady.js" as VisualReady
import ABook

Item {
    id: host
    width: 1280; height: 800
    Rectangle { anchors.fill: parent; color: Theme.bg }
    Component { id: providerFactory; ProviderKey {} }
    Component { id: settingsFactory; SettingsScreen {} }
    Component { id: aboutFactory; AdvancedAbout {} }
    Component { id: ownerFactory; QtObject { property var aboutToDestroy: null; Component.onDestruction: if (aboutToDestroy) aboutToDestroy() } }
    Component { id: popoverFactory; Popover { id: popup; property int activations: 0; Button { objectName: "unanchoredAction"; width: 200; text: "Fixture action"; onClicked: popup.activations++ } } }
    Component { id: switchFactory; Switch { property int calls: 0; label: "Fixture"; onToggled: value => { calls++; checked = value } } }
    TestCase {
        name: "G5Settings"
        when: windowShown
        function init() {
            DesktopApi.reset(); Platform.reset(); Platform.keyboardNav = true
            Api.bind(DesktopApi, Theme); Api.loaded = true
            Api.preferences = {theme: "light", sleepSchedule: null}
            Api.info = {version: "fixture", dialogs: true, studio: {installed: true}}
            Nav.layers = []; Theme.reduceMotion = false
        }
        function cleanup() { Nav.layers = []; Theme.mode = "auto" }
        function test_provider_data() {
            const rows = []
            for (const mode of ["light", "dark"])
                for (const width of [280, 360, 500, 640, 760, 1180])
                    for (const saved of [false, true])
                        rows.push({tag: mode+"-"+width+"-"+saved, mode: mode, width: width, saved: saved})
            return rows
        }
        function test_provider(d) {
            Theme.mode = d.mode
            const item = createTemporaryObject(providerFactory, host, {width: d.width, open: true,
                info: {id: "azure", name: "Azure Speech", hasKey: d.saved, masked: "••••abcd", region: "", limits: {region: true, free: "Fixture", timings: "exact"}}})
            verify(item !== null)
            VisualReady.waitForSettledFrame(this, host.Window.window, item, qtVisualReady)
            const region = findChild(item, "regionInput")
            verify(region !== null)
            let placeholders = 0
            function visit(node) {
                if (node.text === region.placeholderText && node.truncated !== undefined) {
                    placeholders++
                    compare(node.truncated, false, "The complete Azure placeholder must remain visible")
                }
                for (const child of node.children || []) visit(child)
            }
            visit(region); verify(placeholders > 0, "Observe the SDK's actual placeholder")
            const secret = findChild(item, "keyInput")
            function noElide(node) {
                if (node.visible && node.truncated !== undefined) compare(node.truncated, false)
                for (const child of node.children || []) noElide(child)
            }
            noElide(secret)
            const hint = findChild(item, "savedKeyHint")
            compare(hint.visible, d.saved)
            if (d.saved) verify(hint.paintedWidth <= hint.width + 1 && hint.paintedHeight <= hint.height + 1)
            compare(region.background.border.color, Theme.controlLine)
            compare(region.background.border.width, 2)
            region.forceActiveFocus(Qt.TabFocusReason)
            tryCompare(region, "activeFocus", true)
            item.width = Math.max(280, d.width - 40)
            VisualReady.waitForSettledFrame(this, host.Window.window, item, qtVisualReady); compare(region.activeFocus, true)
            compare(region.background.border.color, Theme.focus)
        }
        function test_switchEdges() {
            const item = createTemporaryObject(switchFactory, host)
            verify(item.width >= 32 && item.height >= 32)
            mouseClick(item, item.width/2, 1); compare(item.calls, 1)
            mouseClick(item, item.width/2, item.height-1); compare(item.calls, 2)
            item.forceActiveFocus(Qt.TabFocusReason); keyClick(Qt.Key_Space); compare(item.calls, 3)
        }
        function test_settingsSourceLinkHitArea() {
            const item = createTemporaryObject(aboutFactory, host, {width: 280})
            const link = findChild(item, "aboutSourceLink")
            verify(link !== null && link.width >= 32 && link.height >= 32)
            link.forceActiveFocus(Qt.TabFocusReason); tryCompare(link, "activeFocus", true)
            item.width = 200; VisualReady.waitForSettledFrame(this, host.Window.window, item, qtVisualReady); compare(link.activeFocus, true)
        }
        function test_asyncSettingsChoicesKeepTheirMeasuredWidth() {
            const page = createTemporaryObject(settingsFactory, host, {width: 560, height: 800, active: "look"})
            tryCompare(page, "contentReady", true, 15000)
            const rows = []
            function visit(item) {
                if (typeof item.step === "function" && item.options !== undefined && item.currentIndex !== undefined) rows.push(item)
                for (const child of item.children || []) visit(child)
            }
            visit(page.contentPage); compare(rows.length, 2)
            for (const row of rows) {
                verify(row.width > 0 && row.implicitWidth > 0)
                function targets(item) {
                    if (item.modelData !== undefined && item.selected !== undefined && item.activeFocusOnTab !== undefined)
                        verify(item.width >= 32 && item.height >= 32, "Choice hit area must survive asynchronous creation")
                    if (item.paintedWidth !== undefined) verify(item.paintedWidth <= item.width + 1)
                    for (const child of item.children || []) targets(child)
                }
                targets(row)
            }
        }
        function test_unanchoredPopoverRetainsUsableContent() {
            const popup = createTemporaryObject(popoverFactory, host)
            popup.show(); tryVerify(() => popup.shown === 1)
            const panel = findChild(popup, "popoverPanel")
            verify(panel.height > 24 && panel.width > 0)
            const action = findChild(popup, "unanchoredAction")
            mouseClick(action); compare(popup.activations, 1)
            popup.close(); tryVerify(() => popup.shown === 0)
        }
        function test_sharedIoFixtureDefersSnapshotsAndCancelsOwners() {
            let calls = 0, data = ""
            DesktopApi.clipboard = "first"
            DesktopApi.clipboardImageAsync(result => { calls++; data = result.data }, host)
            DesktopApi.clipboard = "second"
            compare(calls, 0)
            tryVerify(() => calls === 1); compare(data, "first")
            const cancelled = DesktopApi.clipboardImageAsync(() => calls++, host)
            DesktopApi.cancelIo(cancelled)
            let gone = false, ownerCalls = 0, deliveredAfterDestruction = false
            const owner = createTemporaryObject(ownerFactory, host, {aboutToDestroy: () => gone = true})
            DesktopApi.clipboardImageAsync(() => { ownerCalls++; deliveredAfterDestruction = gone }, owner)
            // destroy() queues deletion. A callback before physical destruction
            // is valid; a callback after the destruction signal is not.
            owner.destroy(); tryVerify(() => gone); compare(calls, 1)
            compare(deliveredAfterDestruction, false); verify(ownerCalls <= 1)
            compare(Object.keys(DesktopApi.ioJobs).length, 0)
        }
        function test_latestSettingsGroupReady() {
            const page = createTemporaryObject(settingsFactory, host, {width: 1280, height: 800})
            verify(page !== null)
            tryCompare(page, "contentReady", true, 10000)
            for (const group of ["sleep", "look", "listen", "sleep", "advanced"])
                page.active = group
            tryCompare(page, "contentReady", true, 15000)
            compare(page.shown, "advanced")
            verify(page.contentPage !== null)
            page.active = "sleep"
            tryCompare(page, "shown", "sleep", 10000)
            tryCompare(page, "contentReady", true, 10000)
            verify(findChild(page.contentPage, "sleepExtendPicker") !== null)
        }
    }
}
