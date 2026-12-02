import QtQuick
import QtTest
import ABook
import "../../../qml" as App

Item {
    id: host
    width: 1000; height: 700
    Item { id: anchor; x: 450; y: 280; width: 40; height: 40 }
    Component { id: pageFactory; Rectangle { color: "#456789" } }
    Component { id: stackFactory; App.ScreenStack { width: 1000; height: 700; roots: [pageFactory, pageFactory, pageFactory, pageFactory] } }
    Component { id: modalFactory; Modal { title: "Fixture"; Rectangle { width: 200; height: 100 } } }
    Component { id: popFactory; Popover { id: popup; anchorItem: anchor; property real bodyHeight: 100; Rectangle { width: 220; height: popup.bodyHeight } } }
    Component { id: popupFactory; LazyPopup { sourceComponent: Modal { property int retained: 0 } } }
    Component { id: buttonFactory; Button { text: "Action" } }
    Component { id: iconFactory; StateIcon { name: "play"; size: 40 } }
    Component { id: vuFactory; Item { width: 100; height: 100; property alias vu: vu; Vu { id: vu } } }
    Component { id: windowFactory; Window { x: 100; y: 100; width: 1000; height: 700 } }
    Component { id: modeFactory; WindowMode { loaded: true; pinned: false } }
    Component { id: tabsFactory; PageSwitch { labels: ["First", "Second"]; onPicked: value => index = value } }
    Component { id: switchFactory; Switch { onToggled: value => checked = value } }
    Component { id: markFactory; ImportBox { onToggled: value => checked = value } }
    Component { id: spyFactory; SignalSpy {} }
    Component {
        id: contentSlideFactory
        Item {
            width: 400; height: 300
            property alias slide: slide
            property int route: 0
            Rectangle { id: source; anchors.fill: parent; color: parent.route === 0 ? "#456789" : "#987654" }
            App.ContentSlide { id: slide; anchors.fill: parent; sourceItem: source }
        }
    }
    TestCase {
        name: "G0Foundation"
        when: windowShown
        function init() { Theme.reduceMotion = false; Nav.layers = []; Platform.reset() }
        function cleanup() { qtAnimationClock.end(); Theme.reduceMotion = false; Nav.layers = [] }
        function test_modalExitAndReopenGeneration() {
            const modal = createTemporaryObject(modalFactory, host)
            const closed = createTemporaryObject(spyFactory, host, {target: modal, signalName: "closed"})
            const exited = createTemporaryObject(spyFactory, host, {target: modal, signalName: "exitFinished"})
            compare(exited.count, 0)
            modal.show(); tryCompare(modal, "shown", 1)
            modal.close()
            compare(closed.count, 1); verify(modal.contentAlive); compare(exited.count, 0)
            modal.show()
            tryCompare(modal, "shown", 1)
            compare(exited.count, 0)
            modal.close(); tryCompare(modal, "contentAlive", false)
            compare(exited.count, 1)
            modal.close(); compare(closed.count, 2); compare(exited.count, 1)
        }
        function test_reducedModalHasNoGeometryTween() {
            Theme.reduceMotion = true
            const modal = createTemporaryObject(modalFactory, host)
            const panel = findChild(modal, "modalPanel")
            qtAnimationClock.begin()
            modal.show(); qtAnimationClock.step(1)
            const y = panel.y
            for (let i=0; i<8; ++i) { qtAnimationClock.step(16); compare(panel.y, y); compare(panel.scale, 1); verify(modal.shown >= 0 && modal.shown <= 1) }
            compare(modal.shown, 1)
            modal.close(); qtAnimationClock.step(1); qtAnimationClock.step(120); compare(modal.shown, 0)
        }
        function test_popoverRelayoutAndStaleGuard() {
            const popup = createTemporaryObject(popFactory, host)
            popup.show(); tryCompare(popup, "shown", 1)
            const panel = findChild(popup, "popoverPanel")
            const y = panel.y, height = panel.height, side = popup.below
            popup.bodyHeight = 470
            fuzzyCompare(panel.y, y, 1); fuzzyCompare(panel.height, height, 1)
            compare(popup.below, side)
            tryVerify(() => panel.height > height)
            tryVerify(() => panel.y >= 8 && panel.y + panel.height <= host.height - 8 + 1)
            let accepted = null
            popup.closeGuard = done => { accepted = done }
            popup.close(); verify(popup.open)
            popup.dismiss(); popup.show()
            accepted(); verify(popup.open, "a guard reply from the old lifetime cannot close a reopened owner")
            popup.dismiss(); tryCompare(popup, "contentAlive", false)
        }
        function test_lazyIntentsCancelAndRetain() {
            const popup = createTemporaryObject(popupFactory, host)
            let called = 0
            popup.ensure(owner => { ++called; owner.retained = 9 })
            popup.show(); popup.dismiss()
            tryCompare(popup, "ready", true)
            compare(called, 0); compare(popup.open, false)
            popup.show(); verify(popup.open)
            const owner = popup.item
            owner.retained = 7
            tryCompare(owner, "shown", 1)
            popup.close(); verify(popup.contentAlive)
            tryCompare(popup, "contentAlive", false)
            popup.toggle(); compare(popup.item, owner); compare(owner.retained, 7)
            tryCompare(owner, "shown", 1)
            owner.dismiss()
            tryCompare(popup, "contentAlive", false)
        }
        function test_stackDirectionsAndStaleCreation() {
            const stack = createTemporaryObject(stackFactory, host)
            const ranks = [0,3,1,2]
            for (let a=0; a<4; ++a) for (let b=0; b<4; ++b) if (a !== b)
                compare(stack.sectionDirection(ranks[a], ranks[b]), b > a ? "peerDown" : "peerUp")
            let stale = 0, current = 0
            stack.show(0, () => ++stale)
            stack.show(3, () => ++current)
            tryCompare(stack, "busy", false, 5000)
            compare(stack.current, 3); compare(current, 1)
            // Tiny components may complete synchronously; neither outcome can
            // present route 0 after route 3 or deliver its callback twice.
            verify(stale <= 1); compare(stack.livePages <= 2, true)
        }
        function test_failedComponentKeepsTheReadyScene() {
            const stack = createTemporaryObject(stackFactory, host)
            stack.show(0); tryCompare(stack, "busy", false)
            const original = stack.topPage(0)
            const errors = createTemporaryObject(spyFactory, host, {target: stack, signalName: "failed"})
            const invalid = Qt.createComponent("file:///abook-g0-intentionally-missing-component.qml")
            compare(invalid.status, Component.Error)
            stack.push(invalid)
            compare(errors.count, 1)
            compare(stack.loading, false)
            compare(stack.topPage(0), original)
            compare(stack.depth, 1)
            verify(stack.ready)
            invalid.destroy()
        }
        function test_interruptionDoesNotCompleteVisibleScene() {
            const stack = createTemporaryObject(stackFactory, host)
            stack.show(0); tryCompare(stack, "busy", false)
            stack.show(1); tryCompare(stack, "loading", false)
            qtAnimationClock.begin(); qtAnimationClock.step(64)
            verify(stack.animating)
            const incoming = stack._in, outgoing = stack._out
            const x = incoming.dx, y = incoming.dy, opacity = incoming.opacity
            const oldY = outgoing.dy
            stack.show(2)
            compare(incoming.dx, x); compare(incoming.dy, y); compare(incoming.opacity, opacity); compare(outgoing.dy, oldY)
            qtAnimationClock.end()
            tryCompare(stack, "busy", false, 5000); compare(stack.current, 2)
            compare(stack._top(2).dy, 0)
        }
        function test_innerContentSlideCoalescesWithoutBoundaryJump() {
            const box = createTemporaryObject(contentSlideFactory, host)
            verify(waitForRendering(box))
            qtAnimationClock.begin()
            box.slide.change(() => { box.route = 1 }, false)
            verify(qtAnimationClock.advanceUntil(() => box.slide.phase > 0 && box.slide.phase < 1, 1000))
            const phase = box.slide.phase, image = box.slide.image
            box.slide.change(() => { box.route = 2 }, true)
            compare(box.slide.phase, phase); compare(box.slide.image, image)
            box.slide.change(() => { box.route = 3 }, false)
            compare(box.slide.phase, phase); compare(box.slide.image, image)
            verify(qtAnimationClock.advanceUntil(() => box.route === 3 && !box.slide.running, 1500))
            compare(box.slide.image, null)
        }
        function test_busyLayoutNeverMovesText() {
            const button = createTemporaryObject(buttonFactory, host)
            const label = button.children.find(item => item.text === "Action")
            verify(label)
            const x = label.x, width = button.implicitWidth
            for (const state of [true,false,true,false]) {
                button.busy = state
                compare(label.x, x); compare(button.implicitWidth, width)
            }
            button.ownedRequest = 17; compare(label.x, x); compare(button.implicitWidth, width)
            button.ownedRequest = 0; compare(label.x, x)
        }
        function test_iconInterruptPreservesPaintedWeightsAndBounds() {
            const icon = createTemporaryObject(iconFactory, host)
            qtAnimationClock.begin()
            icon.name = "pause"; qtAnimationClock.step(1); qtAnimationClock.step(80)
            const before = icon.painted()
            icon.name = "square"
            const after = icon.painted()
            compare(after.length, before.length)
            for (let i=0; i<before.length; ++i) { compare(after[i].name, before[i].name); fuzzyCompare(after[i].weight, before[i].weight, .00001); fuzzyCompare(after[i].zoom, before[i].zoom, .00001) }
            for (let i=0; i<100; ++i) { qtAnimationClock.step(1); icon.name = ["play","pause","square"][i%3]; verify(icon.contributions.length <= 32) }
            verify(qtAnimationClock.advanceUntil(() => icon.contributions.length === 0 && icon.displayed === icon.name, 400))
        }
        function test_activityTracksAncestorOpacityAndWanted() {
            const box = createTemporaryObject(vuFactory, host)
            tryVerify(() => box.vu.phase > 0)
            box.opacity = 0; wait(50)
            const phase = box.vu.phase; wait(60); compare(box.vu.phase, phase)
            box.opacity = 1; tryVerify(() => box.vu.phase !== phase)
            box.vu.wanted = false; wait(50)
            const stopped = box.vu.phase; wait(60); compare(box.vu.phase, stopped)
        }
        function test_windowModeReversalUsesCurrentClock() {
            const window = createTemporaryObject(windowFactory, host)
            const mode = createTemporaryObject(modeFactory, host, {window: window})
            const full = mode.fullRect
            qtAnimationClock.begin()
            mode.enter(); qtAnimationClock.step(1); qtAnimationClock.step(80)
            verify(mode.miniOpacity > 0 && mode.miniOpacity < 1)
            fuzzyCompare(mode.fullOpacity + mode.miniOpacity, 1, .00001)
            const rect = Qt.rect(window.x,window.y,window.width,window.height), alpha = mode.miniOpacity
            mode.expand()
            compare(window.x, rect.x); compare(window.y, rect.y); compare(window.width, rect.width); compare(window.height, rect.height)
            fuzzyCompare(mode.miniOpacity, alpha, .00001)
            compare(mode.fullRect, full)
            qtAnimationClock.step(1); qtAnimationClock.step(220); compare(mode.miniOpacity, 0); compare(mode.fullOpacity, 1)
        }
        function test_underlinedTabsAndHitAreas() {
            const tabs = createTemporaryObject(tabsFactory, host)
            const tab = tabs.children.find(item => item.text === "First")
            verify(tab); tab.forceActiveFocus(); keyClick(Qt.Key_Right); compare(tabs.index, 1)
            Theme.reduceMotion = true
            tabs.index = 0
            const geometries = tabs.children.filter(item => item.text !== undefined).map(item => [item.x,item.width])
            tabs.index = 1
            compare(tabs.children.filter(item => item.text !== undefined).map(item => [item.x,item.width]), geometries)
            const toggle = createTemporaryObject(switchFactory, host, {x: 50,y: 60})
            compare(toggle.height, 32); mouseClick(toggle, 22, 1); compare(toggle.checked, true)
            const mark = createTemporaryObject(markFactory, host, {x: 120,y: 60})
            compare(mark.width, 32); mouseClick(mark, 1, 1); compare(mark.checked, true)
            Platform.keyboardNav = true
            toggle.forceActiveFocus(); verify(toggle.activeFocus)
        }
    }
}
