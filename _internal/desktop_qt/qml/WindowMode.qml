import QtQuick
import ABook

// Chỉ đổi hình học của cửa sổ đang sống; bộ phát không bị dựng lại hay dừng.
Item {
    id: root
    property var window: null
    property bool loaded: Player.loaded
    property bool mini: false
    property bool pinned: true
    property bool closeToTray: Platform.setting("closeToTray", "true") !== "false"
    // Tự thu nhỏ thành cửa sổ mini: mặc định tắt, và chỉ khi sách đang phát (đang dừng thì thu nhỏ như thường).
    property bool autoMini: Platform.setting("autoMini", "false") === "true"
    property bool quitting: false
    property bool notified: Platform.setting("trayNotified", "false") === "true"
    property real miniHeight: 112
    property rect fullRect: Qt.rect(0, 0, 1280, 800)
    property bool fullMaximized: false
    property point miniPosition: Qt.point(NaN, NaN)
    property real modeProgress: 0
    readonly property real fullOpacity: 1 - modeProgress
    readonly property real miniOpacity: modeProgress
    property var fitGeometry: null
    property rect workArea: Platform.workArea(window, Qt.point(NaN, NaN))
    readonly property real fullMinimumWidth: Math.min(960, Math.max(1, workArea.width))
    readonly property real fullMinimumHeight: Math.min(600, Math.max(1, workArea.height))
    property rect _startRect: Qt.rect(0, 0, 0, 0)
    property rect _targetRect: Qt.rect(0, 0, 0, 0)
    property real _startMode: 0
    property real _targetMode: 0
    property real geometryProgress: 1
    readonly property bool transitioning: geometry.running
    onWorkAreaChanged: {
        if (!window || workArea.width <= 0 || workArea.height <= 0) return
        if (transitioning) moveTo(_targetRect)
        else if (mini) moveTo(Qt.rect(window.x, window.y, window.width, window.height))
    }
    function fit(rect) {
        if (fitGeometry) return fitGeometry(rect)
        const area = Platform.workArea(window, Qt.point(rect.x + rect.width / 2, rect.y + rect.height / 2))
        const w = Math.max(1, Math.min(rect.width, area.width)), h = Math.max(1, Math.min(rect.height, area.height))
        return Qt.rect(Math.max(area.x, Math.min(rect.x, area.x + area.width - w)), Math.max(area.y, Math.min(rect.y, area.y + area.height - h)), w, h)
    }
    onGeometryProgressChanged: {
        if (!window) return
        const t = geometryProgress
        modeProgress = _startMode + (_targetMode - _startMode) * t
        if (!Theme.reduceMotion) {
            window.x = Math.round(_startRect.x + (_targetRect.x - _startRect.x) * t)
            window.y = Math.round(_startRect.y + (_targetRect.y - _startRect.y) * t)
            window.width = Math.round(_startRect.width + (_targetRect.width - _startRect.width) * t)
            window.height = Math.round(_startRect.height + (_targetRect.height - _startRect.height) * t)
        }
    }
    signal expanded()
    signal notifyTray()
    signal exitRequested()

    Component.onCompleted: {
        const saved = Platform.setting("window", "").split(",").map(Number)
        fullRect = saved.length === 5 && saved.every(Number.isFinite) && saved[2] > 0 && saved[3] > 0
            ? Qt.rect(saved[0], saved[1], saved[2], saved[3]) : Qt.rect(window.x, window.y, window.width, window.height)
    }
    // Ghi nhớ cỡ thường sau sự kiện hình học, tránh lấy cỡ phóng to làm cỡ khôi phục.
    Timer {
        id: rememberFull
        interval: 0
        onTriggered: if (!root.mini && !root.transitioning && root.window.visibility === Window.Windowed)
            root.fullRect = Qt.rect(root.window.x, root.window.y, root.window.width, root.window.height)
    }
    Listen {
        target: root.window
        function onXChanged() { rememberFull.restart() }
        function onYChanged() { rememberFull.restart() }
        function onWidthChanged() { rememberFull.restart() }
        function onHeightChanged() { rememberFull.restart() }
    }

    onPinnedChanged: if (mini) applyPin()
    function applyPin() {
        const shown = window.visible
        window.flags = pinned && mini ? window.flags | Qt.WindowStaysOnTopHint : window.flags & ~Qt.WindowStaysOnTopHint
        if (shown) window.show()
    }
    function saveMini() {
        miniPosition = Qt.point(window.x, window.y)
        Platform.setSetting("miniPosition", [window.x, window.y].join(","))
    }
    function saveFull() {
        if (mini || transitioning) return
        if (window.visibility !== Window.Maximized && window.visibility !== Window.Minimized && window.visible)
            Platform.setSetting("window", [window.x, window.y, window.width, window.height, 0].join(","))
        else if (window.visibility === Window.Maximized)
            Platform.setSetting("window", [fullRect.x, fullRect.y, fullRect.width, fullRect.height, 1].join(","))
    }
    function reveal() {
        if (!transitioning && modeProgress !== (mini ? 1 : 0)) moveTo(_targetRect)
        if (window.visibility === Window.Minimized || !window.visible) {
            if (!mini && fullMaximized) window.showMaximized()
            else window.showNormal()
        }
        window.raise(); window.requestActivate()
    }
    function moveTo(rect) {
        geometry.stop()
        _startRect = Qt.rect(window.x, window.y, window.width, window.height)
        _targetRect = fit(rect)
        _startMode = modeProgress
        _targetMode = mini ? 1 : 0
        // Reset the geometry clock before changing any displayed value.
        geometryProgress = 0
        if (Theme.reduceMotion) {
            window.x = _targetRect.x; window.y = _targetRect.y
            window.width = _targetRect.width; window.height = _targetRect.height
        }
        geometry.start()
    }
    function enter() {
        if (!loaded) return
        if (mini) { reveal(); return }
        const reversing = transitioning
        saveFull()
        fullMaximized = window.visibility === Window.Maximized || ((!window.visible || window.visibility === Window.Minimized) && fullMaximized)
        const saved = Platform.setting("window", "").split(",").map(Number)
        if (!reversing) fullRect = fullMaximized && saved.length === 5 && saved.every(Number.isFinite)
            ? Qt.rect(saved[0], saved[1], saved[2], saved[3]) : Qt.rect(window.x, window.y, window.width, window.height)
        // Một hộp có thể giữ Back để hỏi lại; đóng từng lớp một lần, không quay vô hạn.
        for (const layer of Nav.layers.slice().reverse()) {
            if (layer.dismiss) layer.dismiss()
            else if (layer.close) layer.close()
        }
        Nav.hideTip()
        window.minimumWidth = 0; window.minimumHeight = 0
        window.showNormal()
        mini = true
        applyPin()
        const stored = Platform.setting("miniPosition", "").split(",").map(Number)
        const validStored = stored.length === 2 && stored.every(Number.isFinite)
        const position = Number.isFinite(miniPosition.x) && Number.isFinite(miniPosition.y) ? miniPosition
            : validStored ? Qt.point(stored[0], stored[1]) : Qt.point(NaN, NaN)
        const area = Platform.workArea(window, position)
        const px = Number.isFinite(position.x) ? position.x : area.x + area.width - 360 - 24
        const py = Number.isFinite(position.y) ? position.y : area.y + area.height - miniHeight - 24
        moveTo(Qt.rect(Math.max(area.x, Math.min(px, area.x + area.width - 360)), Math.max(area.y, Math.min(py, area.y + area.height - miniHeight)), 360, miniHeight))
    }
    function expand() {
        if (mini) {
            if (!transitioning) saveMini()
            geometry.stop()
            window.maximumWidth = 16777215; window.maximumHeight = 16777215
            mini = false
            applyPin()
            moveTo(fullRect)
        }
        reveal()
        if (loaded) expanded()
    }
    function minimize() {
        if (loaded && autoMini && Player.playing) enter()
        else { fullMaximized = window.visibility === Window.Maximized; window.showMinimized() }
    }
    function hideToTray() {
        save()
        if (transitioning) geometry.stop()
        if (!mini) fullMaximized = window.visibility === Window.Maximized
        Nav.hideTip()
        window.hide()
        if (!notified) {
            notified = true
            Platform.setSetting("trayNotified", "true")
            notifyTray()
        }
    }
    function closeRequested(close, trayAvailable) {
        if (!quitting && closeToTray && trayAvailable) {
            close.accepted = false
            hideToTray()
        } else quit()
    }
    function save() {
        if (transitioning) {
            if (mini) Platform.setSetting("miniPosition", [_targetRect.x, _targetRect.y].join(","))
            else Platform.setSetting("window", [fullRect.x, fullRect.y, fullRect.width, fullRect.height, fullMaximized ? 1 : 0].join(","))
            return
        }
        if (mini) saveMini(); else saveFull()
    }
    function quit() {
        save()
        quitting = true
        exitRequested()
    }
    // Cập nhật (Backend::runInstaller) thoát bằng QCoreApplication::exit, không qua quit() hay closeRequested: aboutToQuit vẫn
    // phát, nên vị trí + cỡ cửa sổ vẫn được lưu như khi người dùng thoát.
    Listen {
        target: Qt.application
        function onAboutToQuit() { if (!root.quitting) root.save() }
    }
    onCloseToTrayChanged: Platform.setSetting("closeToTray", String(closeToTray))
    onAutoMiniChanged: Platform.setSetting("autoMini", String(autoMini))
    onLoadedChanged: if (!loaded && mini) expand()
    onMiniHeightChanged: if (mini && !transitioning) {
        window.minimumHeight = miniHeight
        window.height = miniHeight
    }
    NumberAnimation {
        id: geometry
        target: root; property: "geometryProgress"; to: 1
        duration: Theme.reduceMotion ? Math.min(120, Theme.motionReduced) : Theme.motionMedium
        easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard
        onFinished: {
            root.modeProgress = root.mini ? 1 : 0
            if (root.mini) {
                root.window.minimumWidth = Math.min(360, root.workArea.width)
                root.window.minimumHeight = Math.min(root.miniHeight, root.workArea.height)
            } else {
                root.window.minimumWidth = root.fullMinimumWidth
                root.window.minimumHeight = root.fullMinimumHeight
                if (root.fullMaximized) root.window.showMaximized()
            }
        }
    }
}
