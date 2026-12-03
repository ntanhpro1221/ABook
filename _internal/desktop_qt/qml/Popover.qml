import QtQuick
import ABook

// Bảng nổi neo vào một nút: nội dung đặt thẳng vào trong. Mở trên nút nếu đủ chỗ, không thì dưới; trượt 8 px + thu 0,96 -> 1 khi mở, ngược lại khi đóng
// (ra nhanh hơn vào, DESIGN.md 5.2). Là một lớp của ngăn xếp Back: Esc, Alt+Left, nút Back của chuột hay bấm ra ngoài đều đóng.
WindowLayer {
    id: root
    property bool open: false
    property var closeGuard: null
    property Item anchorItem: null
    property int panelWidth: 280
    property int pad: Theme.s12
    property real maxHeight: 420
    readonly property bool contentAlive: open || shown > 0
    property int lifetimeGeneration: 0
    property bool _exitPending: false
    signal exitFinished()
    onOpenChanged: {
        const generation = ++lifetimeGeneration
        _exitPending = !open
        if (!open && shown === 0) Later.call(root, function() { root._finishExit(generation) })
    }
    function _finishExit(generation) {
        if (generation !== lifetimeGeneration || open || shown !== 0 || !_exitPending) return
        _exitPending = false
        exitFinished()
    }
    property real shown: open ? 1 : 0
    property bool below: false
    property var opener: null
    property bool focusPending: false
    property real panelLimit: Math.max(0, height - 16)
    property rect _placement: Qt.rect(0, 0, 0, 0)
    property rect _nextPlacement: Qt.rect(0, 0, 0, 0)
    property real _layoutOpacity: 1
    default property alias content: holder.data
    readonly property real contentHeight: holder.childrenRect.height
    visible: shown > 0
    enabled: open
    onShownChanged: {
        if (shown === 0) _finishExit(lifetimeGeneration)
        if (shown > 0 && focusPending && open) {
        focusPending = false
        Later.call(root, function() { if (root.open) root.focusChoice(0, true) })
    }
    }
    signal closed()
    function dismiss() { closeNow() }
    onContentHeightChanged: if (open) Later.call(root, place)
    onWidthChanged: if (open) Later.call(root, place)
    onHeightChanged: if (open) Later.call(root, place)
    onMaxHeightChanged: if (open) Later.call(root, place)
    Listen {
        target: root.anchorItem
        function onXChanged() { if (root.open) root.place() }
        function onYChanged() { if (root.open) root.place() }
        function onWidthChanged() { if (root.open) root.place() }
        function onHeightChanged() { if (root.open) root.place() }
    }
    Component.onDestruction: Nav.closedLayer(root)

    Behavior on shown {
        NumberAnimation {
            duration: Theme.reduceMotion ? Math.min(Theme.motionFast, 120) : (root.open ? Theme.motionFast : Theme.motionFastOut)
            easing.type: Easing.BezierSpline
            easing.bezierCurve: root.open ? Theme.easeDecelerate : Theme.easeAccelerate
        }
    }

    function show() {
        if (open) return
        relayout.stop()
        _layoutOpacity = 1
        opener = Window.window ? Window.window.activeFocusItem : null
        place()
        focusPending = true
        open = true
        Nav.openLayer(root)
    }
    function close() {
        if (!open) return
        if (closeGuard) {
            const generation = lifetimeGeneration
            closeGuard(function() { if (generation === root.lifetimeGeneration) root.closeNow() })
            return
        }
        closeNow()
    }
    function closeNow() {
        if (!open) return
        open = false
        focusPending = false
        Nav.closedLayer(root)
        if (opener && opener.visible && opener.enabled) opener.forceActiveFocus(Qt.BacktabFocusReason)
        opener = null
        closed()
    }
    function toggle() { open ? close() : show() }
    function choices() {
        const rows = []
        function visit(item) {
            if (!item.visible || !item.enabled || item.opacity <= 0) return
            if (item.activeFocusOnTab) rows.push(item)
            for (const child of item.children || []) visit(child)
        }
        visit(holder)
        return rows
    }
    function focusChoice(step, initial) {
        const rows = choices()
        if (!rows.length) { forceActiveFocus(); return }
        if (initial) {
            const selected = rows.find(item => item.selected === true || item.current === true)
            ;(selected || rows[0]).forceActiveFocus(Qt.TabFocusReason)
            return
        }
        const at = rows.findIndex(item => item.activeFocus)
        rows[(at + step + rows.length) % rows.length].forceActiveFocus(Qt.TabFocusReason)
    }
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Tab || event.key === Qt.Key_Backtab) {
            focusChoice(event.key === Qt.Key_Backtab || (event.modifiers & Qt.ShiftModifier) ? -1 : 1, false)
            event.accepted = true
        } else if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) {
            focusChoice(event.key === Qt.Key_Down ? 1 : -1, false)
            event.accepted = true
        }
    }
    function place() {
        const wantedHeight = Math.min(maxHeight, contentHeight + 2 * pad, Math.max(0, root.height - 16))
        if (!anchorItem) {
            // Unanchored callers retain the original top-left panel contract.
            // The placement-backed height must still admit their content.
            panelLimit = Math.max(0, root.height - 16)
            _commitPlacement(Qt.rect(0, 0, panel.width, wantedHeight))
            return
        }
        const a = anchorItem.mapToItem(root, 0, 0)
        const aboveRoom = Math.max(0, a.y - Theme.s8 - 8)
        const belowRoom = Math.max(0, root.height - a.y - anchorItem.height - Theme.s8 - 8)
        if (!open) below = wantedHeight > aboveRoom && (wantedHeight <= belowRoom || belowRoom > aboveRoom)
        panelLimit = below ? belowRoom : aboveRoom
        const h = Math.min(wantedHeight, panelLimit)
        const next = Qt.rect(Math.max(8, Math.min(root.width - panel.width - 8, a.x + anchorItem.width / 2 - panel.width / 2)),
                             Math.max(8, Math.min(root.height - h - 8, below ? a.y + anchorItem.height + Theme.s8 : a.y - h - Theme.s8)), panel.width, h)
        _commitPlacement(next)
    }
    function _commitPlacement(next) {
        _nextPlacement = next
        if (open && shown > 0 && Theme.reduceMotion && !_samePlacement(next, _placement)) {
            // Reduced motion never interpolates geometry. Keep the displayed
            // rectangle, fade out, apply the newest layout while invisible,
            // then fade in. Repeated measurements coalesce at the midpoint.
            if (!relayout.running) relayout.start()
        } else _placement = next
    }
    function _samePlacement(a, b) { return a.x === b.x && a.y === b.y && a.width === b.width && a.height === b.height }

    Backdrop { onDismissed: root.close() }      // bấm ra ngoài chỉ đóng bảng, không tới thứ nằm dưới (như DropdownMenu của web)

    FloatingPanel {
        id: panel
        objectName: "popoverPanel"
        width: Math.min(root.panelWidth, Math.max(0, root.width - 16))
        x: root._placement.x
        y: root._placement.y
        height: root._placement.height
        opacity: root.shown * root._layoutOpacity
        Behavior on x { enabled: root.contentAlive && !Theme.reduceMotion; NumberAnimation { duration: Theme.motionFast; easing.type: Easing.OutCubic } }
        Behavior on y { enabled: root.contentAlive && !Theme.reduceMotion; NumberAnimation { duration: Theme.motionFast; easing.type: Easing.OutCubic } }
        Behavior on height { enabled: root.contentAlive && !Theme.reduceMotion; NumberAnimation { duration: Theme.motionFast; easing.type: Easing.OutCubic } }
        transform: Translate { y: Theme.reduceMotion ? 0 : (root.below ? -8 : 8) * (1 - root.shown) }
        scale: Theme.reduceMotion ? 1 : 0.96 + 0.04 * root.shown
        transformOrigin: root.below ? Item.Top : Item.Bottom

        TapShield { holdsWheel: true }      // bấm trong bảng không đóng, không lọt xuống dưới; mọi nút trong bảng tự giữ riêng cú bấm (Interactive)
        Shadow {}      // bóng chung của lớp nổi (DESIGN.md 5.5: bóng chỉ cho lớp nổi)
        Rectangle {
            anchors.fill: parent
            radius: Theme.radiusCover
            color: Theme.panel
            border.width: Theme.dark ? 1 : 0
            border.color: Theme.line
        }
        Flickable {
            id: viewport
            x: root.pad
            y: root.pad
            width: panel.width - 2 * root.pad
            height: Math.max(0, panel.height - 2 * root.pad)
            contentWidth: width
            contentHeight: holder.childrenRect.height
            boundsBehavior: Flickable.StopAtBounds
            clip: true
            Item { id: holder; width: viewport.width; height: childrenRect.height }
            SmoothWheel { flick: viewport }
        }
        Scrollbar { target: viewport }
    }
    SequentialAnimation {
        id: relayout
        NumberAnimation { target: root; property: "_layoutOpacity"; to: 0; duration: 60 }
        ScriptAction { script: root._placement = root._nextPlacement }
        NumberAnimation { target: root; property: "_layoutOpacity"; to: 1; duration: 60 }
        onFinished: if (!root._samePlacement(root._placement, root._nextPlacement)) root.place()
    }
}
