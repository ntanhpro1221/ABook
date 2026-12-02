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
    }
    function toggle() { open ? close() : show() }
    function close() {
        if (ready) { item.close(); _requestedOpen = Boolean(item.open) }
        else _requestedOpen = false
        ++generation
        _callbacks = []
    }
    function dismiss() {
        if (ready) item.dismiss()
        _requestedOpen = false
        ++generation
        _callbacks = []
    }
    onActiveChanged: if (active) Later.incubate(root)
    onLoaded: {
        const requested = _requestedOpen
        _requestedOpen = false
        if (requested) item.show()
        const callbacks = _callbacks
        _callbacks = []
        for (const callback of callbacks) if (callback.generation === generation) callback.done(item)
    }
    onStatusChanged: {
        if (status === Loader.Loading) Later.incubate(root)
        else if (status === Loader.Error) {
            _requestedOpen = false
            _callbacks = []
            failed()
        }
    }
}
