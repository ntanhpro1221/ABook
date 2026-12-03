import QtQuick
import QtTest
import ABook
import "../../qml" as App

Item {
    id: host
    width: 600; height: 400
    property int deliveries: 0
    Text { text: "Lifecycle"; color: "black"; font.pixelSize: 16 }
    Component { id: activityFactory; App.UiActivity {} }
    Component { id: spyFactory; SignalSpy { signalName: "resumed" } }
    Component {
        id: reentrantActivityFactory
        App.UiActivity {
            property Item replacement: null
            property bool redirect: false
            property bool cancelResume: false
            onExposedChanged: if (exposed && redirect) { redirect = false; target = replacement }
            onRunningChanged: if (running && cancelResume) wanted = false
        }
    }
    Component { id: targetFactory; Item { width: 20; height: 20 } }
    Component { id: stackFactory; App.ScreenStack { width: 600; height: 400 } }
    Component { id: pageFactory; Item { Repeater { model: 1000; Item {} } } }
    Component { id: shieldFactory; Item { App.TapShield { anchors.fill: parent } } }
    Component { id: buttonFactory; App.Interactive {} }
    Component { id: layerFactory; App.Modal {} }
    Component { id: lazyFactory; Loader { asynchronous: true; sourceComponent: App.CastDialogs {} } }
    Component { id: popupFactory; App.LazyPopup { sourceComponent: Item { Repeater { model: 1000; Item {} } } } }
    Component { id: slideFactory; App.ContentSlide { width: 600; height: 400 } }
    Component { id: actionFactory; App.Dfix0Deferred { sourceComponent: App.EditBook {} } }
    Component { id: storageFactory; App.AdvancedStorage { width: 400 } }

    TestCase {
        name: "AsyncLifecycle"
        when: windowShown
        function init() {
            failOnWarning(/Cannot find member data|TypeError|ReferenceError|Binding loop/)
            host.deliveries = 0
            qtGlyphAudit.scan()
        }
        function test_destroyDuringRouteIncubation() {
            const stack = stackFactory.createObject(host, {roots: [pageFactory]})
            verify(stack !== null)
            stack.show(0, function() { host.deliveries++ })
            verify(stack._creating, "the test must interrupt an unfinished incubation")
            const incubator = stack._incubator
            verify(incubator !== null)
            const complete = incubator.onStatusChanged
            stack.destroy()
            wait(0) // fixed: proves absence - process deferred teardown without permitting a late callback
            compare(incubator.onStatusChanged, null, "teardown disconnects the callback")
            complete(Component.Ready) // A completion already queued before teardown is harmless too.
            gc(); gc()
            wait(30) // fixed: proves absence - no completion reaches the retired owner
            compare(host.deliveries, 0)
        }
        function test_interactiveReparentAndCollection() {
            const shield = createTemporaryObject(shieldFactory, host)
            const button = createTemporaryObject(buttonFactory, host)
            compare(button.holdsTap, false)
            button.parent = shield
            gc(); gc()
            compare(button.holdsTap, true)
            button.parent = host
            compare(button.holdsTap, false)
        }
        function test_interactiveSurvivesLostNonVisualStorage() {
            const shield = createTemporaryObject(shieldFactory, host)
            const button = createTemporaryObject(buttonFactory, host)
            // The former scan helper could lose its storage during owner
            // teardown. Native Item.layer is unrelated to the tap contract.
            for (const child of button.data)
                if (typeof child.scan === "function") qtStorage.drop(child)
            button.parent = shield
            compare(button.holdsTap, true)
        }
        function test_destroyPendingPopup() {
            const popup = popupFactory.createObject(host)
            popup.ensure(function() { host.deliveries++ })
            verify(popup.loading)
            popup.destroy()
            wait(0) // fixed: proves absence - process deferred teardown without permitting a late callback
            gc(); gc()
            wait(30) // fixed: proves absence - no completion reaches the retired owner
            compare(host.deliveries, 0)
        }
        function test_popupCompletionCannotDeliverAnUnloadedOwner() {
            const popup = createTemporaryObject(popupFactory, host)
            popup.ensure(function() { host.deliveries++; popup.active = false })
            popup.ensure(function(owner) { verify(owner !== null); host.deliveries += 10 })
            tryCompare(host, "deliveries", 1)
            compare(popup.item, null)
            compare(host.deliveries, 1)
        }
        function test_actionWrapperRetainsAWindowRootLayer() {
            const action = createTemporaryObject(actionFactory, host)
            action.invoke(function(owner) { owner.begin({id: "lazy", title: "Book", stage: "audio", chapters: [], capabilities: {}}) })
            tryCompare(action, "ready", true)
            verify(action.item.open)
            compare(action.item.parent, host.Window.window.contentItem)
            const first = action.item
            first.dismiss()
            action.invoke(function(owner) { compare(owner, first) })
            compare(action.item, first)
        }
        function test_destroyPendingActionWrapper() {
            const action = actionFactory.createObject(host)
            action.invoke(function() { host.deliveries++ })
            verify(action.loading)
            action.destroy()
            wait(0) // fixed: proves absence - process deferred teardown without permitting a late callback
            gc(); gc()
            wait(30) // fixed: proves absence - no completion reaches the retired owner
            compare(host.deliveries, 0)
        }
        function test_asyncWrappersAnchorTheirState() {
            wait(0) // fixed: proves absence - process deferred teardown without permitting a late callback
            const before = Keep.count()
            const action = actionFactory.createObject(host)
            const popup = popupFactory.createObject(host)
            verify(Keep.holds(action), "the action wrapper retains its own state after the layer leaves")
            verify(Keep.holds(popup), "the popup wrapper retains its own state after the layer leaves")
            compare(Keep.count(), before + 2)
            gc(); gc()
            action.destroy(); popup.destroy()
            tryVerify(function() { return Keep.count() === before })
        }
        function test_storagePollUsesTheActivityContract() {
            DesktopApi.reset()
            Api.bind(DesktopApi, Theme)
            DesktopApi.responses = {"GET /api/readaloud/cache": {status: 200, data: {book: 0, total: 100}}}
            const storage = createTemporaryObject(storageFactory, host)
            tryVerify(function() { return storage.usage !== null && storage.visible })
            const poll = findChild(storage, "storagePoll")
            verify(poll !== null)
            tryCompare(poll, "running", true)
            storage.visible = false
            compare(poll.running, false)
        }
        function test_destroyDuringCompositeReadback() {
            const source = createTemporaryObject(targetFactory, host)
            const slide = slideFactory.createObject(host, {sourceItem: source})
            host.Window.window.update()
            waitForRendering(host)
            slide.change(function() { host.deliveries++ }, false)
            verify(slide.capturing)
            slide.destroy()
            wait(0) // fixed: proves absence - process deferred teardown without permitting a late callback
            gc(); gc()
            wait(30) // fixed: proves absence - no completion reaches the retired owner
            compare(host.deliveries, 0)
        }
        function test_nativeActivitySurvivesStorageAndTargetTeardown() {
            const container = createTemporaryObject(targetFactory, host)
            let target = targetFactory.createObject(container)
            const activity = createTemporaryObject(activityFactory, host, {target: target})
            tryCompare(activity, "running", true)
            const resumed = createTemporaryObject(spyFactory, host, {target: activity})
            qtStorage.drop(activity)
            verify(!qtStorage.has(activity))
            container.opacity = 0
            compare(activity.exposed, false)
            compare(activity.running, false)
            container.opacity = 1
            compare(activity.running, true)
            compare(resumed.count, 1)
            activity.still = true
            compare(activity.running, false)
            activity.still = false
            activity.wanted = false
            compare(activity.running, false)
            activity.wanted = true
            compare(activity.running, true)
            target.destroy(); target = null
            tryCompare(activity, "target", null)
            compare(activity.running, false)
        }
        function test_activitySignalCanReplaceItsTarget() {
            const visible = createTemporaryObject(targetFactory, host)
            const hidden = createTemporaryObject(targetFactory, host, {visible: false})
            const activity = createTemporaryObject(reentrantActivityFactory, host)
            activity.replacement = hidden
            activity.redirect = true
            activity.target = visible
            compare(activity.target, hidden)
            compare(activity.exposed, false)
            compare(activity.running, false)
        }
        function test_activitySignalCanCancelAResume() {
            const target = createTemporaryObject(targetFactory, host)
            const activity = createTemporaryObject(reentrantActivityFactory, host, {target: target, wanted: false})
            const resumed = createTemporaryObject(spyFactory, host, {target: activity})
            activity.cancelResume = true
            activity.wanted = true
            compare(activity.running, false)
            compare(resumed.count, 0)
        }
        function test_layerRejectsCreatorReparent() {
            const holder = createTemporaryObject(targetFactory, host)
            const layer = createTemporaryObject(layerFactory, holder)
            const scene = host.Window.window.contentItem
            compare(layer.parent, scene)
            compare(layer.owner, holder)
            layer.parent = holder
            compare(layer.parent, scene, "a creator cannot put a window layer back under its declaration")
            compare(layer.owner, holder)
        }
        function test_asyncCastDialogsAtWindowRoot() {
            const loader = createTemporaryObject(lazyFactory, host)
            tryCompare(loader, "status", Loader.Ready)
            const scene = host.Window.window.contentItem
            const layers = scene.children.filter(child => child.windowLayer === true && child.owner === loader.item)
            compare(layers.length, 5, "every cast dialog is hosted by the window; declared children="
                + loader.item.children.map(child => String(child) + " parent=" + String(child.parent)
                    + " owner=" + String(child.owner) + " scene=" + String(child.scene)
                    + " window=" + String(child.Window.window)).join("; "))
            for (const layer of layers) compare(layer.parent, scene)
        }
        function test_layerFollowsADeclarationThatJoinsTheWindowLater() {
            const holder = targetFactory.createObject(null)
            const layer = layerFactory.createObject(holder)
            compare(layer.parent, holder)
            holder.parent = host
            compare(layer.parent, host.Window.window.contentItem)
            compare(layer.owner, holder)
            holder.destroy()
            wait(0) // fixed: proves absence - retire the declaration before collecting its wrapper
            gc(); gc()
        }
        function test_windowLayerSurvivesLostMemberStorage() {
            const holder = createTemporaryObject(targetFactory, host)
            const layer = createTemporaryObject(layerFactory, holder)
            const scene = host.Window.window.contentItem
            qtStorage.drop(layer)
            layer.parent = holder
            compare(layer.parent, scene)
            compare(layer.owner, holder)
        }
    }
}
