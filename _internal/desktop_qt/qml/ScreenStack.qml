import QtQuick
import ABook

// Routes incubate one page at a time and retain the previous scene until ready.
// An interrupt freezes and captures the displayed composite, then retargets
// that one outgoing surface. Shared-cover Push/Back keeps its 350 ms clock;
// ordinary Push/Back uses 300/200 ms. Reduced motion uses only a <=120 ms fade.
Item {
    id: root
    clip: true

    property var roots: []              // Component của màn gốc từng mục
    property int current: -1
    property int depth: 0
    readonly property bool canPop: depth > 1
    readonly property bool animating: _capturing || seq.running || slide.running || containerMotion.running
    readonly property bool loading: _capturing || _creating || _dispatching || _pending !== null
    readonly property bool ready: !loading && current >= 0 && _top(current) !== null
    readonly property bool busy: loading || animating
    property var sectionOrder: [0, 3, 1, 2]
    property int generation: 0
    property bool _creating: false
    property bool _dispatching: false
    property var _incubator: null
    property bool _disposing: false
    Component.onDestruction: {
        _disposing = true
        ++generation
        ++_captureGeneration
        _pending = null
        // The wrapper is owned by this stack. Its destruction retires the
        // unfinished tree; the JS incubator must stop calling into this context.
        if (_incubator) _incubator.onStatusChanged = null
        _incubator = null
    }
    property var _pending: null
    property bool _capturing: false
    property Item _composite: null
    property int _captureGeneration: 0
    readonly property real compositeBytes: _composite ? _composite.pixelBytes : 0
    property int maxLivePages: 16
    // Only an owner that exports its state and declares a byte charge may be
    // evicted. Owners without that contract stay explicitly pinned, not cached.
    property real cacheByteLimit: 16 * 1024 * 1024
    property int cacheTtlMs: 30000
    property real stateByteLimit: 256 * 1024
    property var _cache: ({})
    property var _savedStates: ({})
    readonly property real cachedBytes: Object.values(_cache).reduce((sum, entry) => sum + entry.bytes, 0)
    readonly property real savedStateBytes: Object.values(_savedStates).reduce((sum, entry) => sum + entry.bytes, 0)
    readonly property int pinnedPages: {
        let count = 0
        for (const key of Object.keys(_stacks)) if (Number(key) !== current && !_cache[key]) count += _stacks[key].length
        return count
    }
    readonly property int livePages: {
        let count = 0
        for (const key of Object.keys(_stacks)) count += _stacks[key].length
        return count
    }
    signal failed(string reason)
    signal cacheEvicted(int index, string reason)
    signal cacheRetained(int index, string reason)
    function _retainCacheOwner(index, reason) {
        const cache = Object.assign({}, _cache); delete cache[index]; _cache = cache
        cacheRetained(Number(index), reason)
        return false
    }
    function _byteLength(value) { return unescape(encodeURIComponent(JSON.stringify(value))).length }
    function _cacheOwner(index) {
        const stack = _stacks[index]
        if (!stack || stack.length !== 1 || Number(index) === current || stack[0].visible) return null
        const owner = stack[0].content
        const policy = owner ? owner.navigationCache : null
        if (!policy || !policy.canEvict || !Number.isFinite(policy.costBytes) || policy.costBytes <= 0 ||
            typeof policy.save !== "function" || typeof policy.restore !== "function") return null
        return policy
    }
    function _evict(index, reason) {
        const policy = _cacheOwner(index)
        if (!policy) return _retainCacheOwner(index, "owner-busy")
        let state, bytes
        try { state = JSON.parse(JSON.stringify(policy.save())); bytes = _byteLength(state) }
        catch (error) { return _retainCacheOwner(index, "state-export-failed") }
        const previous = _savedStates[index]
        if (bytes + savedStateBytes - (previous ? previous.bytes : 0) > stateByteLimit) return _retainCacheOwner(index, "state-byte-limit")
        const saved = Object.assign({}, _savedStates); saved[index] = {value: state, bytes: bytes}; _savedStates = saved
        const stacks = Object.assign({}, _stacks), retiring = stacks[index]
        delete stacks[index]; _stacks = stacks
        const cache = Object.assign({}, _cache); delete cache[index]; _cache = cache
        retiring[0].destroy()
        cacheEvicted(Number(index), reason)
        return true
    }
    function trimCache() {
        // Wall time is only used for cache retention, never animation timing.
        const now = Date.now(), cache = {}
        for (const key of Object.keys(_stacks)) {
            const policy = _cacheOwner(key)
            if (policy) cache[key] = {bytes: policy.costBytes, since: _cache[key] ? _cache[key].since : now}
        }
        _cache = cache
        for (const key of Object.keys(cache).sort((a,b) => cache[a].since - cache[b].since)) {
            if (now - cache[key].since >= cacheTtlMs) _evict(key, "ttl")
            else if (cachedBytes > cacheByteLimit || livePages >= maxLivePages) _evict(key, "budget")
        }
    }
    Timer { interval: Math.max(1, Math.min(1000, root.cacheTtlMs)); repeat: true; running: Object.keys(root._cache).length > 0; onTriggered: root.trimCache() }
    function sectionDirection(from, to) { return sectionOrder.indexOf(to) > sectionOrder.indexOf(from) ? "peerDown" : "peerUp" }
    signal reselected(int index)          // chọn lại mục đang mở ở thanh bên: màn gốc tự về đầu (Studio: về danh sách dự án)

    property var _stacks: ({})
    property Item _out: null
    property Item _in: null
    property bool _destroyOut: false
    property int _stage: 2              // 0 đang ra, 1 đang vào, 2 xong
    property real outDx: 0
    property real outDy: 0
    property real inDx0: 0
    property real inDy0: 0
    property real zoomOut: 0.98
    property int outMs: Theme.motionFastOut
    property int inMs: Theme.motionMedium
    property int slideMs: Theme.motionSlow
    property real coverT: 0
    property bool _container: false
    property bool _backward: false
    readonly property real bookProgress: _backward ? 1 - coverT : coverT
    function _applyContainer() {
        if (!_container || !_out || !_in) return
        // Read the animation value directly: a derived binding can still hold
        // the previous frame while this change handler is running.
        const progress = _backward ? 1 - coverT : coverT
        const library = _backward ? _in : _out
        const page = _backward ? _out : _in
        library.opacity = 1
        library.zoom = Theme.reduceMotion ? 1 : 1 - Theme.bookRecede * progress
        page.opacity = progress
        if (page.content && page.content.transitionProgress !== undefined)
            page.content.transitionProgress = progress
    }
    onCoverTChanged: _applyContainer()
    property Item _coverFrom: null
    property Item _coverTo: null
    property rect _coverStart: Qt.rect(0, 0, 0, 0)
    property rect _coverEnd: Qt.rect(0, 0, 0, 0)
    readonly property rect liveCoverEnd: {
        if (!_coverTo || !_in) return _coverEnd
        // Sample in the destination page's coordinates. Subtracting dx from a
        // root mapping can read Translate before its binding catches up.
        const tick = _in.dx
        const frame = root.coverT
        return _coverBox(_coverTo, _in)
    }

    Component {
        id: wrapperComp
        Rectangle {
            id: wrapper
            color: Theme.bg
            property Item content: null
            property Item transitionSource: null
            property real dx: 0
            property real dy: 0
            property real zoom: 1
            property var capture: null
            property real pixelBytes: 0
            function releaseCapture() {
                const previous = capture
                capture = null
                pixelBytes = 0
                if (previous) Later.releaseGrab(previous)
            }
            Component.onDestruction: releaseCapture()
            Image { anchors.fill: parent; source: wrapper.capture ? wrapper.capture.url : ""; cache: false }
            anchors.fill: parent
            visible: false
            scale: zoom
            transform: Translate { x: wrapper.dx; y: wrapper.dy }
        }
    }

    // Màn trên cùng của mục `index` (chưa dựng: null).
    function topPage(index) {
        const top = _top(index)
        return top ? top.content : null
    }
    function _top(index) {
        const s = _stacks[index]
        return s && s.length ? s[s.length - 1] : null
    }
    function _create(request, comp, props, done) {
        trimCache()
        if (!comp || livePages >= maxLivePages) { failed("Page admission limit or missing component"); return }
        _creating = true
        const wrapper = wrapperComp.createObject(root)
        const incubator = comp.incubateObject(wrapper, props || {}, Qt.Asynchronous)
        if (!incubator) {
            _creating = false
            wrapper.destroy()
            failed("Component is not ready for incubation")
            return
        }
        _incubator = incubator
        Later.incubate(root)
        let delivered = false
        const complete = function(status) {
            if (!root || root._disposing || !wrapper) return
            if (delivered || (status !== Component.Ready && status !== Component.Error)) return
            delivered = true
            incubator.onStatusChanged = null
            root._incubator = null
            root._creating = false
            if (status === Component.Ready && request.generation === root.generation) {
                wrapper.content = incubator.object
                wrapper.content.anchors.fill = wrapper
                if (request.kind === "show" && root._savedStates[request.index]) {
                    const policy = wrapper.content.navigationCache
                    try {
                        if (!policy || typeof policy.restore !== "function") throw new Error("Missing state restore contract")
                        policy.restore(root._savedStates[request.index].value)
                    } catch (error) {
                        wrapper.destroy(); root.failed("Cache state restore failed: " + error); root._drain(); return
                    }
                    if (!root || root._disposing) return
                    if (request.generation !== root.generation) { wrapper.destroy(); root._drain(); return }
                    const states = Object.assign({}, root._savedStates); delete states[request.index]; root._savedStates = states
                }
                done(wrapper)
            } else {
                wrapper.destroy()
                if (status === Component.Error && request.generation === root.generation) root.failed("Page incubation failed")
            }
            if (root && !root._disposing) root._drain()
        }
        incubator.onStatusChanged = complete
        complete(incubator.status)
    }
    function _request(action) {
        action.generation = ++generation
        _pending = action
        if (animating && !_capturing) _captureCurrent()
        _drain()
    }
    function _captureCurrent() {
        // Pause at the event boundary. A readback completion is a separate
        // readiness boundary, never permission to finish the previous motion.
        _capturing = true
        if (seq.running) seq.pause()
        if (slide.running) slide.pause()
        if (containerMotion.running) containerMotion.pause()
        const mine = ++_captureGeneration
        const started = root.grabToImage(function(result) {
            if (!root || root._disposing || mine !== root._captureGeneration) { Later.releaseGrab(result); return }
            seq.stop(); slide.stop(); containerMotion.stop()
            const retired = root._destroyOut ? root._out : null
            for (const wrapper of [root._out, root._in]) if (wrapper) wrapper.visible = false
            if (root._coverFrom) root._coverFrom.opacity = 1
            if (root._coverTo) root._coverTo.opacity = 1
            root._coverFrom = null; root._coverTo = null; root._container = false
            if (root._composite) { root._composite.releaseCapture(); root._composite.destroy() }
            if (retired && retired !== root._composite) retired.destroy()
            root._composite = wrapperComp.createObject(root, {capture: result, visible: true})
            Later.ownGrab(root._composite, result)
            root._composite.pixelBytes = Math.ceil(root.width * Screen.devicePixelRatio) * Math.ceil(root.height * Screen.devicePixelRatio) * 4
            root._out = null; root._in = null; root._destroyOut = false
            root._stage = 2; root._capturing = false
            root._drain()
        })
        if (!started) {
            _capturing = false
            if (seq.paused) seq.resume()
            if (slide.paused) slide.resume()
            if (containerMotion.paused) containerMotion.resume()
            failed("Composite capture could not start")
        }
    }
    function _drain() {
        if (_creating || _dispatching || animating || !_pending) return
        const request = _pending
        _dispatching = true
        try {
            _pending = null
            _execute(request)
        } finally {
            _dispatching = false
            if (_pending) Later.call(root, root._drain)
        }
    }
    function _execute(request) {
        if (request.generation !== generation) return
        if (request.kind === "show") {
            const index = request.index
            if (index < 0 || index >= roots.length) { failed("Unknown root"); return }
            if (!_stacks[index]) {
                _create(request, roots[index], {}, function(wrapper) {
                    const stacks = Object.assign({}, root._stacks)
                    stacks[index] = [wrapper]
                    root._stacks = stacks
                    root._select(request)
                })
            } else _select(request)
        } else if (request.kind === "push") {
            if (current < 0) { failed("Push requires a ready root"); return }
            _create(request, request.component, request.props, function(wrapper) {
                const out = root._top(root.current)
                wrapper.transitionSource = request.source || null
                const stacks = Object.assign({}, root._stacks)
                stacks[root.current] = stacks[root.current].concat([wrapper])
                root._stacks = stacks
                root.depth = stacks[root.current].length
                root._run(out, wrapper, "forward", false)
            })
        } else _pop(request.kind === "root")
    }
    function _select(request) {
        const index = request.index
        if (index === current) {
            _pop(true)
            reselected(index)
        } else {
            const outgoing = current >= 0 ? _top(current) : null
            const incoming = _top(index)
            const direction = current < 0 ? "none" : sectionDirection(current, index)
            current = index
            depth = _stacks[index].length
            _run(outgoing, incoming, direction, false)
        }
        if (request.done && request.generation === generation) request.done(rootContent(index))
    }
    function _neutral(w) {
        if (!w) return
        w.opacity = 1
        w.dx = 0
        w.dy = 0
        w.zoom = 1
        if (w.content && w.content.transitionProgress !== undefined) w.content.transitionProgress = 1
    }

    // ---- API ----
    function rootContent(index) { const s = _stacks[index]; return s && s.length ? s[0].content : null }
    function show(index, done) { _request({kind: "show", index: index, done: done}) }
    function push(comp, props, sourceItem) { _request({kind: "push", component: comp, props: props || {}, source: sourceItem}) }
    function pop() { _request({kind: "pop"}) }
    function popToRoot() { _request({kind: "root"}) }
    function _pop(all) {
        const stack = _stacks[current]
        if (!stack || stack.length < 2) {
            if (_composite && stack && stack.length) _run(_composite, stack[0], "back", true)
            return
        }
        const next = stack.slice()
        const outgoing = next.pop()
        if (all) while (next.length > 1) next.pop().destroy()
        const stacks = Object.assign({}, _stacks)
        stacks[current] = next
        _stacks = stacks
        depth = next.length
        _run(outgoing, next[next.length - 1], "back", true)
    }

    // ---- chuyển cảnh ----
    function _run(outW, inW, kind, destroyOut) {
        if (_composite) {
            // A popped route is no longer retained by a stack. Its pixels are
            // already in the composite, so retire that owner as well as the
            // snapshot; otherwise interrupted Back leaks an orphaned page.
            if (destroyOut && outW && outW !== _composite) outW.destroy()
            outW = _composite; destroyOut = true
        }
        _out = outW
        _in = inW
        _destroyOut = destroyOut
        if (kind === "none" || !outW) {
            if (outW) outW.visible = false
            _neutral(inW)
            inW.visible = true
            _out = null
            _in = null
            _stage = 2
            return
        }
        const reduced = Theme.reduceMotion
        if (!_composite && (kind === "forward" || kind === "back")) {
            _neutral(outW)
            _neutral(inW)
            inW.visible = true
            // Polish anchors before measuring; the destination has never painted.
            inW.ensurePolished()
            const from = kind === "back" ? outW.content.transitionCover : inW.transitionSource
            const to = kind === "back" ? outW.transitionSource : inW.content.transitionCover
            if (from && to) {
                _backward = kind === "back"
                if (!reduced) _startCover(from, to)
                else coverT = 0
                _container = true
                _applyContainer()
                _stage = 1
                containerMotion.restart()
                return
            }
        }
        if (!reduced && (kind === "forward" || kind === "back")) {
            const direction = kind === "forward" ? -1 : 1
            outDx = direction * width
            outDy = 0
            inDx0 = -outDx
            inDy0 = 0
            _neutral(outW)
            _neutral(inW)
            if (!_composite) _startCover(kind === "back" ? outW.content.transitionCover : inW.transitionSource,
                                        kind === "back" ? outW.transitionSource : inW.content.transitionCover)
            inW.dx = inDx0
            inW.visible = true
            _stage = 1
            slideMs = kind === "back" ? Theme.motionSlowOut : Theme.motionSlow
            slide.restart()
            return
        }
        const magnitude = reduced ? 0 : (kind.indexOf("peer") === 0 ? height : width)
        let sx = 0, sy = 0
        if (kind === "forward") sx = -1
        else if (kind === "back") sx = 1
        else if (kind === "peerDown") sy = -1
        else sy = 1
        outDx = sx * magnitude
        outDy = sy * magnitude
        inDx0 = -sx * magnitude
        inDy0 = -sy * magnitude
        zoomOut = reduced ? 1 : 0.98
        outMs = reduced ? 90 : Theme.motionFastOut
        inMs = reduced ? 120 : Theme.motionMedium
        _neutral(outW)
        _neutral(inW)
        inW.dx = inDx0; inW.dy = inDy0
        inW.opacity = reduced ? 0 : 1
        inW.visible = true
        _stage = 1
        seq.restart()
    }
    function _done() {
        _neutral(_in)
        _in = null
        _out = null
        _stage = 2
        trimCache()
        Later.call(root, root._drain)
    }
    function _coverBox(item, relativeTo) {
        const anchor = item.transitionAnchor || item
        const a = anchor.mapToItem(relativeTo || root, 0, 0)
        const b = anchor.mapToItem(relativeTo || root, item.width, item.height)
        return Qt.rect(a.x, a.y, b.x - a.x, b.y - a.y)
    }
    function _startCover(from, to) {
        if (!from || !to) return
        _coverStart = _coverBox(from)
        _coverEnd = _coverBox(to)
        _coverFrom = from
        _coverTo = to
        // The source remains painted until covered by the destination. The
        // overlay may still be decoding its size-specific artwork.
        to.opacity = 0
        coverT = 0
    }
    function _slideDone() {
        // Mapping depends on ancestor geometry, which mapToItem does not
        // expose as binding dependencies. Measure the actual final frame.
        if (_coverTo && _in) _coverEnd = _coverBox(_coverTo, _in)
        if (_coverFrom) _coverFrom.opacity = 1
        if (_coverTo) _coverTo.opacity = 1
        _coverFrom = null
        _coverTo = null
        if (_container) {
            const page = _backward ? _out : _in
            if (page && page.content && page.content.transitionProgress !== undefined)
                page.content.transitionProgress = 1
        }
        _container = false
        if (_out) {
            _out.visible = false
            _neutral(_out)
            if (_destroyOut) { _out.releaseCapture(); _out.destroy() }
            if (_out === _composite) _composite = null
        }
        _done()
    }
    function _finish() {
        if (containerMotion.running) { containerMotion.stop(); _slideDone(); return }
        if (slide.running) { slide.stop(); _slideDone(); return }
        if (_stage === 2 && !seq.running) return
        seq.stop()
        _slideDone()
    }

    ShaderEffectSource {
        id: sharedCover
        objectName: "navigationCoverMorph"
        sourceItem: root._coverFrom
        hideSource: true
        live: false
        recursive: true
        z: 100
        visible: root._coverFrom !== null && root._coverTo !== null
        x: root._coverStart.x + (root.liveCoverEnd.x - root._coverStart.x) * root.coverT
        y: root._coverStart.y + (root.liveCoverEnd.y - root._coverStart.y) * root.coverT
        width: root._coverStart.width + (root.liveCoverEnd.width - root._coverStart.width) * root.coverT
        height: width * Theme.coverRatio
        opacity: Theme.reduceMotion ? 1 - root.coverT : 1
    }
    NumberAnimation {
        id: containerMotion
        target: root; property: "coverT"; from: 0; to: 1
        duration: Theme.reduceMotion ? Theme.motionReduced : Theme.bookTransformMs
        easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeEmphasized
        onFinished: root._slideDone()
    }
    ParallelAnimation {
        id: slide
        onFinished: root._slideDone()
        NumberAnimation { target: root._out; property: "dx"; to: root.outDx; duration: root.slideMs; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
        NumberAnimation { target: root._in; property: "dx"; to: 0; duration: root.slideMs; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
        NumberAnimation { target: root; property: "coverT"; to: 1; duration: root.slideMs; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
    }

    ParallelAnimation {
        id: seq
        onFinished: root._slideDone()
        NumberAnimation { target: root._out; property: "opacity"; to: Theme.reduceMotion ? 0 : 1; duration: root.outMs }
        NumberAnimation { target: root._out; property: "dx"; to: root.outDx; duration: root.inMs; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
        NumberAnimation { target: root._out; property: "dy"; to: root.outDy; duration: root.inMs; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
        NumberAnimation { target: root._in; property: "opacity"; to: 1; duration: root.inMs }
        NumberAnimation { target: root._in; property: "dx"; to: 0; duration: root.inMs; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
        NumberAnimation { target: root._in; property: "dy"; to: 0; duration: root.inMs; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
    }
}
