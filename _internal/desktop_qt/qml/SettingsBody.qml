import QtQuick
import ABook

Item {
    id: root
    property string group: ""
    signal studioRequested()
    property string previous: ""
    property string requested: group
    property int front: 0
    property bool swapping: false
    property real phase: 0
    readonly property Item page: front === 0 ? first.item : second.item
    readonly property bool loading: (front === 0 ? second : first).status === Loader.Loading
    readonly property bool ready: page !== null
    implicitHeight: Math.max(first.item ? first.item.implicitHeight : 0, second.item ? second.item.implicitHeight : 0)
    height: implicitHeight
    function component(key) { return ({voice: voice, listen: listen, sleep: sleep, look: look, devices: devices, studio: studio, advanced: advanced})[key] || null }
    function request() {
        requested = group
        if (swapping || loading || requested === previous) return
        const incoming = front === 0 ? second : first
        incoming.route = requested
        incoming.sourceComponent = component(requested)
        incoming.active = incoming.sourceComponent !== null
        if (incoming.active) Later.incubate(incoming)
    }
    function arrived(loader) {
        if (loader.route !== group) { loader.active = false; loader.sourceComponent = null; Later.call(root, root.request); return }
        swapping = true
        phase = 0
        transition.start()
    }
    onGroupChanged: request()
    Component.onCompleted: request()
    NumberAnimation {
        id: transition
        target: root; property: "phase"; to: 1
        duration: Theme.reduceMotion ? Math.min(120, Theme.motionReduced) : Theme.motionMedium
        easing.type: Easing.OutCubic
        onFinished: {
            const old = root.front === 0 ? first : second
            root.front = 1 - root.front
            root.previous = root.front === 0 ? first.route : second.route
            old.active = false
            old.sourceComponent = null
            root.swapping = false
            root.phase = 0
            Later.call(root, root.request)
        }
    }
    Loader {
        id: first
        property string route: ""
        width: root.width
        asynchronous: true; active: false
        onStatusChanged: if (status === Loader.Loading) Later.incubate(first)
        opacity: root.swapping ? (root.front === 0 ? 1 - root.phase : root.phase) : (root.front === 0 ? 1 : 0)
        onLoaded: root.arrived(first)
    }
    Loader {
        id: second
        property string route: ""
        width: root.width
        asynchronous: true; active: false
        onStatusChanged: if (status === Loader.Loading) Later.incubate(second)
        opacity: root.swapping ? (root.front === 1 ? 1 - root.phase : root.phase) : (root.front === 1 ? 1 : 0)
        onLoaded: root.arrived(second)
    }
    Component { id: voice; SettingsVoice {} }
    Component { id: listen; SettingsListen {} }
    Component { id: sleep; SettingsSleep {} }
    Component { id: look; SettingsLook {} }
    Component { id: devices; SettingsDevices {} }
    Component { id: studio; SettingsStudio { onStudioRequested: root.studioRequested() } }
    Component { id: advanced; SettingsAdvanced {} }
}
