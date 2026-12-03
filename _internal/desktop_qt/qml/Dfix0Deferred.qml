import QtQuick
import ABook

// Lazy action owners accept the latest invocation while incubating. Cancelling
// invalidates callbacks without forcing synchronous construction.
Loader {
    id: root
    active: false
    asynchronous: true
    property int generation: 0
    property var pending: null
    property bool _disposing: false
    // A loaded WindowLayer leaves this Loader's visual children. Retain the
    // wrapper that owns readiness and pending state for its QObject lifetime.
    Component.onCompleted: Keep.hold(root)
    Component.onDestruction: { _disposing = true; ++generation; pending = null }
    readonly property bool ready: status === Loader.Ready && item !== null
    readonly property bool loading: active && status === Loader.Loading
    function invoke(done) {
        const current = ++generation
        if (ready) { done(item); return }
        pending = {generation: current, done: done}
        active = true
    }
    function dismiss() {
        ++generation
        pending = null
        if (item && item.dismiss) item.dismiss()
    }
    onActiveChanged: {
        if (active) Later.incubate(root)
        else { ++generation; pending = null }
    }
    onLoaded: {
        const request = pending
        pending = null
        if (root && !root._disposing && root.ready && request && request.generation === root.generation)
            request.done(root.item)
    }
    onStatusChanged: {
        if (status === Loader.Loading) Later.incubate(root)
        else if (status === Loader.Error) pending = null
    }
}
