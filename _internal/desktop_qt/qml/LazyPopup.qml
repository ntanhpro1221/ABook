import QtQuick
import ABook

// One asynchronous owner and one latest intent. Ready owners survive exit and
// retain their own pending work. Callers use ensure(done), never force completion.
Loader {
    id: root
    active: false
    asynchronous: true
    readonly property bool ready: status === Loader.Ready && item !== null
    readonly property bool loading: active && status === Loader.Loading
    readonly property bool open: ready ? Boolean(item.open) : _requestedOpen
    readonly property bool contentAlive: _requestedOpen || (ready && (item.contentAlive !== undefined ? item.contentAlive : item.open))
    property int generation: 0
    property bool _requestedOpen: false
    property var _callbacks: []
    property bool _disposing: false
    Component.onCompleted: Keep.hold(root)
    // Opt in only when the caller does not already own a pending Back layer.
    // Ready owners still register/close their own Nav layer and close guard.
    property bool capturePendingBack: false
    property QtObject _pendingBackLayer: QtObject { function close() { root.close() } }
    function _syncPendingBack() {
        if (capturePendingBack && active && _requestedOpen && !ready) {
            if (Nav.layers.indexOf(_pendingBackLayer) < 0) Nav.openLayer(_pendingBackLayer)
        } else Nav.closedLayer(_pendingBackLayer)
    }
    onCapturePendingBackChanged: _syncPendingBack()
    Component.onDestruction: {
        _disposing = true
        ++generation
        _callbacks = []
        Nav.closedLayer(_pendingBackLayer)
    }
    signal failed()
    function ensure(done) {
        if (ready) { if (done) done(item); return item }
        if (done) _callbacks = _callbacks.concat([{generation: generation, done: done}])
        active = true
        return null
    }
    function show() {
        if (ready) { _requestedOpen = false; item.show() }
        else { _requestedOpen = true; ensure() }
        _syncPendingBack()
    }
    function toggle() { open ? close() : show() }
    function close() {
        if (ready) { item.close(); _requestedOpen = Boolean(item.open) }
        else _requestedOpen = false
        ++generation
        _callbacks = []
        _syncPendingBack()
    }
    function dismiss() {
        if (ready) item.dismiss()
        _requestedOpen = false
        ++generation
        _callbacks = []
        _syncPendingBack()
    }
    onActiveChanged: { if (active) Later.incubate(root); _syncPendingBack() }
    onLoaded: {
        const requested = _requestedOpen
        _requestedOpen = false
        if (requested) item.show()
        _syncPendingBack()
        const callbacks = _callbacks
        _callbacks = []
        for (const callback of callbacks)
            if (root && !root._disposing && root.ready && callback.generation === root.generation) callback.done(root.item)
    }
    onStatusChanged: {
        if (status === Loader.Loading) Later.incubate(root)
        else if (status === Loader.Error) {
            _requestedOpen = false
            _callbacks = []
            _syncPendingBack()
            failed()
        }
    }
}
