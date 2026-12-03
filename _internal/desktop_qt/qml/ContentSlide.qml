import QtQuick
import ABook

// One clock for immutable outgoing pixels and the incoming live page.
// The source stays painted until grabToImage completes; no exit-only interval.
Item {
    id: root
    property Item sourceItem: null
    property real phase: 1
    property int direction: 1
    property var image: null
    property rect from: Qt.rect(0, 0, 0, 0)
    property var pending: null
    property int generation: 0
    property bool capturing: false
    property bool disposing: false
    property var queuedApply: null
    property bool queuedBackwards: false
    readonly property bool running: capturing || movement.running
    readonly property real incomingShift: Theme.reduceMotion ? 0 : direction * width * (1 - phase)
    clip: true
    z: 90
    onVisibleChanged: if (!visible) complete()
    Component.onDestruction: {
        disposing = true
        ++generation
        pending = null; queuedApply = null
        if (image) Later.releaseGrab(image)
    }

    function _setImage(next) {
        const previous = image
        if (next) Later.ownGrab(root, next)
        image = next
        if (previous) Later.releaseGrab(previous)
    }

    function complete() {
        generation++
        movement.stop()
        const apply = queuedApply || pending
        queuedApply = null; pending = null
        if (apply) apply()
        capturing = false; phase = 1; _setImage(null)
    }
    function change(apply, backwards) {
        pending = apply
        queuedBackwards = Boolean(backwards)
        if (capturing) return
        if (movement.running) movement.pause()
        // Capture the common visual parent, including the outgoing image and
        // translated incoming surface. Capturing sourceItem alone drops part
        // of an interrupted composite. The root clips the parent's rectangle.
        const source = sourceItem ? root.parent : null
        if (!source || source.width <= 0 || source.height <= 0) {
            pending = null
            movement.stop(); phase = 1; _setImage(null)
            apply()
            return
        }
        const at = source.mapToItem(root, 0, 0)
        const nextFrom = Qt.rect(at.x, at.y, source.width, source.height)
        capturing = true
        const mine = ++generation
        const started = source.grabToImage(function(result) {
            if (!root || root.disposing || mine !== root.generation) { Later.releaseGrab(result); return }
            movement.stop()
            root.direction = root.queuedBackwards ? -1 : 1
            root.from = nextFrom
            root._setImage(result)
            root.phase = 0
            const next = root.pending; root.pending = null
            if (next) next()
            if (!root || root.disposing) return
            root.capturing = false
            movement.restart()
        })
        if (!started) {
            pending = null; capturing = false
            if (movement.paused) movement.resume()
            apply()
        }
    }
    Image {
        cache: false
        source: root.image ? root.image.url : ""
        x: root.from.x - (Theme.reduceMotion ? 0 : root.direction * root.width * root.phase)
        y: root.from.y; width: root.from.width; height: root.from.height
        visible: root.image !== null && root.phase < 1
        opacity: Theme.reduceMotion ? 1 - root.phase : 1
    }
    NumberAnimation {
        id: movement; target: root; property: "phase"; to: 1
        duration: Theme.reduceMotion ? Theme.motionFast : Theme.motionMedium
        easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard
        onFinished: {
            root._setImage(null)
            if (root.queuedApply) Later.call(root, function() {
                const apply = root.queuedApply
                const backwards = root.queuedBackwards
                root.queuedApply = null
                if (apply) root.change(apply, backwards)
            })
        }
    }
}
