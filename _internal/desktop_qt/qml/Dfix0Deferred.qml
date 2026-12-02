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
    onActiveChanged: if (active) Later.incubate(root)
    onLoaded: {
        const request = pending
        pending = null
        if (request && request.generation === generation) request.done(item)
    }
    onStatusChanged: {
        if (status === Loader.Loading) Later.incubate(root)
        else if (status === Loader.Error) pending = null
    }
}
